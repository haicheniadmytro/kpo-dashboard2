from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from analytics.metrics import with_data

@st.cache_data(show_spinner=False)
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
        g["rolling_mad"] = g["value"].rolling(
            window=window, min_periods=1, center=True
        ).apply(
            lambda values: np.median(np.abs(values - np.median(values)))
            if len(values) > 1 else 0,
            raw=True,
        )
        # A zero MAD is common in stable daily series. Use a small relative
        # floor instead of replacing zero with 1, which overstates small changes.
        scale_floor = g["rolling_median"].abs() * 0.02
        scale = (g["rolling_mad"] * 1.4826).clip(lower=scale_floor)
        scale = scale.clip(lower=1.0)
        g["z_score"] = (g["value"] - g["rolling_median"]) / scale
        g["is_anomaly"] = g["z_score"].abs() > threshold
        out.append(g)
    if not out: return pd.DataFrame()
    result = pd.concat(out, ignore_index=True)
    return result

@st.cache_data(show_spinner=False)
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



@st.cache_data(show_spinner=False)
def detect_approval_anomalies(
    df: pd.DataFrame,
    window: int = 14,
    threshold: float = 3.0,
    min_decisions: int = 20,
) -> pd.DataFrame:
    """Detect unusual daily approval-rate changes using a robust MAD baseline.

    Days with too few decisions are excluded to avoid highlighting noise.
    Results are descriptive signals, not evidence of a process cause.
    """
    if df is None or df.empty:
        return pd.DataFrame()

    source = with_data(df)
    if "operation" in source.columns and (source["operation"] == "Тотал").any():
        source = source[source["operation"] == "Тотал"]

    required = {"date", "sum_true", "sum_false"}
    if not required.issubset(source.columns):
        return pd.DataFrame()

    daily = (
        source.groupby("date", as_index=False)
        .agg(sum_true=("sum_true", "sum"), sum_false=("sum_false", "sum"))
        .sort_values("date")
    )
    daily["decisions"] = daily["sum_true"] + daily["sum_false"]
    daily = daily[daily["decisions"] >= min_decisions].copy()
    if len(daily) < max(7, window):
        return pd.DataFrame()

    daily["approval_rate"] = daily["sum_true"] / daily["decisions"] * 100
    daily["month_key"] = daily["date"].dt.to_period("M")
    results = []
    min_periods = max(3, min(window // 2, window))

    for _, group in daily.groupby("month_key"):
        if len(group) < min_periods:
            continue
        part = group.sort_values("date").copy()
        rolling = part["approval_rate"].rolling(
            window=window, min_periods=min_periods, center=True
        )
        part["rolling_median"] = rolling.median()
        part["rolling_mad"] = rolling.apply(
            lambda values: np.median(np.abs(values - np.median(values))),
            raw=True,
        )
        scale = part["rolling_mad"] * 1.4826
        # When most rates are identical, MAD can be zero even for a clear
        # outlier. Use the local standard deviation only as a fallback.
        fallback_scale = rolling.std(ddof=0)
        scale = scale.where(scale > 1e-9, fallback_scale).replace(0, np.nan)
        part["z_score"] = (part["approval_rate"] - part["rolling_median"]) / scale
        part["is_anomaly"] = part["z_score"].abs() > threshold
        results.append(part)

    if not results:
        return pd.DataFrame()
    return pd.concat(results, ignore_index=True).sort_values("date")
