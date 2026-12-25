"""Cross-source historical K-line comparison helpers.

All provider outputs are normalized to a common schema before comparison.
Volume is expressed in shares (not lots); amount is expressed in CNY.
This module is a diagnostic tool and is deliberately not wired into the
production MarketDataService fallback path yet.
"""
from __future__ import annotations

import inspect
from datetime import date
from typing import Callable

import pandas as pd

COLUMNS = ["trade_date", "open", "high", "low", "close", "volume", "amount"]
PRICE_FIELDS = ["open", "high", "low", "close"]
SOURCE_NAMES = ("em", "tx", "sina", "baostock")
# Canonical comparison unit is shares (股).
# Eastmoney's daily history volume is in lots (手); Sina and BaoStock
# history volumes are already in shares. Tencent is kept provisional until
# its live adapter can be reached and its unit independently verified.
VOLUME_SCALE = {"em": 100.0, "tx": 100.0, "sina": 1.0, "baostock": 1.0}
ALIASES = {
    "trade_date": ("trade_date", "date", "日期", "交易日期"),
    "open": ("open", "开盘"),
    "high": ("high", "最高"),
    "low": ("low", "最低"),
    "close": ("close", "收盘"),
    "volume": ("volume", "成交量"),
    "amount": ("amount", "成交额"),
}


class SourceDataError(RuntimeError):
    """A provider returned data that cannot safely be compared."""


def _symbol_for_akshare(symbol: str, source: str) -> str:
    code = _validate_symbol(symbol)
    if source == "em":
        return code
    if code.startswith(("6", "9")):
        market = "sh"
    elif code.startswith(("4", "8")):
        market = "bj"
    else:
        market = "sz"
    return f"{market}{code}"


def _validate_symbol(symbol: str) -> str:
    code = str(symbol).strip()
    if len(code) != 6 or not code.isdigit():
        raise ValueError("symbol must be a 6-digit A-share code")
    return code


def _call_akshare_history(source: str, symbol: str, start: date, end: date, adjust: str):
    if source not in ("em", "tx", "sina"):
        raise ValueError(f"unsupported AKShare source: {source}")
    import akshare as ak

    function = getattr(ak, f"stock_zh_a_hist_{source}")
    kwargs = {
        "symbol": _symbol_for_akshare(symbol, source),
        "period": "daily",
        "start_date": start.strftime("%Y%m%d"),
        "end_date": end.strftime("%Y%m%d"),
        "adjust": adjust,
    }
    # Keep compatibility with AKShare releases whose sibling interfaces may
    # expose slightly different signatures.
    signature = inspect.signature(function)
    if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in signature.parameters.values()):
        kwargs = {key: value for key, value in kwargs.items() if key in signature.parameters}
    return function(**kwargs)


def _fetch_baostock(symbol: str, start: date, end: date, adjust: str) -> pd.DataFrame:
    if str(symbol).startswith(("4", "8")):
        raise SourceDataError("BaoStock A-share history does not cover Beijing Stock Exchange symbols")
    import baostock as bs

    adjustflag = {"hfq": "1", "qfq": "2", "": "3"}[adjust]
    code = _validate_symbol(symbol)
    market = "sh" if code.startswith(("6", "9")) else "sz"
    login = bs.login()
    if getattr(login, "error_code", None) != "0":
        raise SourceDataError(
            f"BaoStock login failed: {getattr(login, 'error_code', '?')} "
            f"{getattr(login, 'error_msg', '')}"
        )
    try:
        result = bs.query_history_k_data_plus(
            f"{market}.{code}",
            "date,open,high,low,close,volume,amount",
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="d",
            adjustflag=adjustflag,
        )
        if getattr(result, "error_code", None) != "0":
            raise SourceDataError(
                f"BaoStock query failed: {getattr(result, 'error_code', '?')} "
                f"{getattr(result, 'error_msg', '')}"
            )
        rows = []
        fields = list(result.fields)
        while result.next():
            rows.append(result.get_row_data())
        return pd.DataFrame(rows, columns=fields)
    finally:
        bs.logout()


def fetch_source_frame(source: str, symbol: str, start: date, end: date, adjust: str) -> pd.DataFrame:
    if start > end:
        raise ValueError("start must be <= end")
    if adjust not in ("qfq", "hfq", ""):
        raise ValueError("adjust must be qfq, hfq, or empty")
    if source == "baostock":
        return _fetch_baostock(symbol, start, end, adjust)
    if source in ("em", "tx", "sina"):
        return _call_akshare_history(source, symbol, start, end, adjust)
    raise ValueError(f"unknown source: {source}")


