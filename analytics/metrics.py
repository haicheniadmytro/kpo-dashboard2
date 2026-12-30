from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

@st.cache_data(show_spinner=False)
def with_data(df: pd.DataFrame) -> pd.DataFrame:
    if "has_data" not in df.columns: return df
    return df[df["has_data"]]

@st.cache_data(show_spinner=False)
def calc_busiest_weekday(df):
    df = with_data(df)
    if df.empty: return None, None
    daily = df.groupby("date")["value"].sum().reset_index()
    daily["weekday"] = daily["date"].dt.day_name()
    wd_avg = daily.groupby("weekday")["value"].mean()
    return wd_avg.idxmax(), wd_avg.max()

@st.cache_data(show_spinner=False)
def calc_busiest_operation(df):
    if df.empty or df["operation"].nunique() == 0: return None, None
    ops = with_data(df[df["operation"] != "Тотал"])
    if ops.empty: return None, None
    total_by_op = ops.groupby("operation")["value"].sum()
    return total_by_op.idxmax(), total_by_op.max()

@st.cache_data(show_spinner=False)
def calc_stability(df, daily_avg: float, daily_values: pd.Series | None = None):
    # Pass a pre-aggregated daily series when it is already available.
    if daily_values is None:
        if df is None or df.empty:
            daily = pd.Series(dtype=float)
        else:
            daily = with_data(df).groupby("date")["value"].sum()
    else:
        daily = pd.to_numeric(daily_values, errors="coerce").dropna()
    if daily.empty: return 0.0, 0.0, "Немає даних"
    std = float(daily.std()); cv = (std / daily_avg * 100) if daily_avg > 0 else 0.0
    if cv < 15: interp = "🟢 Низька варіативність (≤15%)"
    elif cv < 30: interp = "🟡 Середня варіативність (15-30%)"
    else: interp = "🔴 Висока варіативність (>30%)"
    return std, cv, interp

@st.cache_data(show_spinner=False)
def _add_pct_of_month(frame, monthly_lookup, value_col="value"):
    frame = frame.copy()
    frame["month_key"] = frame["date"].dt.strftime("%Y-%m")
    frame["month_total"] = [monthly_lookup.get((m, o), np.nan) for m, o in zip(frame["month_key"], frame["operation"])]
    frame["pct_of_month"] = np.where(frame["month_total"] > 0, frame[value_col] / frame["month_total"] * 100, np.nan)
    frame["label"] = frame["pct_of_month"].apply(lambda x: f"{x:.1f}%" if pd.notna(x) else "")
    return frame
