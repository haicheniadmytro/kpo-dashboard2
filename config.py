from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import TypedDict

SPREADSHEET_ID = "1STX1vgDAk3zVDshXdZmTgJJSvQNCN4WmmftOskwymYI"
KYIV_TZ = ZoneInfo("Europe/Kyiv")

MONTHS = {
    "Січень": 1, "Лютий": 2, "Березень": 3, "Квітень": 4, "Травень": 5, "Червень": 6,
    "Липень": 7, "Серпень": 8, "Вересень": 9, "Жовтень": 10, "Листопад": 11, "Грудень": 12,
}

OPERATIONS = [
    "Бонуси", "Призупинка", "Відновлення", "Відміна SF",
    "Переоформлення", "Закриття контракта", "Со-доступ", "Зміна дати активації", "Loyalty",
]

ALIASES = {"Зміна дати активації": "Зміна дати активації"}

WEEKDAY_UA = {"Monday": "Пн", "Tuesday": "Вт", "Wednesday": "Ср", "Thursday": "Чт",
              "Friday": "Пт", "Saturday": "Сб", "Sunday": "Нд"}
WEEKDAY_ORDER_UA = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]

APPROVAL_GOOD_THRESHOLD = 90
APPROVAL_WARN_THRESHOLD = 80
COLOR_GOOD = "#06d6a0"; COLOR_WARN = "#ffb703"; COLOR_BAD = "#ef476f"

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


class StatisticalForecast(TypedDict):
    base: float
    min: float | None
    max: float | None
    avg_daily: float
    std_daily: float
    fact: float
    days_passed: int
    total_days: int
    remaining_days: int
    n_days: int
    range_available: bool


class SeasonalForecast(TypedDict):
    base: float
    min: float
    max: float
    seasonality_factor: float
    fact: float
    days_passed: int
    total_days: int
    remaining_days: int
    prev_fact_sum: float
    prev_remaining_sum: float
    forecast_remaining: float
    has_prev_year: bool
    prev_period: str
    range_available: bool


class DensityStatistics(TypedDict):
    n: int
    std: float
    median: float
    q25: float
    q75: float
    iqr: float
    skew: float | None
    peak: float
    peak_pct: float
    peak_count: int
    width_key: str
    width_txt: str
    skew_txt: str
    reliability: str
    reliability_txt: str
    min: float
    max: float


class SimilarityResult(TypedDict, total=False):
    n_points: int
    unit_label: str
    insufficient: bool
    corr: float
    corr_note: str
    smape: float
    similarity_idx: float
    tier_label: str
    tier_color: str
    total_delta_pct: float | None


# ============================================================
