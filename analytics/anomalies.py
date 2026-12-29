from __future__ import annotations

import numpy as np
import pandas as pd
from analytics.metrics import with_data

def detect_anomalies(df: pd.DataFrame, window: int = 14, threshold: float = 3.0) -> pd.DataFrame:
    df = with_data(df)
    if df.empty: return pd.DataFrame()
    daily = df.groupby("date")["value"].sum().reset_index().sort_values("date")
    if len(daily) < window: return pd.DataFrame()
    daily["month_key"] = daily["date"].dt.to_period("M")
    out = []
    for _, group in daily.groupby("month_key"):
        if len(group) < 3: continue
        g = group.sort_values("date").copy()
        g["rolling_median"] = g["value"].rolling(window=window, min_periods=1, center=True).median()
        g["rolling_mad"] = g["value"].rolling(window=window, min_periods=1, center=True).apply(
            lambda x: np.median(np.abs(x - np.median(x))) if len(x) > 1 else 0)
        g["z_score"] = (g["value"] - g["rolling_median"]) / (g["rolling_mad"] * 1.4826).replace(0, 1)
        g["is_anomaly"] = abs(g["z_score"]) > threshold
        out.append(g)
    if not out: return pd.DataFrame()
    result = pd.concat(out, ignore_index=True)
    return result[result["value"] > 0]

def explain_anomaly_operations(
    operations_df: pd.DataFrame,
    anomaly_date: pd.Timestamp,
    window_days: int = 14,
) -> pd.DataFrame:
    """Show each operation's deviation from its local median around an anomaly.

    This is a statistical decomposition, not proof of a causal explanation.
    """
    if operations_df.empty:
        return pd.DataFrame()

    target_date = pd.Timestamp(anomaly_date).normalize()
    source = with_data(operations_df)
    source = source[source["operation"] != "Тотал"].copy()
    if source.empty:
        return pd.DataFrame()

    lower = target_date - pd.Timedelta(days=window_days)
    upper = target_date + pd.Timedelta(days=window_days)
    local = source[(source["date"] >= lower) & (source["date"] <= upper)]
    day_rows = local[local["date"] == target_date]
    if day_rows.empty:
        return pd.DataFrame()

    results = []
    for operation, operation_rows in local.groupby("operation"):
        actual_rows = operation_rows[operation_rows["date"] == target_date]
        if actual_rows.empty:
            continue
        actual = float(actual_rows["value"].sum())
        baseline_values = operation_rows.loc[operation_rows["date"] != target_date, "value"]
        if baseline_values.empty:
            baseline = np.nan
            baseline_n = 0
        else:
            baseline = float(baseline_values.median())
            baseline_n = int(len(baseline_values))
        delta = actual - baseline if np.isfinite(baseline) else np.nan
        delta_pct = (delta / baseline * 100) if np.isfinite(baseline) and baseline != 0 else np.nan
        results.append({
            "operation": operation,
            "actual": actual,
            "baseline": baseline,
            "delta": delta,
            "delta_pct": delta_pct,
            "baseline_n": baseline_n,
        })

    result = pd.DataFrame(results)
    if result.empty:
        return result
    result["abs_delta"] = result["delta"].abs()
    total_abs_delta = result["abs_delta"].sum(skipna=True)
    result["abs_contribution_pct"] = (
        result["abs_delta"] / total_abs_delta * 100
        if total_abs_delta > 0 else 0.0
    )
    return result.sort_values("abs_delta", ascending=False, na_position="last")
