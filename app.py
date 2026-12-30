import re
import logging
import os
import subprocess
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from config import (
    SPREADSHEET_ID, KYIV_TZ, MONTHS, OPERATIONS, ALIASES,
    WEEKDAY_UA, WEEKDAY_ORDER_UA,
    APPROVAL_GOOD_THRESHOLD, APPROVAL_WARN_THRESHOLD,
    COLOR_GOOD, COLOR_WARN, COLOR_BAD, logger,
    StatisticalForecast, SeasonalForecast, DensityStatistics, SimilarityResult,
)
from utils.dates import now_kyiv, now_kyiv_exact
from data.parser import (
    DAY_HEADER_RE, is_empty_cell, normalize_operation, as_number,
    parse_month_header, _find_month_blocks, _find_total_row,
    _detect_day_columns, _looks_like_operation_label, _build_day_spans,
    _discover_year_sheets,
)
from data.source import load_data
from filters.periods import _period_bounds, _anchor_for_shift, _list_available_periods
from ui.components import custom_metric, metric_group, approval_rate_color, approval_rate_tier, cv_color, APPROVAL_TIER_COLOR_MAP
from analytics.metrics import (
    with_data, calc_busiest_weekday, calc_busiest_operation,
    calc_stability, _add_pct_of_month,
)
from analytics.anomalies import (
    detect_anomalies, explain_anomaly_operations, detect_approval_anomalies,
)
from analytics.distribution import gaussian_kde_np, analyze_density
from analytics.forecasts import forecast_scenarios, backtest_forecasts
from analytics.comparisons import calc_yoy_similarity
from analytics.charts import _style_line_traces
from ui.pages.context import PageContext
from ui.pages.overview import render as render_overview
from ui.pages.dynamics import render as render_dynamics
from ui.pages.operations import render as render_operations
from ui.pages.workload import render as render_workload
from ui.pages.comparisons import render as render_comparisons
from ui.pages.year_summary import render as render_year_summary


# ============================================================
# 0. Build info
# ============================================================
@st.cache_data
def _get_build_info():
    app_dir = os.path.dirname(os.path.abspath(__file__))
    app_file = os.path.abspath(__file__)
    try:
        dt = datetime.fromtimestamp(os.path.getmtime(app_file))
        build_date = dt.strftime("%Y-%m-%d"); build_time = dt.strftime("%H:%M")
    except Exception:
        build_date = "—"; build_time = "—"
    build_number = "?"; commit_hash = None; commit_subject = None
    try:
        res = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=app_dir, capture_output=True, text=True, timeout=2)
        if res.returncode == 0 and res.stdout.strip(): build_number = res.stdout.strip()
        res = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=app_dir, capture_output=True, text=True, timeout=2)
        if res.returncode == 0 and res.stdout.strip(): commit_hash = res.stdout.strip()
        res = subprocess.run(["git", "log", "-1", "--pretty=%s"], cwd=app_dir, capture_output=True, text=True, timeout=2)
        if res.returncode == 0 and res.stdout.strip(): commit_subject = res.stdout.strip()
    except Exception:
        pass
    return build_number, build_date, build_time, commit_hash, commit_subject


(APP_BUILD_NUMBER, APP_BUILD_DATE, APP_BUILD_TIME, APP_COMMIT_HASH, APP_COMMIT_SUBJECT) = _get_build_info()


# ============================================================
# 0b. Версія та історія змін із CHANGELOG.md
# ============================================================
def _load_changelog():
    """Читає версію, дати та повну історію змін із CHANGELOG.md."""
    changelog_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md")
    try:
        with open(changelog_path, "r", encoding="utf-8") as changelog_file:
            content = changelog_file.read()
    except OSError:
        logging.warning("Не вдалося прочитати CHANGELOG.md")
        return "—", []

    sections = re.findall(
        r"(?ms)^## \[(\d+\.\d+\.\d+)\](?:\s+-\s+(\d{4}-\d{2}-\d{2})(?:\s+\(орієнтовно\))?)?\s*\n(.*?)(?=^## \[|\Z)",
        content,
    )
    if not sections:
        logging.warning("У CHANGELOG.md не знайдено записів із версіями")
        return "—", []

    changes = [(version, release_date, "орієнтовно" in content.split(f"## [{version}]", 1)[1].split("\n", 1)[0], details.strip()) for version, release_date, details in sections]
    return changes[0][0], changes


APP_VERSION, ALL_CHANGES = _load_changelog()


# ============================================================
# 1. Конфігурація
# ============================================================
st.set_page_config(page_title="KPO Dashboard", page_icon="📊", layout="wide")

# Автоматичне оновлення всієї сторінки кожні 30 хвилин без сторонніх залежностей.
st.components.v1.html(
    """
    <script>
      window.setTimeout(() => window.parent.location.reload(), 30 * 60 * 1000);
    </script>
    """,
    height=0,
)

try:
    _st_ver = tuple(map(int, st.__version__.split(".")[:2]))
except Exception:
    _st_ver = (0, 0)
STREAMLIT_SUPPORTS_CLICK = _st_ver >= (1, 35)


