from __future__ import annotations

import pandas as pd
from config import KYIV_TZ

def now_kyiv() -> pd.Timestamp:
    return pd.Timestamp.now(tz=KYIV_TZ).replace(tzinfo=None).normalize()


def now_kyiv_exact() -> pd.Timestamp:
    return pd.Timestamp.now(tz=KYIV_TZ).replace(tzinfo=None)
