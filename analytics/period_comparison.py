from __future__ import annotations

import pandas as pd

from filters.periods import _anchor_for_shift, _period_bounds


def _comparison_windows(
    start: pd.Timestamp,
    end: pd.Timestamp,
    period_type: str,
    full_period_end: pd.Timestamp | None = None,
    custom: bool = False,
) -> tuple[tuple[pd.Timestamp, pd.Timestamp], tuple[pd.Timestamp, pd.Timestamp]]:
    """Build equal-progress previous-period and calendar-year comparison windows."""
    start = pd.Timestamp(start).normalize()
    end = pd.Timestamp(end).normalize()

    if custom:
        duration = end - start
        previous_end = start - pd.Timedelta(days=1)
        previous_start = previous_end - duration
    else:
        previous_anchor = _anchor_for_shift(period_type, start, 1)
        previous_start, previous_full_end, _ = _period_bounds(
            period_type, previous_anchor, None
        )
        previous_start = pd.Timestamp(previous_start).normalize()
        previous_full_end = pd.Timestamp(previous_full_end).normalize()

        if full_period_end is None:
            _, full_period_end, _ = _period_bounds(period_type, start, None)
        full_period_end = pd.Timestamp(full_period_end).normalize()

        # For an unfinished period, compare the same elapsed number of calendar
        # days from the beginning of the previous period, not its full duration.
        if end < full_period_end:
            elapsed = end - start
            previous_end = min(previous_full_end, previous_start + elapsed)
        else:
            previous_end = previous_full_end

    year_start = start - pd.DateOffset(years=1)
    year_end = end - pd.DateOffset(years=1)
    return (previous_start, previous_end), (year_start, year_end)


def calculate_period_comparison(
    df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    period_type: str,
    full_period_end: pd.Timestamp | None = None,
    custom: bool = False,
    operation_names: list[str] | None = None,
) -> dict:
    """Compare selected operation values with equivalent previous and prior-year periods.

    Day filters are intentionally not applied here. Only source rows marked as
    having data are included, so blank calendar days do not become zero values.
    If no operation list is supplied, the comparison uses the Total operation.
    """
    start = pd.Timestamp(start).normalize()
    end = pd.Timestamp(end).normalize()
    previous_range, year_range = _comparison_windows(
        start, end, period_type, full_period_end, custom
    )

    selected_names = ["Тотал"] if operation_names is None else list(operation_names)
    selected = df[df["operation"].isin(selected_names)].copy()
    if "has_data" in selected.columns:
        selected = selected[selected["has_data"].fillna(False)]

    def sum_range(date_range: tuple[pd.Timestamp, pd.Timestamp]) -> float:
        range_start, range_end = date_range
        values = selected.loc[
            selected["date"].between(range_start, range_end), "value"
        ]
        return float(pd.to_numeric(values, errors="coerce").fillna(0).sum())

    current_sum = sum_range((start, end))
    previous_sum = sum_range(previous_range)
    year_sum = sum_range(year_range)

    previous_delta = (
        (current_sum - previous_sum) / previous_sum * 100.0
        if previous_sum > 0 else None
    )
    year_delta = (
        (current_sum - year_sum) / year_sum * 100.0
        if year_sum > 0 else None
    )

    current_calendar_days = (end - start).days + 1
    previous_calendar_days = (previous_range[1] - previous_range[0]).days + 1

    def count_data_days(date_range: tuple[pd.Timestamp, pd.Timestamp]) -> int:
        range_start, range_end = date_range
        return int(selected.loc[
            selected["date"].between(range_start, range_end), "date"
        ].nunique())

    current_data_days = count_data_days((start, end))
    previous_data_days = count_data_days(previous_range)
    current_daily_avg = current_sum / current_data_days if current_data_days else 0.0
    previous_daily_avg = previous_sum / previous_data_days if previous_data_days else 0.0
    previous_daily_delta = (
        (current_daily_avg - previous_daily_avg) / previous_daily_avg * 100.0
        if previous_daily_avg > 0 else None
    )

    parts = []
    if previous_delta is not None:
        parts.append(f"Попер. період: {previous_delta:+.1f}%")
    if previous_daily_delta is not None and current_calendar_days != previous_calendar_days:
        parts.append(f"Сер./день: {previous_daily_delta:+.1f}%")
    if year_delta is not None:
        parts.append(f"Мин. рік: {year_delta:+.1f}%")

    def range_label(date_range: tuple[pd.Timestamp, pd.Timestamp]) -> str:
        return "–".join(d.strftime("%d.%m.%Y") for d in date_range)

    return {
        "text": "  ".join(parts) if parts else "—",
        "previous_delta_pct": previous_delta,
        "previous_daily_delta_pct": previous_daily_delta,
        "current_calendar_days": current_calendar_days,
        "previous_calendar_days": previous_calendar_days,
        "current_data_days": current_data_days,
        "previous_data_days": previous_data_days,
        "year_delta_pct": year_delta,
        "previous_range": previous_range,
        "year_range": year_range,
        "help": (
            f"Попередній період: {range_label(previous_range)} "
            f"({previous_calendar_days} календарних днів); поточний період — "
            f"{current_calendar_days} календарних днів. Середнє за день рахується "
            f"лише за {current_data_days} і {previous_data_days} датами з даними відповідно. "
            f"Аналогічний період минулого року: {range_label(year_range)}. "
            + (
                "Розрахунок за даними «Тотал», без фільтрів по днях."
                if selected_names == ["Тотал"]
                else f"Розрахунок за вибраними операціями ({len(selected_names)}), без фільтрів по днях."
            )
        ),
    }