# ============================================================
# 2. Тема
# ============================================================
KPO_BG = "#0b0f17"; KPO_CARD_BG = "#131824"; KPO_BORDER = "#1f2733"
KPO_TEXT = "#e6edf3"; KPO_TEXT_MUTED = "#8b98a9"
KPO_CYAN = "#00d9ff"; KPO_AMBER = "#ffb703"; KPO_GREEN = "#06d6a0"; KPO_RED = "#ef476f"
KPO_PURPLE = "#8338ec"; KPO_ORANGE = "#f4a261"; KPO_BLUE = "#4cc9f0"; KPO_PINK = "#ff6b9d"

KPO_COLORWAY = [KPO_CYAN, KPO_AMBER, KPO_GREEN, KPO_RED, KPO_PURPLE, KPO_ORANGE, KPO_BLUE, KPO_PINK]
KPO_HEAT_SCALE = [[0.0, "#0b0f17"], [0.5, "#0d5c73"], [1.0, KPO_CYAN]]

_kpo_dark_template = go.layout.Template(layout=go.Layout(
    paper_bgcolor=KPO_BG, plot_bgcolor=KPO_BG,
    font=dict(color=KPO_TEXT, family="Inter, sans-serif"),
    colorway=KPO_COLORWAY,
    xaxis=dict(gridcolor=KPO_BORDER, zerolinecolor=KPO_BORDER, linecolor=KPO_BORDER),
    yaxis=dict(gridcolor=KPO_BORDER, zerolinecolor=KPO_BORDER, linecolor=KPO_BORDER),
    legend=dict(bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor=KPO_CARD_BG, font_color=KPO_TEXT, bordercolor=KPO_BORDER),
    colorscale=dict(sequential=KPO_HEAT_SCALE),
))
pio.templates["kpo_dark"] = _kpo_dark_template
pio.templates.default = "kpo_dark"


# ============================================================
# 3. Константи
# ============================================================
# 6. Парсинг
# ============================================================
# 7. Google Sheets
# ============================================================
# ============================================================
# 8. Хелпери
# ============================================================
def render_similarity_block(title: str, sim_dict: SimilarityResult | None, context_label: str = "", expander_key: str | None = None):
    """Малює блок коефіцієнтів подібності з іконками '?' (пояснення при наведенні)."""
    if sim_dict is None:
        return
    if sim_dict.get("insufficient"):
        st.caption(
            f"ℹ️ {title}: недостатньо спільних точок для розрахунку подібності "
            f"(збіглося {sim_dict['n_points']} {sim_dict['unit_label']}, потрібно ≥ 3)."
        )
        return

    help_idx = (
        "Індекс подібності (0–100%): 60% — подібність форми/ритму за кореляцією Пірсона, "
        "40% — близькість значень за симетричною відносною різницею (sMAPE). "
        "≥75% — висока, 50–74% — помірна, <50% — низька."
    )
    help_corr = (
        "Кореляція Пірсона (r від -1.0 до +1.0): показує, чи синхронно ростуть і падають точки "
        "незалежно від загального обсягу. Близько +1.0 — однаковий ритм, 0 — немає зв'язку, <0 — протилежний рух."
    )
    help_smape = (
        "Середня відносна різниця (sMAPE, %): наскільки в середньому відрізняються значення "
        "у спільні точки (0% означає повний збіг чисел). Нижче — сумарна дельта за спільний період."
    )

    delta_txt = f"Сумарно: {sim_dict['total_delta_pct']:+.1f}%" if sim_dict["total_delta_pct"] is not None else "Сумарно: —"
    sub_caption = f" · {context_label}" if context_label else ""
    st.markdown(f"**🔗 {title}**{sub_caption} · *спільних {sim_dict['unit_label']}: {sim_dict['n_points']}*")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            custom_metric(
                "Індекс подібності",
                f"{sim_dict['similarity_idx']:.1f}%",
                help_text=help_idx,
                color=sim_dict["tier_color"],
                compact=True,
            )
            + f"<div style='font-size:0.78rem; color:#8b98a9; margin-top:-0.25rem; margin-bottom:0.4rem;'>{sim_dict['tier_label']}</div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            custom_metric(
                "Кореляція форми (r)",
                f"{sim_dict['corr']:+.2f}",
                help_text=help_corr,
                color=KPO_CYAN if sim_dict["corr"] >= 0.5 else KPO_TEXT,
                compact=True,
            )
            + f"<div style='font-size:0.78rem; color:#8b98a9; margin-top:-0.25rem; margin-bottom:0.4rem;'>{sim_dict['corr_note']}</div>",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            custom_metric(
                "Сер. різниця (sMAPE)",
                f"{sim_dict['smape']:.1f}%",
                help_text=help_smape,
                color=KPO_AMBER if sim_dict["smape"] > 25 else KPO_TEXT,
                compact=True,
            )
            + f"<div style='font-size:0.78rem; color:#8b98a9; margin-top:-0.25rem; margin-bottom:0.4rem;'>{delta_txt}</div>",
            unsafe_allow_html=True,
        )


# ============================================================
# 9. Основна
# ============================================================
st.title("📊 Dashboard погоджень КПО")

