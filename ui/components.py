from __future__ import annotations

import html
from config import (APPROVAL_GOOD_THRESHOLD, APPROVAL_WARN_THRESHOLD, COLOR_GOOD, COLOR_WARN, COLOR_BAD)

def custom_metric(label, value, help_text=None, color=None, compact=False):
    safe_label = html.escape(str(label)); safe_value = html.escape(str(value))
    help_icon = ""
    if help_text: help_icon = f'<span class="help-icon" title="{html.escape(str(help_text))}">?</span>'
    words = safe_label.rsplit(' ', 1)
    if len(words) > 1: label_html = f'{words[0]} <span style="white-space: nowrap;">{words[1]}{help_icon}</span>'
    else: label_html = f'<span style="white-space: nowrap;">{words[0]}{help_icon}</span>'
    value_style = f' style="color:{html.escape(color)};"' if color else ""
    extra = " metric-compact" if compact else ""
    return f'<div class="metric-container{extra}"><div class="metric-label">{label_html}</div><div class="metric-value"{value_style}>{safe_value}</div></div>'

def metric_group(title, items):
    rows = ""
    for item in items:
        safe_label = html.escape(str(item["label"]))
        safe_value = str(item["value"]) if item.get("allow_html") else html.escape(str(item["value"]))
        help_icon = ""
        if item.get("help"): help_icon = f'<span class="help-icon" title="{html.escape(str(item["help"]))}">?</span>'
        words = safe_label.rsplit(' ', 1)
        if len(words) > 1: label_html = f'{words[0]} <span style="white-space: nowrap;">{words[1]}{help_icon}</span>'
        else: label_html = f'<span style="white-space: nowrap;">{words[0]}{help_icon}</span>'
        value_style = f' style="color:{html.escape(item["color"])};"' if item.get("color") else ""
        rows += (f'<div class="group-metric-row"><div class="group-metric-label">{label_html}</div>'
                 f'<div class="group-metric-value" title="{safe_value.replace("<br>", " ")}"{value_style}>{safe_value}</div></div>')
    return f'<div class="metric-group"><div class="metric-group-title">{html.escape(str(title))}</div>{rows}</div>'

def approval_rate_color(value):
    if value is None: return None
    if value >= APPROVAL_GOOD_THRESHOLD: return COLOR_GOOD
    if value >= APPROVAL_WARN_THRESHOLD: return COLOR_WARN
    return COLOR_BAD

def approval_rate_tier(value):
    if value >= APPROVAL_GOOD_THRESHOLD: return f"🟢 Високий (≥{APPROVAL_GOOD_THRESHOLD}%)"
    if value >= APPROVAL_WARN_THRESHOLD: return f"🟡 Середній ({APPROVAL_WARN_THRESHOLD}-{APPROVAL_GOOD_THRESHOLD}%)"
    return f"🔴 Низький (<{APPROVAL_WARN_THRESHOLD}%)"


APPROVAL_TIER_COLOR_MAP = {
    approval_rate_tier(100): COLOR_GOOD,
    approval_rate_tier(APPROVAL_WARN_THRESHOLD): COLOR_WARN,
    approval_rate_tier(0): COLOR_BAD,
}

def cv_color(value):
    if value is None or value <= 0: return None
    if value < 15: return COLOR_GOOD
    if value < 30: return COLOR_WARN
    return COLOR_BAD
