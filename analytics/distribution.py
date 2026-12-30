from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from config import DensityStatistics

@st.cache_data(show_spinner=False)
def gaussian_kde_np(data, x_grid, bandwidth=None):
    data = np.asarray(data, dtype=float)
    data = data[np.isfinite(data)]
    x_grid = np.asarray(x_grid, dtype=float)
    n = len(data)
    if n == 0:
        return np.zeros_like(x_grid)

    std = float(np.std(data))
    if std == 0:
        bandwidth = 1.0
    elif bandwidth is None:
        bandwidth = 1.06 * std * n ** (-0.2)
    if bandwidth is None or not np.isfinite(bandwidth) or bandwidth <= 0:
        raise ValueError("bandwidth має бути додатним скінченним числом")

    # Chunk both axes so peak temporary memory stays bounded even when
    # both the sample and evaluation grid become large. The calculation
    # remains the exact Gaussian sum (no histogram approximation).
    result = np.zeros(len(x_grid), dtype=float)
    max_elements = 1_000_000
    grid_chunk = max(1, min(len(x_grid), int(np.sqrt(max_elements))))
    data_chunk = max(1, max_elements // grid_chunk)
    scale = n * bandwidth * np.sqrt(2 * np.pi)
    for grid_start in range(0, len(x_grid), grid_chunk):
        grid_stop = min(grid_start + grid_chunk, len(x_grid))
        grid_part = x_grid[grid_start:grid_stop]
        partial = np.zeros(len(grid_part), dtype=float)
        for data_start in range(0, n, data_chunk):
            data_part = data[data_start:data_start + data_chunk]
            u = (grid_part[:, None] - data_part[None, :]) / bandwidth
            partial += np.exp(-0.5 * u * u).sum(axis=1)
        result[grid_start:grid_stop] = partial / scale
    return result

@st.cache_data(show_spinner=False)
def analyze_density(group_names: list[str], dev_data: list[np.ndarray]) -> dict[str, DensityStatistics]:
    stats = {}
    for name, data in zip(group_names, dev_data):
        if data is None: continue
        data = np.asarray(data, dtype=float); data = data[np.isfinite(data)]
        if len(data) < 2: continue
        n = len(data); std_d = float(np.std(data, ddof=0)); median_d = float(np.median(data))
        p25, p75 = np.percentile(data, [25, 75]); iqr = float(p75 - p25)
        if n >= 3:
            try:
                skew_val = float(pd.Series(data).skew())
                if not np.isfinite(skew_val): skew_val = None
            except Exception: skew_val = None
        else: skew_val = None
        bins = max(2, min(12, n)); hist, edges = np.histogram(data, bins=bins)
        peak_idx = int(np.argmax(hist)); peak_center = float((edges[peak_idx] + edges[peak_idx + 1]) / 2)
        peak_count = int(hist[peak_idx]); peak_height_pct = float(peak_count / n * 100)
        if n < 5: width_key = "insufficient"; width_txt = f"σ = {std_d:.1f}%, але n = {n} — ненадійно"
        elif std_d < 15: width_key = "narrow"; width_txt = f"σ = {std_d:.1f}% — невеликий розкид"
        elif std_d < 30: width_key = "medium"; width_txt = f"σ = {std_d:.1f}% — помітний розкид"
        else: width_key = "wide"; width_txt = f"σ = {std_d:.1f}% — значний розкид"
        if skew_val is None: skew_txt = f"асиметрію оцінити неможливо (n = {n})"
        elif abs(skew_val) < 0.3: skew_txt = f"близький до симетричного (skew = {skew_val:+.2f})"
        elif skew_val > 0: skew_txt = f"зміщений вправо (skew = {skew_val:+.2f})"
        else: skew_txt = f"зміщений вліво (skew = {skew_val:+.2f})"
        if n < 3: reliability = "very_low"; reliability_txt = f"n = {n} — надто мало"
        elif n < 5: reliability = "low"; reliability_txt = f"n = {n} — дуже мала вибірка"
        elif n < 15: reliability = "low"; reliability_txt = f"n = {n} — мала вибірка"
        elif n < 20: reliability = "moderate"; reliability_txt = f"n = {n} — ще невелика"
        else: reliability = "good"; reliability_txt = f"n = {n} — достатньо"
        stats[name] = {
            "n": n, "std": std_d, "median": median_d, "q25": float(p25), "q75": float(p75), "iqr": iqr,
            "skew": skew_val, "peak": peak_center, "peak_pct": peak_height_pct, "peak_count": peak_count,
            "width_key": width_key, "width_txt": width_txt, "skew_txt": skew_txt,
            "reliability": reliability, "reliability_txt": reliability_txt,
            "min": float(data.min()), "max": float(data.max()),
        }
    return stats