try:
    df, load_warnings, load_debug_info, source_loaded_at = load_data()
    st.caption(
        f"Останнє оновлення даних: {source_loaded_at.strftime('%d.%m.%Y, %H:%M')} · час Києва"
    )
except Exception as exc:
    st.error("Не вдалося завантажити Google Таблицю.")
    st.code(str(exc))
    st.info("Перевір: 1) Google Sheets API, 2) доступ service account, 3) secrets у Streamlit.")
    st.stop()

_monthly_lookup_full = (df.assign(month_key=lambda d: d["date"].dt.strftime("%Y-%m"))
                         .groupby(["month_key", "operation"])["value"].sum().to_dict())


def _is_critical_warning(w: str) -> bool:
    if w.startswith("ℹ️"): return False
    if w.startswith("⚠️") or w.startswith("❗"): return True
    return False


critical_warnings = [w for w in load_warnings if _is_critical_warning(w)]
informational_warnings = [w for w in load_warnings if not _is_critical_warning(w)]


# ============================================================
# 10. Сайдбар
# ============================================================
today = now_kyiv()


def _reset_day_filters():
    st.session_state["min_qty_input"] = 0
    st.session_state["pct_min_input"] = 0.0
    st.session_state["pct_max_input"] = 100.0


def _reset_all_filters():
    for k in list(st.session_state.keys()):
        if k.startswith("q_") or k == "period_mode":
            del st.session_state[k]
    _reset_day_filters()


st.sidebar.header("Фільтри")

# Річні підсумки доступні для поточного року з 20 грудня.
_year_summary_selected = None
if st.sidebar.button("📅 Підсумки року", use_container_width=True, key="open_year_summary_picker"):
    st.session_state["show_year_summary_picker"] = True

if st.session_state.get("show_year_summary_picker", False):
    _available_summary_years = sorted(
        int(y) for y in df["year"].dropna().unique()
        if int(y) < today.year or (int(y) == today.year and (today.month, today.day) >= (12, 20))
    )
    if _available_summary_years:
        if st.sidebar.button("Закрити вкладку підсумків", use_container_width=True, key="close_year_summary"):
            st.session_state.pop("year_summary_year", None)
            st.session_state["show_year_summary_picker"] = False
            st.rerun()
        _picked_summary_year = st.sidebar.selectbox(
            "Оберіть рік",
            options=_available_summary_years,
            index=None,
            placeholder="Оберіть рік…",
            key="year_summary_year",
        )
        if _picked_summary_year is not None:
            _year_summary_selected = int(_picked_summary_year)
    else:
        st.sidebar.info("Поки немає доступних років для підсумків.")

period_mode = st.sidebar.radio("Період", options=["За місяцями", "Швидкі періоди"], index=0, key="period_mode")

custom_range = None; selected_years = []; selected_months = []
min_date = df["date"].min(); max_date = df["date"].max()
if "has_data" in df.columns and bool(df["has_data"].any()): last_data_date = df[df["has_data"]]["date"].max()
else: last_data_date = max_date
if last_data_date > today: last_data_date = today
max_selectable = last_data_date.date()

if period_mode == "За місяцями":
    years = sorted(df["year"].unique()); current_year = today.year
    default_years = [current_year] if current_year in years else [years[-1]] if years else []
    selected_years = st.sidebar.multiselect("Рік", options=years, default=default_years)
    available_months = df[df["year"].isin(selected_years)]["month"].drop_duplicates().sort_values().tolist()
    if len(selected_years) == 1 and selected_years[0] != current_year: default_months = available_months
    else:
        cms = today.strftime("%Y-%m")
        default_months = [cms] if cms in available_months else (available_months[-1:] if available_months else [])
    selected_months = st.sidebar.multiselect("Місяць", options=available_months, default=default_months,
                                              format_func=lambda x: pd.Period(x).strftime("%m.%Y"))
