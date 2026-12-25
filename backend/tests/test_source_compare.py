from datetime import date
import sys
import types

import pandas as pd
import pytest

from app.data.source_compare import (
    SourceDataError,
    _call_akshare_history,
    compare_normalized_frames,
    normalize_source_frame,
)


START = date(2024, 1, 1)
END = date(2024, 1, 31)


def raw_frame(date_values=None, volume=10):
    return pd.DataFrame({
        "日期": date_values or ["2024-01-02", "2024-01-03"],
        "开盘": [10.0, 10.5],
        "最高": [11.0, 11.5],
        "最低": [9.5, 10.0],
        "收盘": [10.5, 11.0],
        "成交量": [volume, volume * 2],
        "成交额": [10000.0, 20000.0],
    })


@pytest.mark.parametrize("source,scale", [
    ("em", 100), ("tx", 100), ("sina", 100), ("baostock", 1),
])
def test_normalize_source_maps_fields_and_volume_units(source, scale):
    frame = normalize_source_frame(raw_frame(), source, START, END)
    assert list(frame.columns) == [
        "trade_date", "open", "high", "low", "close", "volume", "amount"
    ]
    assert frame["volume"].tolist() == [10 * scale, 20 * scale]
    assert frame["trade_date"].tolist() == ["2024-01-02", "2024-01-03"]


def test_normalize_source_sorts_and_filters_requested_date_range():
    frame = raw_frame(["2024-02-01", "2024-01-02"])
    result = normalize_source_frame(frame, "em", START, END)
    assert result["trade_date"].tolist() == ["2024-01-02"]


def test_normalize_source_rejects_duplicate_dates():
    frame = raw_frame(["2024-01-02", "2024-01-02"])
    with pytest.raises(SourceDataError, match="duplicate"):
        normalize_source_frame(frame, "tx", START, END)


def test_normalize_source_rejects_invalid_ohlc():
    frame = raw_frame()
    frame.loc[0, "最高"] = 8.0
    with pytest.raises(SourceDataError, match="invalid OHLC"):
        normalize_source_frame(frame, "sina", START, END)


def test_compare_reports_date_coverage_and_value_differences():
    left = normalize_source_frame(raw_frame(), "em", START, END)
    right_raw = raw_frame()
    right_raw.loc[0, "收盘"] = 10.8
    right = normalize_source_frame(right_raw, "baostock", START, END)
    report = compare_normalized_frames({"em": left, "baostock": right})
    pair = report["pairwise"][0]
    assert pair["common_dates"] == 2
    assert pair["fields"]["close"]["mismatch_count"] == 1
    assert pair["fields"]["close"]["max_abs_diff"] == pytest.approx(0.3)


def test_akshare_adapter_uses_source_specific_symbol_and_supported_kwargs(monkeypatch):
    captured = {}

    def fake_hist(**kwargs):
        captured.update(kwargs)
        return raw_frame()

    fake_ak = types.SimpleNamespace(stock_zh_a_hist_tx=fake_hist)
    monkeypatch.setitem(sys.modules, "akshare", fake_ak)
    _call_akshare_history("tx", "600000", START, END, "qfq")
    assert captured == {
        "symbol": "sh600000",
        "period": "daily",
        "start_date": "20240101",
        "end_date": "20240131",
        "adjust": "qfq",
    }
