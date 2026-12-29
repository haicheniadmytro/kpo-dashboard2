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