else:
    labels = {"day": "День", "week": "Тиждень", "decade": "Декада", "month": "Місяць",
              "quarter": "Квартал", "halfyear": "Півріччя", "year": "Рік", "custom": "Свій"}
    period_type = st.sidebar.radio("Тип", options=list(labels.keys()), format_func=lambda k: labels[k],
                                    horizontal=False, key="q_period_type")
    if period_type == "custom":
        default_start = max(min_date, last_data_date - pd.Timedelta(days=13))
        if default_start.date() > max_selectable: default_start = last_data_date
        dr = st.sidebar.date_input("Діапазон дат", value=(default_start.date(), last_data_date.date()),
                                    min_value=min_date.date(), max_value=max_selectable, key="q_custom_range")
        if isinstance(dr, tuple) and len(dr) == 2: custom_range = (pd.Timestamp(dr[0]), pd.Timestamp(dr[1]))
        else:
            single = dr[0] if isinstance(dr, tuple) else dr
            custom_range = (pd.Timestamp(single), pd.Timestamp(single))
            st.sidebar.info("Оберіть другу дату.")
        if custom_range[0] > custom_range[1]: custom_range = (custom_range[1], custom_range[0])
        selected_years = sorted({custom_range[0].year, custom_range[1].year})
        selected_months = sorted({d.strftime("%Y-%m") for d in pd.date_range(custom_range[0], custom_range[1], freq="D")})
    else:
        def _has_shift(shift):
            anchor = _anchor_for_shift(period_type, today, shift)
            s, e, _ = _period_bounds(period_type, anchor, None)
            return ((df["date"] >= s) & (df["date"] <= e)).any()
        shift_options = []; shift_labels = []
        if _has_shift(0): shift_options.append(0); shift_labels.append("Цей")
        if _has_shift(1): shift_options.append(1); shift_labels.append("Минулий")
        if _has_shift(2): shift_options.append(2); shift_labels.append("Позаминулий")
        shift_options.append("custom"); shift_labels.append("Конкретний")
        if not shift_options:
            st.sidebar.warning("Немає даних за жоден період цього типу."); st.stop()
        shift_choice = st.sidebar.radio("Прив'язка", options=shift_options,
                                         format_func=lambda k: shift_labels[shift_options.index(k)],
                                         index=0, key=f"q_shift_{period_type}")
        if shift_choice == "custom":
            avail = _list_available_periods(period_type, list(df["date"]))
            if not avail:
                st.sidebar.warning("Немає доступних періодів."); st.stop()
            avail_labels = [lbl for _, lbl in avail]
            picked = st.sidebar.selectbox("Конкретний період", options=avail_labels, index=0,
                                           key=f"q_pick_{period_type}")
            anchor = next(s for s, lbl in avail if lbl == picked)
        else:
            anchor = _anchor_for_shift(period_type, today, shift_choice)
        s, e, active_label = _period_bounds(period_type, anchor, None)
        e_eff = min(e, today)
        custom_range = (s, e_eff)
        selected_years = sorted({s.year, e_eff.year})
        selected_months = sorted({d.strftime("%Y-%m") for d in pd.date_range(s, e_eff, freq="D")})
        st.sidebar.caption(f"📅 {active_label} · {s.strftime('%d.%m.%Y')} – {e_eff.strftime('%d.%m.%Y')}")

if period_mode == "За місяцями":
    if selected_months:
        sm = sorted(selected_months)
        st.sidebar.caption(f"📅 {pd.Period(sm[0]).strftime('%m.%Y')}"
                           + (f" – {pd.Period(sm[-1]).strftime('%m.%Y')}" if len(sm) > 1 else ""))
elif custom_range is not None:
    st.sidebar.caption(f"📅 {custom_range[0].strftime('%d.%m.%Y')} – {custom_range[1].strftime('%d.%m.%Y')} "
                       f"({(custom_range[1] - custom_range[0]).days + 1} дн.)")

operation_mode = st.sidebar.radio("Режим показу", options=["Тотал", "Вибрані операції"], index=0)
_present_ops = set(df["operation"].unique()) - {"Тотал"}
all_ops = [op for op in OPERATIONS if op in _present_ops]
all_ops += sorted(_present_ops - set(all_ops))
if operation_mode == "Тотал": selected_operations = ["Тотал"]
else:
    default_ops = all_ops if all_ops else []
    selected_operations = st.sidebar.multiselect("Операції", options=all_ops, default=default_ops)
    if not selected_operations:
        st.sidebar.warning("Виберіть хоча б одну операцію.")
        selected_operations = ["Тотал"]

_prev_year_available = False
if period_mode == "За місяцями" and selected_months:
    for m in selected_months:
        prev_m = f"{pd.Period(m).year - 1}-{pd.Period(m).month:02d}"
        if (df["month"] == prev_m).any(): _prev_year_available = True; break
elif custom_range is not None:
    _prev_calendar_s = custom_range[0] - pd.DateOffset(years=1)
    _prev_calendar_e = custom_range[1] - pd.DateOffset(years=1)
    _prev_weekday_s = custom_range[0] - pd.Timedelta(days=364)
    _prev_weekday_e = custom_range[1] - pd.Timedelta(days=364)
    _prev_year_available = (
        ((df["date"] >= _prev_calendar_s) & (df["date"] <= _prev_calendar_e))
        | ((df["date"] >= _prev_weekday_s) & (df["date"] <= _prev_weekday_e))
    ).any()

compare_prev_year = st.sidebar.checkbox("Показати аналогічний період торік", value=False,
                                          disabled=not _prev_year_available,
                                          help=None if _prev_year_available else "Дані за минулий рік недоступні")
yoy_compare_mode = "За календарними датами"
if compare_prev_year:
    yoy_compare_mode = st.sidebar.radio(
        "Режим порівняння",
        options=["За календарними датами", "За днями тижня"],
        index=1,
        help="За днями тижня зіставляє дати з інтервалом 52 тижні (364 дні).",
        key="yoy_compare_mode",
    )
yoy_day_shift = pd.Timedelta(days=364) if yoy_compare_mode == "За днями тижня" else pd.DateOffset(years=1)

st.sidebar.divider()
st.sidebar.subheader("Фільтри по днях")

_total_only = df[df["operation"] == "Тотал"]
if "has_data" in _total_only.columns and bool(_total_only["has_data"].any()):
    _max_daily_possible = int(max(1, _total_only[_total_only["has_data"]].groupby("date")["value"].sum().max()))
