from datetime import date

import pandas as pd

from app.data.providers import akshare_provider


def test_daily_klines_uses_current_em_interface_and_maps_columns(monkeypatch):
    captured = {}

    def fake_hist(**kwargs):
        captured.update(kwargs)
        return pd.DataFrame([{
            "日期": "2024-01-02",
            "开盘": 10.0,
            "收盘": 10.5,
            "最高": 11.0,
            "最低": 9.0,
            "成交量": 1000.0,
            "成交额": 10500.0,
        }])

    monkeypatch.setattr(akshare_provider.ak, "stock_zh_a_hist_em", fake_hist)
    provider = akshare_provider.AkShareProvider()

    frame = provider.daily_klines(
        "600000", date(2024, 1, 1), date(2024, 1, 5), "qfq"
    )

    assert captured == {
        "symbol": "600000",
        "period": "daily",
        "start_date": "20240101",
        "end_date": "20240105",
        "adjust": "qfq",
    }
    assert list(frame.columns) == [
        "trade_date", "open", "close", "high", "low", "volume", "amount"
    ]
    assert frame.iloc[0]["trade_date"] == "2024-01-02"
