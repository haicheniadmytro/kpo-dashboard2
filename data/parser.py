from __future__ import annotations

import re
import numpy as np
from config import MONTHS, OPERATIONS, ALIASES, logger

DAY_HEADER_RE = re.compile(r"^\s*(\d{1,2})\s*[./\-]\s*(\d{1,2})\s*(?:[./\-]\s*\d{2,4})?\s*$")

_CHAR_FIXES = {
    "\xa0": " ", "\u202f": " ", "\u2007": " ",
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2019": "'", "\u02bc": "'", "`": "'",
}


def is_empty_cell(value: object) -> bool:
    if value is None: return True
    if isinstance(value, bool): return False
    return str(value).strip() == ""


def normalize_operation(value: object) -> str:
    if not isinstance(value, str): return ""
    for bad, good in _CHAR_FIXES.items():
        value = value.replace(bad, good)
    return " ".join(value.strip().split())


def as_number(value: object) -> tuple[float, bool]:
    if is_empty_cell(value): return 0.0, True
    val_str = str(value)
    for bad, good in _CHAR_FIXES.items():
        val_str = val_str.replace(bad, good)
    val_str = val_str.replace(" ", "").replace("'", "")
    # Normalize common locale formats, e.g. 1 234,5 / 1,234.5 / 1.234,5.
    if "." in val_str and "," in val_str:
        if val_str.rfind(",") > val_str.rfind("."):
            val_str = val_str.replace(".", "").replace(",", ".")
        else:
            val_str = val_str.replace(",", "")
    elif "," in val_str:
        if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", val_str):
            val_str = val_str.replace(",", "")
        else:
            val_str = val_str.replace(",", ".")
    elif val_str.count(".") > 1 and re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", val_str):
        val_str = val_str.replace(".", "")

    # Parse the whole cell. Searching for a numeric fragment could turn
    # text such as "Помилка 12" into a seemingly valid value of 12.
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", val_str):
        logger.warning(f"Не вдалося розпізнати число в '{val_str}'")
        return 0.0, False
    try:
        number = float(val_str)
        if not np.isfinite(number):
            logger.warning(f"Некоректне числове значення '{val_str}'")
            return 0.0, False
        return number, True
    except ValueError:
        logger.warning(f"Не вдалося перетворити '{val_str}' на число")
        return 0.0, False


def parse_month_header(value, sheet_year):
    if not isinstance(value, str): return None
    value = normalize_operation(value)
    match = re.match(
        r"^(Січень|Лютий|Березень|Квітень|Травень|Червень|"
        r"Липень|Серпень|Вересень|Жовтень|Листопад|Грудень)\s+(\d{2,4})$",
        value, flags=re.IGNORECASE,
    )
    if not match: return None
    year_part = match.group(2)
    year = int(year_part) if len(year_part) == 4 else 2000 + int(year_part)
    return MONTHS[match.group(1).capitalize()], year


def _find_month_blocks(values, sheet_year):
    blocks = []
    for idx, row in enumerate(values):
        parsed = parse_month_header(row[0] if row else "", sheet_year)
        if parsed: blocks.append([idx, parsed[0], parsed[1], None])
    for i, block in enumerate(blocks):
        block[3] = blocks[i + 1][0] if i + 1 < len(blocks) else len(values)
    return [tuple(b) for b in blocks]


def _find_total_row(values, start, end):
    for r in range(start, end):
        row = values[r]
        if row and normalize_operation(row[0]).lower() == "тотал": return r, 0
    for r in range(start, end):
        row = values[r]
        for c in range(1, len(row)):
            if normalize_operation(row[c]).lower() == "тотал": return r, c
    return None, None


def _detect_day_columns(values, start, end, month):
    best = None
    for r in range(start, min(start + 8, end)):
        found = []
        for c, cell in enumerate(values[r]):
            match = DAY_HEADER_RE.match(str(cell))
            if not match: continue
            day, mon = int(match.group(1)), int(match.group(2))
            if mon == month and 1 <= day <= 31: found.append((c, day))
        if found and (best is None or len(found) > len(best[1])): best = (r, sorted(found))
    return best if best else (None, [])


def _looks_like_operation_label(label):
    return bool(re.search(r"[A-Za-zА-Яа-яІіЇїЄєҐґ]", label))


def _build_day_spans(day_cols):
    if not day_cols: return []
    gaps = [day_cols[i + 1][0] - day_cols[i][0] for i in range(len(day_cols) - 1)]
    default_span = int(np.median(gaps)) if gaps else 1
    default_span = max(1, min(default_span, 2))
    spans = []
    for i, (col, day) in enumerate(day_cols):
        span = day_cols[i + 1][0] - col if i + 1 < len(day_cols) else default_span
        spans.append((day, col, max(1, min(span, 2))))
    return spans


def _discover_year_sheets(spreadsheet):
    all_worksheets = spreadsheet.worksheets()
    year_ws = {}
    for ws in all_worksheets:
        title = ws.title.strip()
        if re.fullmatch(r"\d{2}", title): year_ws[title] = ws
    ordered_titles = sorted(year_ws.keys(), key=int)
    ordered_worksheets = [year_ws[t] for t in ordered_titles]
    all_titles = [ws.title for ws in all_worksheets]
    return ordered_titles, ordered_worksheets, all_titles


# ============================================================