else: _max_daily_possible = 1000

min_qty = st.sidebar.number_input("Мін. кількість за день", min_value=0, max_value=_max_daily_possible,
                                    value=0, step=1, key="min_qty_input")
pct_col1, pct_col2 = st.sidebar.columns(2)
pct_min = pct_col1.number_input("% погоджень — мін", min_value=0.0, max_value=100.0,
                                  value=0.0, step=0.1, format="%.1f", key="pct_min_input")
pct_max = pct_col2.number_input("% погоджень — макс", min_value=0.0, max_value=100.0,
                                  value=100.0, step=0.1, format="%.1f", key="pct_max_input")
if pct_min > pct_max:
    pct_min, pct_max = pct_max, pct_min
    st.sidebar.warning("Мін і макс % поміняно місцями.")

st.sidebar.divider()
st.sidebar.subheader("Налаштування графіків")
smooth_enabled = st.sidebar.checkbox("Згладжування динаміки (ковзне середнє)", value=False)
smooth_window = 7
if smooth_enabled:
    smooth_window = st.sidebar.selectbox("Вікно згладжування (дні)", [3, 5, 7, 14], index=2)

st.sidebar.divider()
st.sidebar.button("🔄 Скинути всі фільтри", use_container_width=True, on_click=_reset_all_filters)


# ============================================================
# 11. Фільтрація
# ============================================================
if operation_mode == "Тотал": op_mask = df["operation"] == "Тотал"
else: op_mask = df["operation"].isin(selected_operations)

if period_mode == "За місяцями":
    filtered = df[df["year"].isin(selected_years) & df["month"].isin(selected_months) & op_mask].copy()
    _period_base_mask = df["year"].isin(selected_years) & df["month"].isin(selected_months)
else:
    if custom_range is None:
        st.warning("Не вдалось визначити період."); st.stop()
    filtered = df[(df["date"] >= custom_range[0]) & (df["date"] <= custom_range[1]) & op_mask].copy()
    _period_base_mask = (df["date"] >= custom_range[0]) & (df["date"] <= custom_range[1])

filtered = filtered[filtered["date"] <= today]
_period_base_mask &= df["date"] <= today

# Calendar days belonging to the selected period(s), including leading/trailing
# days that may not yet have values in Google Sheets.
if period_mode == "За місяцями":
    _date_values = set()
    for month_value in selected_months:
        month_period = pd.Period(month_value, freq="M")
        month_start = month_period.start_time.normalize()
        month_end = min(month_period.end_time.normalize(), today)
        if month_start <= month_end:
            _date_values.update(pd.date_range(month_start, month_end, freq="D"))
    _selected_period_dates = pd.DatetimeIndex(sorted(_date_values))
elif custom_range is not None and custom_range[0] <= min(custom_range[1], today):
    _selected_period_dates = pd.date_range(
        custom_range[0], min(custom_range[1], today), freq="D"
    )
else:
    _selected_period_dates = pd.DatetimeIndex([])

# Check actual source data before applying quantity / approval filters.
period_data = with_data(filtered)
if period_data.empty:
    if operation_mode == "Тотал":
        st.info("📭 **За вибраний період ще немає внесених даних.**")
    else:
        st.info("📭 **За вибраний період немає внесених даних для вибраних операцій.**")
    st.stop()

_dates_with_data_before_day_filters = set(period_data["date"].dropna())


def _apply_day_filters(
    frame: pd.DataFrame,
    min_qty_value: int,
    pct_min_value: float,
    pct_max_value: float,
) -> tuple[pd.DataFrame, int, int, set[pd.Timestamp]]:
    frame = frame.copy()
    if frame.empty: return frame, 0, 0, set()
    daily_agg = frame.groupby("date", as_index=False).agg(
        value=("value", "sum"), sum_true=("sum_true", "sum"),
        sum_false=("sum_false", "sum"), has_data=("has_data", "any"))
    if "has_data" in daily_agg.columns: daily_agg = daily_agg[daily_agg["has_data"]]
    daily_agg["day_total"] = daily_agg["sum_true"] + daily_agg["sum_false"]
    daily_agg["day_pct"] = np.where(daily_agg["day_total"] > 0,
                                     daily_agg["sum_true"] / daily_agg["day_total"] * 100, 0.0)
    pass_qty = daily_agg["value"] >= min_qty_value
    pass_pct = (daily_agg["day_pct"] >= pct_min_value - 1e-9) & (daily_agg["day_pct"] <= pct_max_value + 1e-9)
    keep_dates = set(daily_agg.loc[pass_qty & pass_pct, "date"])
    return frame[frame["date"].isin(keep_dates)], len(keep_dates), len(daily_agg), keep_dates


filtered, _kept_days, _total_days, _kept_dates = _apply_day_filters(filtered, min_qty, pct_min, pct_max)

if not filtered.empty:
    st.sidebar.caption(f"📊 Показано {_kept_days} з {_total_days} днів у динаміці")

