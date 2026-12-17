# -*- coding: utf-8 -*-
"""东财日线。手机上替代 DataFetcher，给稍后低点和做T补行情。"""
from __future__ import annotations

import json
import shutil
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

KLINE_URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
TENCENT_URL = "http://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
BROWSER_UA = (
    "Mozilla/5.0 (Linux; Android 14; Mobile) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
)


def stock_secid(code: str) -> str:
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    text = digits[-6:].zfill(6) if digits else ""
    if text.startswith("6"):
        return "1." + text
    if text.startswith("9") and not text.startswith("92"):
        return "1." + text
    return "0." + text


def _ymd(value: str) -> str:
    return str(value or "").replace("-", "")[:8]


def _ssl_context() -> ssl.SSLContext:
    """与复盘简报同一套：东财只稳定接受 TLS 1.2。"""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0)
    try:
        ctx.set_alpn_protocols(["http/1.1"])
    except (NotImplementedError, ssl.SSLError):
        pass
    return ctx


def _read_url(url: str, timeout: int = 20) -> str:
    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": "application/json",
        "Referer": "https://quote.eastmoney.com/",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError, ssl.SSLError):
        curl = shutil.which("curl") or shutil.which("curl.exe")
        if not curl:
            raise
        completed = subprocess.run(
            [
                curl,
                "-sS",
                "--http1.1",
                "-4",
                "--max-time",
                str(timeout),
                "-A",
                BROWSER_UA,
                "-H",
                "Accept: application/json",
                "-H",
                "Referer: https://quote.eastmoney.com/",
                url,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 5,
            check=False,
        )
        if completed.returncode != 0 or not (completed.stdout or "").strip():
            detail = (completed.stderr or completed.stdout or "").strip()
            raise OSError(detail or f"curl exit {completed.returncode}")
        return completed.stdout


def _market_prefix(code: str) -> str:
    if code.startswith(("6", "5")):
        return "sh"
    if code.startswith("9") and not code.startswith("92"):
        return "sh"
    if code.startswith(("8", "4", "92")):
        return "bj"
    return "sz"


def _rows_from_pairs(rows: list[list[str]]) -> list[dict]:
    out = []
    for parts in rows:
        if len(parts) < 6:
            continue
        # 腾讯前复权：日期,开,收,高,低,量
        out.append(
            {
                "date": parts[0],
                "open": float(parts[1]),
                "close": float(parts[2]),
                "high": float(parts[3]),
                "low": float(parts[4]),
                "volume": float(parts[5]),
                "amount": float("nan"),
            }
        )
    return out


def _fetch_tencent(code: str, start_date: str, end_date: str) -> list[dict]:
    symbol = _market_prefix(code) + code
    start = str(start_date)[:10]
    end = str(end_date)[:10]
    query = urllib.parse.urlencode({"param": f"{symbol},day,{start},{end},800,qfq"})
    req = urllib.request.Request(
        f"{TENCENT_URL}?{query}",
        headers={"User-Agent": BROWSER_UA, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))
    node = ((payload.get("data") or {}).get(symbol) or {})
    series = node.get("qfqday") or node.get("day") or []
    return _rows_from_pairs(series)


def _fetch_eastmoney(code: str, start_date: str, end_date: str) -> list[dict]:
    query = urllib.parse.urlencode(
        {
            "secid": stock_secid(code),
            "klt": "101",
            "fqt": "1",
            "beg": _ymd(start_date),
            "end": _ymd(end_date),
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57",
        }
    )
    payload = json.loads(_read_url(f"{KLINE_URL}?{query}"))
    rows = []
    for item in ((payload.get("data") or {}).get("klines") or []):
        parts = str(item).split(",")
        if len(parts) < 6:
            continue
        rows.append(
            {
                "date": parts[0],
                "open": float(parts[1]),
                "close": float(parts[2]),
                "high": float(parts[3]),
                "low": float(parts[4]),
                "volume": float(parts[5]),
                "amount": float(parts[6]) if len(parts) > 6 and parts[6] else float("nan"),
            }
        )
    return rows


def fetch_one(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """前复权日线。列与桌面 fetch_ohlc_qfq 对齐：date/open/high/low/close/volume。"""
    code = "".join(ch for ch in str(symbol) if ch.isdigit())[-6:].zfill(6)
    try:
        rows = _fetch_tencent(code, start_date, end_date)
    except Exception:
        rows = []
    if not rows:
        rows = _fetch_eastmoney(code, start_date, end_date)
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    frame = frame[(frame["date"] >= start) & (frame["date"] <= end)]
    return frame.sort_values("date").reset_index(drop=True)


def fetch_bars(symbols: list[str], start: str, end: str) -> pd.DataFrame:
    """稍后低点的 fetcher。失败的代码跳过。"""
    columns = ["date", "symbol", "open", "high", "low", "close", "volume", "amount"]
    frames: list[pd.DataFrame] = []
    for index, symbol in enumerate(symbols):
        try:
            raw = fetch_one(symbol, start, end)
        except Exception:
            raw = None
        if raw is not None and not raw.empty:
            raw = raw.copy()
            raw["symbol"] = "".join(ch for ch in str(symbol) if ch.isdigit())[-6:].zfill(6)
            frames.append(raw)
        if index + 1 < len(symbols):
            time.sleep(0.12)
    if not frames:
        return pd.DataFrame(columns=columns)
    return pd.concat(frames, ignore_index=True).dropna(subset=["date", "close", "high", "low", "volume"])
