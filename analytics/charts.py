from __future__ import annotations

import logging
logger = logging.getLogger(__name__)

def _style_line_traces(fig, font_size=10, font_color=None, show_text=True):
    for trace in fig.data:
        if getattr(trace, "type", None) != "scatter": continue
        try:
            if show_text:
                trace.textposition = "top center"
                trace.textfont = dict(size=font_size, color=font_color) if font_color else dict(size=font_size)
                trace.cliponaxis = False
            else:
                trace.text = None
        except (ValueError, TypeError) as exc:
            logger.warning(f"Не вдалося стилізувати text-мітки: {exc}")
