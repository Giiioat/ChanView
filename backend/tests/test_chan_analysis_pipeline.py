from datetime import date, timedelta
from decimal import Decimal

from app.chan.pipeline import analyze_klines
from app.data.models import Kline


def make_kline(index, high, low):
    high, low = Decimal(str(high)), Decimal(str(low))
    midpoint = (high + low) / 2
    return Kline(
        symbol="600000",
        timeframe="daily",
        trade_date=date(2024, 1, 1) + timedelta(days=index),
        open=midpoint,
        high=high,
        low=low,
        close=midpoint,
        volume=Decimal("100000"),
        amount=Decimal("1000000"),
        adjust="qfq",
        source="test",
    )


def test_raw_klines_run_through_full_chan_pipeline_and_serialize_to_json():
    raw = [
        make_kline(0, 15, 10), make_kline(1, 14, 9),
        make_kline(2, 12, 7), make_kline(3, 14, 9),
        make_kline(4, 15, 10), make_kline(5, 16, 11),
        make_kline(6, 20, 15), make_kline(7, 16, 11),
        make_kline(8, 15, 10), make_kline(9, 14, 9),
        make_kline(10, 12, 7), make_kline(11, 14, 9),
        make_kline(12, 15, 10),
    ]

    result = analyze_klines(raw)
    metadata = result["metadata"]

    assert result["schema_version"] == "chan-analysis-v1"
    assert result["algorithm_specs"] == {
        "klines": "KLINE-V1",
        "fractals": "FRACTAL-V1",
        "pens": "PEN-V2",
    }
    assert metadata["raw_kline_count"] == 13
    assert metadata["normalized_kline_count"] == 13
    assert metadata["fractal_count"] == 3
    assert metadata["pen_count"] == 2
    assert metadata["sources"] == ["test"]
    assert [item["kind"] for item in result["fractals"]] == ["bottom", "top", "bottom"]
    assert result["pens"][0]["direction"] == "up"
    assert result["pens"][0]["status"] == "confirmed"
    assert result["pens"][0]["start_price"] == "7"
    assert result["pens"][0]["end_price"] == "20"
    assert result["pens"][1]["direction"] == "down"
    assert result["pens"][1]["status"] == "provisional"
    assert result["raw_klines"][0]["trade_date"] == "2024-01-01"
