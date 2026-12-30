from __future__ import annotations

import pandas as pd
from utils.dates import now_kyiv

def _period_bounds(period_type, anchor, df_dates):
    if period_type == "day": return anchor, anchor, anchor.strftime("%d.%m.%Y")
    if period_type == "week":
        start = anchor - pd.Timedelta(days=anchor.weekday()); end = start + pd.Timedelta(days=6)
        return start, end, f"Тиждень {anchor.isocalendar().week} · {start.strftime('%d.%m')}–{end.strftime('%d.%m.%Y')}"
    if period_type == "decade":
        m_start = anchor.replace(day=1)
        if anchor.day <= 10: start, end = m_start, m_start.replace(day=10); label = f"01–10.{anchor.month:02d}.{anchor.year}"
        elif anchor.day <= 20: start, end = m_start.replace(day=11), m_start.replace(day=20); label = f"11–20.{anchor.month:02d}.{anchor.year}"
        else:
            start = m_start.replace(day=21); end = (m_start + pd.offsets.MonthEnd(0))
            label = f"21–{end.day:02d}.{anchor.month:02d}.{anchor.year}"
        return start, end, label
    if period_type == "month":
        start = anchor.replace(day=1); end = start + pd.offsets.MonthEnd(0)
        return start, end, start.strftime("%m.%Y")
    if period_type == "quarter":
        q = (anchor.month - 1) // 3 + 1; q_start_month = (q - 1) * 3 + 1
        start = pd.Timestamp(year=anchor.year, month=q_start_month, day=1)
        end = pd.Period(start, freq="Q").end_time.normalize()
        return start, end, f"Q{q} {anchor.year} ({start.strftime('%b')}–{end.strftime('%b')})"
    if period_type == "halfyear":
        h = 1 if anchor.month <= 6 else 2; start_month = 1 if h == 1 else 7
        start = pd.Timestamp(year=anchor.year, month=start_month, day=1)
        end = pd.Timestamp(year=anchor.year, month=start_month + 5, day=1) + pd.offsets.MonthEnd(0)
        return start, end, f"H{h} {anchor.year} ({start.strftime('%b')}–{end.strftime('%b')})"
    if period_type == "year":
        start = pd.Timestamp(year=anchor.year, month=1, day=1); end = pd.Timestamp(year=anchor.year, month=12, day=31)
        return start, end, str(anchor.year)
    return anchor, anchor, anchor.strftime("%d.%m.%Y")

def _anchor_for_shift(period_type, anchor, shift):
    if shift == 0: return anchor
    if period_type == "day": return anchor - pd.Timedelta(days=shift)
    if period_type == "week": return anchor - pd.Timedelta(weeks=shift)
    if period_type == "decade":
        direction = 1 if shift > 0 else -1
        for _ in range(abs(shift)):
            if direction > 0:  # Previous decade
                if anchor.day <= 10:
                    anchor = anchor.replace(day=1) - pd.Timedelta(days=1)
                elif anchor.day <= 20:
                    anchor = anchor.replace(day=1)
                else:
                    anchor = anchor.replace(day=11)
            else:  # Next decade
                if anchor.day <= 10:
                    anchor = anchor.replace(day=11)
                elif anchor.day <= 20:
                    anchor = anchor.replace(day=21)
                else:
                    anchor = anchor.replace(day=1) + pd.offsets.MonthBegin(1)
        return anchor
    if period_type == "month": return (pd.Period(anchor, freq="M") - shift).end_time.normalize()
    if period_type == "quarter": return (pd.Period(anchor, freq="Q") - shift).start_time.normalize()
    if period_type == "halfyear":
        cur_h_start = _period_bounds("halfyear", anchor, None)[0]
        return cur_h_start - pd.DateOffset(months=6 * shift)
    if period_type == "year":
        target_year = anchor.year - shift
        target_month = anchor.month
        last_day = pd.Period(year=target_year, month=target_month, freq="M").days_in_month
        return pd.Timestamp(year=target_year, month=target_month, day=min(anchor.day, last_day))
    return anchor

def _list_available_periods(period_type, df_dates, today=None):
    if today is None:
        today = now_kyiv()
    if not df_dates: return []
    min_d = min(df_dates); max_d = max(df_dates); result = []; seen = set()
    if period_type == "day":
        for d in pd.date_range(min_d, max_d, freq="D"):
            if d <= today:
                lbl = d.strftime("%d.%m.%Y")
                if lbl not in seen: seen.add(lbl); result.append((d, lbl))
    elif period_type == "week":
        cur = min_d - pd.Timedelta(days=min_d.weekday())
        while cur <= max_d:
            s, e, lbl = _period_bounds("week", cur, None)
            if s <= today and lbl not in seen: seen.add(lbl); result.append((s, lbl))
            cur += pd.Timedelta(weeks=1)
    elif period_type == "decade":
        cur = min_d.replace(day=1)
        while cur <= max_d:
            for day_anchor in [cur.replace(day=1), cur.replace(day=11), cur.replace(day=21)]:
                s, e, lbl = _period_bounds("decade", day_anchor, None)
                if s <= today and lbl not in seen: seen.add(lbl); result.append((s, lbl))
            cur = (cur + pd.offsets.MonthEnd(0)) + pd.Timedelta(days=1)
    elif period_type == "month":
        cur = pd.Period(min_d, freq="M"); end_p = pd.Period(max_d, freq="M")
        while cur <= end_p:
            lbl = cur.strftime("%m.%Y")
            if cur.start_time.normalize() <= today and lbl not in seen: seen.add(lbl); result.append((cur.start_time.normalize(), lbl))
            cur += 1
    elif period_type == "quarter":
        cur = pd.Period(min_d, freq="Q"); end_p = pd.Period(max_d, freq="Q")
        while cur <= end_p:
            lbl = f"Q{cur.quarter} {cur.year} ({cur.start_time.strftime('%b')}–{cur.end_time.strftime('%b')})"
            if cur.start_time.normalize() <= today and lbl not in seen: seen.add(lbl); result.append((cur.start_time.normalize(), lbl))
            cur += 1
    elif period_type == "halfyear":
        y = min_d.year
        while y <= max_d.year:
            for h in [1, 2]:
                sm = 1 if h == 1 else 7
                s = pd.Timestamp(year=y, month=sm, day=1)
                e = pd.Timestamp(year=y, month=sm + 5, day=1) + pd.offsets.MonthEnd(0)
                lbl = f"H{h} {y} ({s.strftime('%b')}–{e.strftime('%b')})"
                if s <= today and lbl not in seen: seen.add(lbl); result.append((s, lbl))
            y += 1
    elif period_type == "year":
        for y in range(min_d.year, max_d.year + 1):
            lbl = str(y); s = pd.Timestamp(year=y, month=1, day=1)
            if s <= today and lbl not in seen: seen.add(lbl); result.append((s, lbl))
    result.sort(key=lambda x: x[0], reverse=True)
    return result