if filtered.empty:
    st.warning("🔍 **Фільтри по днях відсіяли всі дні.** Спробуйте розширити «мін. кількість» / «% погоджень» "
               "або натиснути «Скинути всі фільтри».")
    st.stop()

filtered_stats = with_data(filtered)
if filtered_stats.empty:
    st.info("Дані ще не внесені для жодного дня — статистика недоступна, показано лише графіки.")


# ============================================================
# 12. Метрики
# ============================================================
# Aggregate once by day and reuse the result for daily KPIs, weekdays,
# weekends and stability calculations.
daily_metrics = filtered_stats.groupby("date", as_index=False).agg(
    value=("value", "sum"),
    sum_true=("sum_true", "sum"),
    sum_false=("sum_false", "sum"),
    weekday=("weekday", "first"),
    is_weekend=("is_weekend", "first"),
)
daily_total = daily_metrics.set_index("date")["value"]
total_value = float(daily_total.sum()) if not daily_total.empty else 0.0
daily_avg = float(daily_total.mean()) if not daily_total.empty else 0.0

weekday_daily = daily_metrics.loc[~daily_metrics["is_weekend"], "value"]
weekend_daily = daily_metrics.loc[daily_metrics["is_weekend"], "value"]
daily_avg_weekday = float(weekday_daily.mean()) if not weekday_daily.empty else None
daily_avg_weekend = float(weekend_daily.mean()) if not weekend_daily.empty else None

peak = float(daily_total.max()) if not daily_total.empty else 0.0
peak_date = daily_total.idxmax() if not daily_total.empty else None
min_val = float(daily_total.min()) if not daily_total.empty else 0.0
peak_avg_ratio = peak / daily_avg if daily_avg > 0 else 0.0

weekday_avg = daily_metrics.groupby("weekday")["value"].mean() if not daily_metrics.empty else pd.Series(dtype=float)
busiest_weekday = weekday_avg.idxmax() if not weekday_avg.empty else None
busiest_weekday_val = float(weekday_avg.max()) if not weekday_avg.empty else None

_period_ops_mask = _period_base_mask & df["date"].isin(_kept_dates) & (df["operation"] != "Тотал")
period_ops = with_data(df[_period_ops_mask])

# One operation-level aggregation feeds both the leader KPI and approval table.
if not period_ops.empty:
    operation_agg = period_ops.groupby("operation", as_index=False).agg(
        value=("value", "sum"),
        sum_true=("sum_true", "sum"),
        sum_false=("sum_false", "sum"),
    )
    operation_agg["total"] = operation_agg["sum_true"] + operation_agg["sum_false"]
    approval_by_op = operation_agg[operation_agg["total"] > 0].copy()
    approval_by_op["approval_rate"] = (
        approval_by_op["sum_true"] / approval_by_op["total"] * 100
    ).round(1)
    approval_by_op = approval_by_op.sort_values("approval_rate", ascending=False)

    busiest_source_agg = operation_agg
    if operation_mode != "Тотал":
        busiest_source_agg = operation_agg[operation_agg["operation"].isin(selected_operations)]
    if busiest_source_agg.empty:
        busiest_op, busiest_op_val = None, None
    else:
        busiest_row = busiest_source_agg.loc[busiest_source_agg["value"].idxmax()]
        busiest_op, busiest_op_val = str(busiest_row["operation"]), float(busiest_row["value"])
else:
    operation_agg = pd.DataFrame(columns=["operation", "value", "sum_true", "sum_false", "total"])
    approval_by_op = pd.DataFrame(columns=["operation", "sum_true", "sum_false", "total", "approval_rate"])
    busiest_op, busiest_op_val = None, None

std, cv, cv_interp = calc_stability(filtered, daily_avg, daily_metrics["value"])

if not filtered_stats.empty:
    sum_true_total = float(filtered_stats["sum_true"].sum())
    sum_false_total = float(filtered_stats["sum_false"].sum())
    total_ratio = sum_true_total + sum_false_total
    approval_rate_val = (sum_true_total / total_ratio * 100) if total_ratio > 0 else 0
    approval_rate_str = f"{approval_rate_val:.1f}%" if total_ratio > 0 else "—"
    approval_rate_available = total_ratio > 0
else:
    sum_true_total = sum_false_total = 0.0
    approval_rate_val = 0; approval_rate_str = "—"; approval_rate_available = False