def normalize_source_frame(
    frame: pd.DataFrame, source: str, start: date, end: date
) -> pd.DataFrame:
    """Map provider-specific columns and units into validated canonical rows."""
    if source not in SOURCE_NAMES:
        raise ValueError(f"unknown source: {source}")
    if frame is None or frame.empty:
        return pd.DataFrame(columns=COLUMNS)

    rename = {}
    for canonical, aliases in ALIASES.items():
        match = next((name for name in aliases if name in frame.columns), None)
        if match is None:
            raise SourceDataError(f"{source} response missing {canonical}; columns={list(frame.columns)}")
        rename[match] = canonical
    result = frame.rename(columns=rename)[COLUMNS].copy()

    parsed_dates = pd.to_datetime(result["trade_date"], errors="coerce")
    if parsed_dates.isna().any():
        raise SourceDataError(f"{source} returned invalid trade dates")
    result["trade_date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    for field in PRICE_FIELDS + ["volume", "amount"]:
        result[field] = pd.to_numeric(result[field], errors="coerce")
        if result[field].isna().any():
            raise SourceDataError(f"{source} returned non-numeric {field}")
    result["volume"] = result["volume"] * VOLUME_SCALE[source]

    if (result["volume"] < 0).any() or (result["amount"] < 0).any():
        raise SourceDataError(f"{source} returned negative volume or amount")
    if (result["high"] < result[["open", "close", "low"]].max(axis=1)).any():
        raise SourceDataError(f"{source} returned invalid OHLC: high below another price")
    if (result["low"] > result[["open", "close", "high"]].min(axis=1)).any():
        raise SourceDataError(f"{source} returned invalid OHLC: low above another price")
    if result["trade_date"].duplicated().any():
        raise SourceDataError(f"{source} returned duplicate trade dates")

    result = result.sort_values("trade_date").reset_index(drop=True)
    start_text, end_text = start.isoformat(), end.isoformat()
    result = result[
        (result["trade_date"] >= start_text) & (result["trade_date"] <= end_text)
    ].reset_index(drop=True)
    return result


def compare_normalized_frames(
    frames: dict[str, pd.DataFrame], price_tolerance: float = 0.011
) -> dict:
    """Compare successful normalized frames by common trading dates."""
    available = {name: frame for name, frame in frames.items() if frame is not None and not frame.empty}
    report = {
        "sources": {
            name: {
                "rows": int(len(frame)),
                "first_date": str(frame["trade_date"].iloc[0]),
                "last_date": str(frame["trade_date"].iloc[-1]),
            }
            for name, frame in available.items()
        },
        "pairwise": [],
    }
    names = list(available)
    for i, left_name in enumerate(names):
        for right_name in names[i + 1:]:
            left = available[left_name].set_index("trade_date")
            right = available[right_name].set_index("trade_date")
            common = left.index.intersection(right.index)
            item = {
                "left": left_name,
                "right": right_name,
                "left_only_dates": int(len(left.index.difference(right.index))),
                "right_only_dates": int(len(right.index.difference(left.index))),
                "common_dates": int(len(common)),
                "fields": {},
            }
            for field in PRICE_FIELDS + ["volume", "amount"]:
                if len(common) == 0:
                    item["fields"][field] = {"mismatch_count": None, "max_abs_diff": None}
                    continue
                a = left.loc[common, field].astype(float)
                b = right.loc[common, field].astype(float)
                diff = (a - b).abs()
                tolerance = price_tolerance if field in PRICE_FIELDS else max(1.0, float(a.abs().max()) * 1e-6)
                item["fields"][field] = {
                    "mismatch_count": int((diff > tolerance).sum()),
                    "max_abs_diff": float(diff.max()),
                    "tolerance": tolerance,
                }
            report["pairwise"].append(item)
    return report


def run_comparison(
    symbols: list[str],
    start: date,
    end: date,
    adjust: str = "qfq",
    sources: tuple[str, ...] = ("tx", "baostock", "sina", "em"),
    pause_seconds: float = 1.5,
    fetcher: Callable = fetch_source_frame,
) -> dict:
    """Fetch each selected source once per symbol; no automatic retries."""
    import time

    report = {
        "request": {
            "symbols": symbols,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "adjust": adjust or "none",
            "volume_unit": "shares",
            "volume_scales_to_shares": VOLUME_SCALE,
            "amount_unit": "CNY",
            "sources_order": list(sources),
        },
        "results": {},
    }
    for symbol in symbols:
        symbol_result = {"sources": {}, "comparison": {}}
        normalized = {}
        for source_index, source in enumerate(sources):
            if source_index and pause_seconds > 0:
                time.sleep(pause_seconds)
            try:
                raw = fetcher(source, symbol, start, end, adjust)
                frame = normalize_source_frame(raw, source, start, end)
                normalized[source] = frame
                symbol_result["sources"][source] = {
                    "status": "ok",
                    "rows": int(len(frame)),
                    "first_date": None if frame.empty else str(frame["trade_date"].iloc[0]),
                    "last_date": None if frame.empty else str(frame["trade_date"].iloc[-1]),
                }
            except Exception as exc:  # report provider failures and continue
                symbol_result["sources"][source] = {
                    "status": "error",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
        symbol_result["comparison"] = compare_normalized_frames(normalized)
        report["results"][symbol] = symbol_result
    return report
