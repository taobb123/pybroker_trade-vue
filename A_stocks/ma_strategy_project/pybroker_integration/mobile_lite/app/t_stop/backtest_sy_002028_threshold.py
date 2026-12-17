# -*- coding: utf-8 -*-
"""手机垫片。桌面同名模块会拉 DataFetcher / pybroker，这里只留做T需要的两处入口。"""
from __future__ import annotations

import pandas as pd


def fetch_stock_name(symbol: str) -> str:
    return ""


def fetch_ohlc_qfq(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    from phone_bars import fetch_one

    return fetch_one(symbol, start_date, end_date)