# ============================================================
# 12b. MoM/YoY
# ============================================================
comparison_parts = []
if period_mode == "За місяцями" and len(selected_months) == 1 and operation_mode == "Тотал":
    current_period = pd.Period(selected_months[0]); today_comp = now_kyiv(); prev_period = current_period - 1
    _full_cur = with_data(df[(df["month"] == str(current_period)) & (df["operation"] == "Тотал") & (df["date"] <= today_comp)])
    if not _full_cur.empty:
        last_data_day_period = min(int(_full_cur["date"].max().day), today_comp.day)
        if current_period.end_time <= today_comp:
            cur_sum = _full_cur["value"].sum()
            prev_sum = with_data(df[(df["month"] == str(prev_period)) & (df["operation"] == "Тотал")])["value"].sum()
            delta_prev = ((cur_sum - prev_sum) / prev_sum * 100) if prev_sum > 0 else None
        else:
            cur_sum = _full_cur[_full_cur["date"].dt.day <= last_data_day_period]["value"].sum()
            day_limit_prev = min(last_data_day_period, prev_period.days_in_month)
            prev_sum = with_data(df[(df["month"] == str(prev_period)) & (df["operation"] == "Тотал")
                                    & (df["date"].dt.day <= day_limit_prev)])["value"].sum()
            delta_prev = ((cur_sum - prev_sum) / prev_sum * 100) if prev_sum > 0 else None
        if delta_prev is not None: comparison_parts.append(f"Попер. міс: {delta_prev:+.1f}%")
        prev_year_period = pd.Period(year=current_period.year - 1, month=current_period.month, freq="M")
        has_prev_year = (df["month"] == str(prev_year_period)).any()
        if has_prev_year:
            if current_period.end_time <= today_comp:
                cur_sum = _full_cur["value"].sum()
                prev_year_sum = with_data(df[(df["month"] == str(prev_year_period)) & (df["operation"] == "Тотал")])["value"].sum()
                delta_year = ((cur_sum - prev_year_sum) / prev_year_sum * 100) if prev_year_sum > 0 else None
            else:
                cur_sum = _full_cur[_full_cur["date"].dt.day <= last_data_day_period]["value"].sum()
                day_limit_prev_year = min(last_data_day_period, prev_year_period.days_in_month)
                prev_year_sum = with_data(df[(df["month"] == str(prev_year_period)) & (df["operation"] == "Тотал")
                                              & (df["date"].dt.day <= day_limit_prev_year)])["value"].sum()
                delta_year = ((cur_sum - prev_year_sum) / prev_year_sum * 100) if prev_year_sum > 0 else None
            if delta_year is not None: comparison_parts.append(f"Мин. рік: {delta_year:+.1f}%")

comparison_text = "  ".join(comparison_parts) if comparison_parts else "—"


