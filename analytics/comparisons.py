from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from config import SimilarityResult, COLOR_GOOD, COLOR_WARN, COLOR_BAD

@st.cache_data(show_spinner=False)
def calc_yoy_similarity(cur_series: pd.Series, prev_series: pd.Series, min_points: int = 3, key_mode: str = "mm-dd") -> SimilarityResult | None:
    """
    Рахує подібність між поточним рядом та аналогічним торішнім рядом.
    key_mode="mm-dd" вирівнює поточний і торішній ряди за датою (MM-DD).
    key_mode="month_num" вирівнює за номером місяця (1..12).
    """
    if cur_series is None or prev_series is None or cur_series.empty or prev_series.empty:
        return None

    c = cur_series.copy()
    p = prev_series.copy()

    if key_mode == "month_num":
        c.index = pd.Index(c.index, dtype=int)
        p.index = pd.Index(p.index, dtype=int)
    elif key_mode == "date":
        c.index = pd.to_datetime(c.index).normalize()
        p.index = pd.to_datetime(p.index).normalize() + pd.Timedelta(days=364)
    else:
        c.index = pd.to_datetime(c.index).strftime("%m-%d")
        p.index = pd.to_datetime(p.index).strftime("%m-%d")

    c = c.groupby(level=0).sum()
    p = p.groupby(level=0).sum()

    aligned = pd.DataFrame({"cur": c, "prev": p}).dropna()
    n = len(aligned)
    if n < min_points:
        return {"n_points": n, "insufficient": True, "unit_label": "місяців" if key_mode == "month_num" else "днів"}

    x = aligned["cur"].to_numpy(dtype=float)
    y = aligned["prev"].to_numpy(dtype=float)

    if np.std(x) > 0 and np.std(y) > 0:
        corr = float(np.corrcoef(x, y)[0, 1])
    else:
        corr = 1.0 if np.allclose(x, y) else 0.0
    corr = max(-1.0, min(1.0, corr))
    shape_score = (corr + 1.0) / 2.0 * 100.0

    denom = np.abs(x) + np.abs(y)
    valid = denom > 0
    smape = float(np.mean(2.0 * np.abs(x[valid] - y[valid]) / denom[valid]) * 100.0) if np.any(valid) else 0.0
    level_score = max(0.0, min(100.0, 100.0 - smape))

    similarity_idx = 0.6 * shape_score + 0.4 * level_score

    sum_cur, sum_prev = float(x.sum()), float(y.sum())
    total_delta_pct = ((sum_cur - sum_prev) / sum_prev * 100.0) if sum_prev > 0 else None

    if similarity_idx >= 75:
        tier_label = "🟢 Висока подібність"
        tier_color = COLOR_GOOD
    elif similarity_idx >= 50:
        tier_label = "🟡 Помірна подібність"
        tier_color = COLOR_WARN
    else:
        tier_label = "🔴 Низька подібність"
        tier_color = COLOR_BAD

    if corr >= 0.7:
        corr_note = "Синхронний ритм"
    elif corr >= 0.3:
        corr_note = "Частковий синхрон"
    elif corr > -0.3:
        corr_note = "Слабкий зв'язок"
    else:
        corr_note = "Протилежний рух"

    return {
        "n_points": n,
        "unit_label": "місяців" if key_mode == "month_num" else "днів",
        "insufficient": False,
        "corr": corr,
        "corr_note": corr_note,
        "smape": smape,
        "similarity_idx": similarity_idx,
        "tier_label": tier_label,
        "tier_color": tier_color,
        "total_delta_pct": total_delta_pct,
    }
