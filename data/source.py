from __future__ import annotations

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

from config import SPREADSHEET_ID, OPERATIONS, ALIASES
from utils.dates import now_kyiv, now_kyiv_exact
from data.parser import (
    as_number, is_empty_cell, normalize_operation, parse_month_header,
    _find_month_blocks, _find_total_row, _detect_day_columns,
    _looks_like_operation_label, _build_day_spans, _discover_year_sheets,
)

@st.cache_resource(show_spinner=False)
def get_client():
    scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    credentials = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=scopes)
    return gspread.authorize(credentials)


@st.cache_data(ttl=300, show_spinner="Завантаження даних з Google Таблиці…")
def load_data():
    client = get_client()
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    records = []; warnings = []; unknown_ops = {}; sheet_month_totals = {}; debug_info = []
    _today_for_load = now_kyiv(); _current_ym = (_today_for_load.year, _today_for_load.month)
    sheet_names, worksheets, all_titles = _discover_year_sheets(spreadsheet)
    if not sheet_names:
        raise ValueError(f"Не знайдено жодного аркуша з назвою-роком. Наявні: {', '.join(all_titles)}.")
    other_titles = [t for t in all_titles if t.strip() not in sheet_names]
    if other_titles:
        warnings.append(f"ℹ️ Аркуші без формату «рік» (пропущено): {', '.join(other_titles)}.")

    for sheet_name, worksheet in zip(sheet_names, worksheets):
        try:
            values = worksheet.get_all_values()
        except Exception as exc:
            warnings.append(f"⚠️ Не вдалося прочитати аркуш «{sheet_name}»: {exc}")
            continue
        if not values: continue
        sheet_year = 2000 + int(sheet_name)
        candidates_by_month = {}; month_warnings = {}

        for header_row, month, year, block_end in _find_month_blocks(values, sheet_year):
            month_key = f"{year}-{month:02d}"
            where_block = f"аркуш «{sheet_name}», {month:02d}.{year}"
            month_warnings.setdefault(month_key, [])
            total_row_idx, label_col = _find_total_row(values, header_row, block_end)
            if total_row_idx is None:
                month_warnings[month_key].append(f"{where_block}: не знайдено рядок «Тотал».")
                continue
            _, day_cols = _detect_day_columns(values, header_row, block_end, month)
            if not day_cols:
                month_warnings[month_key].append(f"{where_block}: не знайдено заголовків днів.")
                continue
            valid_rows = 0; matched_known = 0
            for r in range(total_row_idx + 1, block_end):
                row = values[r]
                label = normalize_operation(row[label_col] if label_col < len(row) else "")
                if not label: break
                if label.lower() == "тотал": continue
                if parse_month_header(label, sheet_year): break
                if not _looks_like_operation_label(label): break
                valid_rows += 1
                if ALIASES.get(label, label) in OPERATIONS: matched_known += 1
            score = (matched_known, len(day_cols), valid_rows)
            candidates_by_month.setdefault(month_key, []).append(
                (score, header_row, month, year, block_end, total_row_idx, label_col, day_cols)
            )

        successfully_loaded_months = set(); chosen_blocks = []
        for month_key, candidates in candidates_by_month.items():
            candidates.sort(key=lambda c: c[0], reverse=True)
            best = candidates[0]
            if best[0][2] == 0:
                ml = f"{best[2]:02d}.{best[3]}"
                month_warnings.setdefault(month_key, []).append(
                    f"аркуш «{sheet_name}», {ml}: під рядком «Тотал» не знайдено жодної операції.")
                continue
            successfully_loaded_months.add(month_key)
            if len(candidates) > 1:
                ml = f"{best[2]:02d}.{best[3]}"
                month_warnings.setdefault(month_key, []).append(
                    f"аркуш «{sheet_name}», {ml}: на аркуші {len(candidates)} блоків з цим місяцем — використано найповніший.")
            chosen_blocks.append(best[1:])

        for month_key, msgs in month_warnings.items():
            if not msgs: continue
            if month_key in successfully_loaded_months:
                for msg in msgs: warnings.append(f"ℹ️ {msg}")
            else:
                for msg in msgs: warnings.append(f"⚠️ {msg}")
                warnings.append(f"⚠️ Місяць {month_key}: жоден блок не завантажено.")

        for header_row, month, year, block_end, total_row_idx, label_col, day_cols in chosen_blocks:
            month_key = f"{year}-{month:02d}"
            month_label = f"{month:02d}.{year}"
            where = f"аркуш «{sheet_name}», {month_label}"
            block_ym = (year, month)
            day_spans = _build_day_spans(day_cols)
            first_day_col = day_spans[0][1]
            sum_cols = [c for c in range(label_col + 1, first_day_col)][:2]
            expected_days = pd.Period(month_key).days_in_month
            if len(day_spans) < expected_days:
                prefix = "ℹ️" if block_ym >= _current_ym else "⚠️"
                warnings.append(f"{prefix} {where}: знайдено {len(day_spans)} колонок днів із {expected_days}.")
            elif len(day_spans) > expected_days:
                warnings.append(f"ℹ️ {where}: знайдено {len(day_spans)} колонок днів, хоча в місяці {expected_days}.")
            total_row = values[total_row_idx]
            if len(sum_cols) == 2:
                t_true, _ = as_number(total_row[sum_cols[0]] if sum_cols[0] < len(total_row) else "")
                t_false, _ = as_number(total_row[sum_cols[1]] if sum_cols[1] < len(total_row) else "")
                sheet_month_totals[month_key] = (t_true, t_false)
            debug_info.append({
                "аркуш": sheet_name, "місяць": month_label,
                "рядок «Тотал» (Excel)": total_row_idx + 1, "колонка назви": label_col,
                "вміст рядка (перші 6)": " | ".join(str(x) for x in total_row[:6]),
            })
            invalid_days_warned = set(); rows_read = 0
            for r in range(total_row_idx + 1, block_end):
                row = values[r]
                label = normalize_operation(row[label_col] if label_col < len(row) else "")
                if not label: break
                if label.lower() == "тотал": continue
                if parse_month_header(label, sheet_year): break
                if not _looks_like_operation_label(label):
                    warnings.append(f"⚠️ {where}: рядок «{label}» не схожий на операцію — читання зупинено.")
                    break
                operation = ALIASES.get(label, label)
                if operation not in OPERATIONS:
                    unknown_ops.setdefault(operation, []).append(month_label)
                rows_read += 1
                for day, col, span in day_spans:
                    try:
                        date = pd.Timestamp(year=year, month=month, day=day)
                    except (ValueError, OverflowError):
                        if day not in invalid_days_warned:
                            invalid_days_warned.add(day)
                            warnings.append(f"ℹ️ {where}: невалідний день {day:02d}.{month:02d} — пропущено.")
                        continue
                    raw_true = row[col] if col < len(row) else ""
                    raw_false = row[col + 1] if (span >= 2 and col + 1 < len(row)) else ""
                    val_true, ok_true = as_number(raw_true)
                    val_false, ok_false = as_number(raw_false)
                    if not ok_true or not ok_false:
                        bad = raw_true if not ok_true else raw_false
                        warnings.append(f"⚠️ {where}, {operation}, {day:02d}.{month:02d}: «{bad}» → 0.")
                    records.append({
                        "date": date, "operation": operation,
                        "value": val_true + val_false, "sum_true": val_true, "sum_false": val_false,
                        "has_data": not (is_empty_cell(raw_true) and is_empty_cell(raw_false)),
                    })
            if rows_read == 0:
                warnings.append(f"⚠️ {where}: під «Тотал» не знайдено жодної операції.")

    if not records:
        raise ValueError("Не знайдено деталізованих даних у Google Таблиці.")

    df_raw = pd.DataFrame(records)
    df_raw["date"] = pd.to_datetime(df_raw["date"])
    df = df_raw.groupby(["date", "operation"], as_index=False).agg(
        value=("value", "sum"), sum_true=("sum_true", "sum"),
        sum_false=("sum_false", "sum"), has_data=("has_data", "any"))
    total = df.groupby("date", as_index=False).agg(
        value=("value", "sum"), sum_true=("sum_true", "sum"),
        sum_false=("sum_false", "sum"), has_data=("has_data", "any")).assign(operation="Тотал")
    df = pd.concat([df, total], ignore_index=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.strftime("%Y-%m")
    df["month_name"] = df["date"].dt.strftime("%b %Y")
    df["weekday"] = df["date"].dt.day_name()
    df["is_weekend"] = df["date"].dt.weekday >= 5
    df = df.sort_values(["date", "operation"]).reset_index(drop=True)

    for op, months in unknown_ops.items():
        warnings.append(f"🆕 Операція «{op}» відсутня в OPERATIONS ({', '.join(sorted(set(months)))}).")

    computed = df[df["operation"] == "Тотал"].groupby("month")["value"].sum()
    for month_key, (t_true, t_false) in sheet_month_totals.items():
        sheet_sum = t_true + t_false
        calc_sum = float(computed.get(month_key, 0))
        if sheet_sum > 0 and abs(calc_sum - sheet_sum) > 0.5:
            warnings.append(f"❗ {month_key}: сума по днях = {calc_sum:,.0f}, «Тотал» = {sheet_sum:,.0f}.")
    source_loaded_at = now_kyiv_exact()
    return df, warnings, debug_info, source_loaded_at
