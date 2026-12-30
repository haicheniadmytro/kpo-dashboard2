from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from config import StatisticalForecast, SeasonalForecast
from utils.dates import now_kyiv
from analytics.metrics import with_data

@st.cache_data(show_spinner=False)
def forecast_scenarios(df: pd.DataFrame, current_month: str, as_of=None) -> tuple[StatisticalForecast | None, SeasonalForecast | None]:
    if df.empty or current_month not in df["month"].values: return None, None
    current_period = pd.Period(current_month)
    # Normal dashboard forecasts remain limited to the current month.
    # Historical months are evaluated only when an explicit backtest date is supplied.
    if as_of is None:
        today = now_kyiv()
        if today.year != current_period.year or today.month != current_period.month:
            return None, None
    else:
        today = pd.Timestamp(as_of)
    if today.tzinfo is not None:
        today = today.tz_localize(None)
    today = today.normalize()
    if today < current_period.start_time.normalize():
        return None, None
    month_data = with_data(df[df["month"] == current_month])
    if not month_data.empty: month_data = month_data[month_data["date"] <= today]
    if month_data.empty: return None, None
    total_days = current_period.days_in_month
    last_data_day = min(int(month_data["date"].max().day), today.day)
    remaining_days = max(0, total_days - last_data_day)
    fact_days = month_data[month_data["date"].dt.day <= last_data_day]
    if fact_days.empty: return None, None
    daily_sums = fact_days.groupby("date")["value"].sum()
    fact_sum = float(daily_sums.sum()); n_days = int(len(daily_sums))
    avg_daily = float(daily_sums.mean()) if n_days > 0 else 0.0
    if n_days >= 2:
        std_daily = float(daily_sums.std())
        if not np.isfinite(std_daily): std_daily = 0.0
        stat_min = fact_sum + max(0.0, avg_daily - 0.5 * std_daily) * remaining_days
        stat_max = fact_sum + (avg_daily + 0.5 * std_daily) * remaining_days
        range_available = True
    else:
        std_daily = 0.0; stat_min = None; stat_max = None; range_available = False
    stat_base = fact_sum + avg_daily * remaining_days
    stat_forecast = {
        "base": stat_base, "min": stat_min, "max": stat_max,
        "avg_daily": avg_daily, "std_daily": std_daily, "fact": fact_sum,
        "days_passed": last_data_day, "total_days": total_days,
        "remaining_days": remaining_days, "n_days": n_days, "range_available": range_available,
    }
    prev_period = current_period - 12; prev_period_str = str(prev_period); season_forecast = None
    if prev_period_str in df["month"].unique():
        prev_data = with_data(df[df["month"] == prev_period_str])
        prev_fact = prev_data[prev_data["date"].dt.day <= last_data_day]
        prev_remaining = prev_data[prev_data["date"].dt.day > last_data_day]
        if not prev_fact.empty and prev_fact["value"].sum() > 0 and prev_fact["value"].sum() >= 10:
            sf = fact_sum / prev_fact["value"].sum(); sf = max(0.3, min(3.0, sf))
            fr = prev_remaining["value"].sum() * sf
            season_forecast = {
                "base": fact_sum + fr, "min": fact_sum + fr * 0.9, "max": fact_sum + fr * 1.1,
                "seasonality_factor": sf, "fact": fact_sum,
                "days_passed": last_data_day, "total_days": total_days, "remaining_days": remaining_days,
                "prev_fact_sum": prev_fact["value"].sum(), "prev_remaining_sum": prev_remaining["value"].sum(),
                "forecast_remaining": fr, "has_prev_year": True, "prev_period": prev_period_str,
                "range_available": True,
            }
    return stat_forecast, season_forecast

@st.cache_data(show_spinner=False)
def backtest_forecasts(
    data: pd.DataFrame,
    lookback_months: int = 12,
    checkpoint_days: tuple[int, ...] = (5, 10, 15, 20, 25),
    as_of=None,
) -> pd.DataFrame:
    """Evaluate statistical and seasonal forecasts on completed historical months.

    Each simulated forecast sees only data dated on or before its checkpoint.
    The supplied frame must already be scoped to one target (Total or one operation).
    """
    if data.empty:
        return pd.DataFrame()

    today = pd.Timestamp(as_of) if as_of is not None else now_kyiv()
    if today.tzinfo is not None:
        today = today.tz_localize(None)
    today = today.normalize()
    current_month = today.strftime("%Y-%m")

    available_months = sorted(
        month for month in data["month"].dropna().unique()
        if str(month) < current_month
    )[-lookback_months:]
    rows = []

    for month in available_months:
        period = pd.Period(month, freq="M")
        month_fact = with_data(data[data["month"] == str(period)])
        month_fact = month_fact[month_fact["date"] <= period.end_time.normalize()]
        if month_fact.empty:
            continue
        actual_total = float(month_fact["value"].sum())
        if not np.isfinite(actual_total):
            continue

        for checkpoint in checkpoint_days:
            if checkpoint >= period.days_in_month:
                continue
            cutoff = pd.Timestamp(year=period.year, month=period.month, day=checkpoint)
            statistical, seasonal = forecast_scenarios(data, str(period), as_of=cutoff)

            for model_name, forecast in (("Статистичний", statistical), ("Сезонний", seasonal)):
                if forecast is None or forecast.get("base") is None:
                    continue
                if forecast.get("days_passed", 0) < checkpoint:
                    continue
                predicted = float(forecast["base"])
                denominator = abs(predicted) + abs(actual_total)
                smape_value = (
                    2 * abs(predicted - actual_total) / denominator * 100
                    if denominator > 0 else 0.0
                )
                rows.append({
                    "month": str(period),
                    "checkpoint_day": checkpoint,
                    "model": model_name,
                    "forecast": predicted,
                    "actual": actual_total,
                    "abs_error": abs(predicted - actual_total),
                    "smape": smape_value,
                    "bias": predicted - actual_total,
                })

    return pd.DataFrame(rows)