# ============================================================
# 12c. Частка дня у місяці
# ============================================================
# ============================================================
# 13. Верстка
# ============================================================
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');
    html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; }}
    .stApp {{ background-color: {KPO_BG}; }}
    .metric-container {{
        background: {KPO_CARD_BG}; border: 1px solid {KPO_BORDER}; border-left: 3px solid {KPO_CYAN};
        border-radius: 8px; padding: 0.65rem 0.9rem; margin-bottom: 0.5rem;
        transition: border-left-color 0.15s ease; overflow: hidden; box-sizing: border-box;
    }}
    .metric-container:hover {{ border-left-color: {KPO_AMBER}; }}
    .metric-group {{
        background: {KPO_CARD_BG}; border: 1px solid {KPO_BORDER}; border-left: 3px solid {KPO_CYAN};
        border-radius: 8px; padding: 0.55rem 0.85rem; margin-bottom: 0.5rem;
        transition: border-left-color 0.15s ease; overflow: hidden; box-sizing: border-box;
    }}
    .metric-group:hover {{ border-left-color: {KPO_AMBER}; }}
    .metric-group-title {{
        font-size: 0.7rem !important; font-weight: 600; text-transform: uppercase;
        letter-spacing: 0.08em; color: #b4c2d3 !important;
        margin-bottom: 0.45rem; padding-bottom: 0.32rem; border-bottom: 1px solid {KPO_BORDER};
        white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}
    .group-metric-row {{
        display: flex; justify-content: space-between; align-items: center;
        padding: 0.32rem 0; gap: 0.4rem; min-width: 0;
    }}
    .group-metric-row + .group-metric-row {{ border-top: 1px solid rgba(31, 39, 51, 0.55); }}
    .group-metric-label {{
        font-size: 0.8rem !important; font-weight: 500; color: #b8c3d1 !important;
        flex: 1 1 auto; min-width: 0; line-height: 1.3; letter-spacing: 0.01em;
        overflow-wrap: break-word; word-break: break-word;
    }}
    .group-metric-value {{
        font-family: 'JetBrains Mono', monospace; font-size: 0.9rem !important; font-weight: 700;
        color: {KPO_TEXT} !important; text-align: right; line-height: 1.2;
        flex: 0 0 auto; max-width: 62%; overflow: hidden; text-overflow: ellipsis;
    }}
    .metric-label {{
        font-size: 0.7rem !important; font-weight: 500; text-transform: uppercase;
        letter-spacing: 0.06em; margin-bottom: 0.3rem; color: {KPO_TEXT_MUTED} !important;
        overflow-wrap: break-word;
    }}
    .metric-value {{
        font-family: 'JetBrains Mono', monospace; font-size: 1.35rem !important; font-weight: 700;
        line-height: 1.2; color: {KPO_TEXT} !important; overflow: hidden; text-overflow: ellipsis;
    }}
    .help-icon {{
        display: inline-block; background: rgba(0, 217, 255, 0.15); border-radius: 50%;
        width: 16px; height: 16px; text-align: center; line-height: 16px; font-size: 0.7rem;
        color: {KPO_CYAN} !important; cursor: help; margin-left: 3px; flex-shrink: 0;
    }}
    .stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid {KPO_BORDER}; }}
    .stTabs [data-baseweb="tab"] {{
        background-color: transparent; border-radius: 6px 6px 0 0; color: {KPO_TEXT_MUTED};
        padding: 8px 18px; font-weight: 500;
    }}
    .stTabs [aria-selected="true"] {{
        background-color: {KPO_CARD_BG} !important; color: {KPO_CYAN} !important;
        border-bottom: 2px solid {KPO_CYAN} !important;
    }}
    section[data-testid="stSidebar"] {{ background-color: #0e131d; border-right: 1px solid {KPO_BORDER}; }}
    h1, h2, h3 {{ font-family: 'Inter', sans-serif; letter-spacing: -0.01em; }}
    hr {{ border-color: {KPO_BORDER} !important; }}
</style>
""", unsafe_allow_html=True)

def forecast_cards(title, forecast, help_base=None, help_min=None, help_max=None):
    if forecast is None: return
    c1, c2, c3 = st.columns(3)
    with c1: st.markdown(custom_metric(f"{title} (базовий)", f"{forecast['base']:,.0f}", help_base), unsafe_allow_html=True)
    with c2:
        if forecast.get("min") is not None:
            st.markdown(custom_metric(f"{title} (консервативний)", f"{forecast['min']:,.0f}", help_min), unsafe_allow_html=True)
        else: st.markdown(custom_metric(f"{title} (консервативний)", "—", help_min or "n < 2"), unsafe_allow_html=True)
    with c3:
        if forecast.get("max") is not None:
            st.markdown(custom_metric(f"{title} (оптимістичний)", f"{forecast['max']:,.0f}", help_max), unsafe_allow_html=True)
        else: st.markdown(custom_metric(f"{title} (оптимістичний)", "—", help_max or "n < 2"), unsafe_allow_html=True)


# ============================================================
# 14. Вкладки
# ============================================================
tab_labels = ["📊 Overview", "📈 Динаміка", "🧩 Операції", "📅 Навантаження", "🆚 Порівняння періодів"]
if _year_summary_selected is not None:
    # Ставимо річний звіт першим, щоб після вибору року він одразу відкривався.
    tab6, tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [f"📅 Підсумки {_year_summary_selected}"] + tab_labels
    )
else:
    tab1, tab2, tab3, tab4, tab5 = st.tabs(tab_labels)

# Контекст містить спільні дані, фільтри та допоміжні функції поточного запуску.
page_context = PageContext(locals())

# Порядок виклику збережено відповідно до початкового app.py.
render_overview(page_context)
render_dynamics(page_context)
render_operations(page_context)
render_workload(page_context)
render_comparisons(page_context)
render_year_summary(page_context)

# ============================================================
# Footer
# ============================================================
st.divider()
with st.expander("📝 Історія змін", expanded=False):
    if ALL_CHANGES:
        with st.container(height=420, border=False):
            for version, change_date, is_approximate, details in ALL_CHANGES:
                date_label = (
                    pd.to_datetime(change_date).strftime("%d.%m.%Y") + " · коміт"
                    + (" · орієнтовно" if is_approximate else "")
                    if change_date else "дату не знайдено"
                )
                st.markdown(
                    f'<div style="display:flex;align-items:baseline;gap:10px;margin-bottom:2px;">'
                    f'<strong>v{version}</strong><span style="color:#8b98a9;font-size:0.82rem;">{date_label}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if details:
                    st.markdown(details)
                st.markdown("")
    else:
        st.info("Історія змін недоступна. Перевірте наявність файлу CHANGELOG.md.")

_technical_label = (
    f"⚠️ Технічна інформація · попереджень: {len(load_warnings)}"
    if load_warnings else "🔧 Технічна інформація"
)
with st.expander(_technical_label, expanded=False):
    if critical_warnings:
        st.error(f"Дані завантажено неповністю — {len(critical_warnings)} критичних попереджень.")

    st.markdown("**Діагностика розпізнавання таблиці**")
    if load_debug_info:
        st.dataframe(pd.DataFrame(load_debug_info), use_container_width=True, hide_index=True)
    else:
        st.info("Немає даних діагностики.")

    if load_warnings:
        st.divider()
        st.markdown(f"**Попередження ({len(load_warnings)})**")
        if critical_warnings:
            st.markdown("**🔴 Критичні:**")
            for w in critical_warnings: st.error(w)
        if informational_warnings:
            st.markdown("**ℹ️ Інформаційні:**")
            for w in informational_warnings: st.info(w)
    else:
        st.caption("Попереджень немає.")

_build_parts = [f"**Version {APP_VERSION}**", f"**Build {APP_BUILD_NUMBER}**", f"{APP_BUILD_DATE} {APP_BUILD_TIME}"]
if APP_COMMIT_HASH: _build_parts.append(f"`{APP_COMMIT_HASH}`")
if APP_COMMIT_SUBJECT: _build_parts.append(f"_{APP_COMMIT_SUBJECT}_")
_build_parts.append("Google Таблиця · кеш оновлюється кожні 5 хв · час Києва")
st.caption(" · ".join(_build_parts))
