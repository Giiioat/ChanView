from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path

from app.chan.models import FractalKind, FractalStatus, PenStatus
from app.chan.pipeline import analyze_klines
from app.data.models import Kline


def make_kline(index, high, low):
    high = Decimal(str(high))
    low = Decimal(str(low))
    midpoint = (high + low) / 2
    return Kline(
        symbol="TEST", timeframe="daily",
        trade_date=date(2024, 1, 1) + timedelta(days=index),
        open=midpoint, high=high, low=low, close=midpoint,
        volume=Decimal("100"), amount=Decimal("1000"),
        adjust="qfq", source="test",
    )


def synthetic_wave():
    ranges = [
        (10, 5), (12, 7), (15, 10), (13, 8), (11, 6),
        (9, 4), (7, 2), (9, 4), (11, 6),
        (13, 8), (16, 11), (14, 9), (12, 7),
        (10, 5), (8, 3), (6, 1), (8, 3),
        (10, 5), (12, 7), (14, 9), (17, 12),
        (15, 10), (13, 8), (11, 6), (9, 4),
    ]
    return [make_kline(i, high, low) for i, (high, low) in enumerate(ranges)]


def assert_prefix_invariants(result, raw_count):
    metadata = result["metadata"]
    normalized_count = metadata["normalized_kline_count"]
    fractals = result["fractals"]
    pens = result["pens"]
    trace = result["pen_trace"]

    assert metadata["raw_kline_count"] == raw_count
    assert {event["fractal_index"] for event in trace} == set(range(len(fractals)))

    for fractal in fractals:
        right_is_tail = fractal["right_index"] == normalized_count - 1
        if right_is_tail:
            assert fractal["status"] == FractalStatus.PROVISIONAL.value
            assert fractal["confirmation_index"] is None
        else:
            assert fractal["status"] == FractalStatus.CONFIRMED.value
            assert fractal["confirmation_index"] == fractal["right_index"] + 1

    confirmed_events = {
        (event["confirmed_pen_start_fractal_index"], event["confirmed_pen_end_fractal_index"]): event
        for event in trace if event["action"] == "previous_pen_confirmed"
    }
    for pen in pens:
        key = (pen["start_fractal_index"], pen["end_fractal_index"])
        event = confirmed_events.get(key)
        if event is None:
            assert pen["status"] == PenStatus.PROVISIONAL.value
            assert pen["confirmation_index"] is None
        else:
            assert pen["status"] == PenStatus.CONFIRMED.value
            assert pen["confirmation_index"] == event["confirmation_index"]

    for previous, current in zip(pens, pens[1:]):
        assert previous["end_fractal_index"] == current["start_fractal_index"]
        assert previous["end_center_index"] == current["start_center_index"]
        assert previous["direction"] != current["direction"]


def test_closing_endpoint_fractal_alone_does_not_confirm_pen():
    raw = synthetic_wave()
    before = analyze_klines(raw[:8])
    assert [(f["kind"], f["center_index"], f["status"]) for f in before["fractals"]] == [
        (FractalKind.TOP.value, 2, FractalStatus.CONFIRMED.value),
        (FractalKind.BOTTOM.value, 6, FractalStatus.PROVISIONAL.value),
    ]
    assert len(before["pens"]) == 1
    assert before["pens"][0]["status"] == PenStatus.PROVISIONAL.value

    after_close = analyze_klines(raw[:9])
    assert len(after_close["pens"]) == 1
    assert after_close["fractals"][1]["status"] == FractalStatus.CONFIRMED.value
    assert after_close["pens"][0]["status"] == PenStatus.PROVISIONAL.value
    assert after_close["pens"][0]["confirmation_index"] is None


def test_valid_reverse_pen_confirms_previous_pen():
    raw = synthetic_wave()
    result = analyze_klines(raw[:13])
    assert [(f["kind"], f["center_index"], f["status"]) for f in result["fractals"]] == [
        (FractalKind.TOP.value, 2, FractalStatus.CONFIRMED.value),
        (FractalKind.BOTTOM.value, 6, FractalStatus.CONFIRMED.value),
        (FractalKind.TOP.value, 10, FractalStatus.CONFIRMED.value),
    ]
    assert len(result["pens"]) == 2
    assert result["pens"][0]["status"] == PenStatus.CONFIRMED.value
    assert result["pens"][0]["confirmation_index"] == 12
    assert result["pens"][1]["status"] == PenStatus.PROVISIONAL.value


def test_real_market_full_recalculation_is_valid_for_every_appended_prefix():
    dataset = (
        Path(__file__).resolve().parents[1]
        / "results"
        / "chan_600000_2024-01-01_2026-12-25.json"
    )
    saved = json.loads(dataset.read_text(encoding="utf-8"))
    raw = [Kline.model_validate(item) for item in saved["raw_klines"]]

    checkpoints = {20, 50, 100, 200, 400, 600, len(raw)}
    checkpoint_results = {}
    for end in range(1, len(raw) + 1):
        result = analyze_klines(raw[:end])
        assert_prefix_invariants(result, end)
        if end in checkpoints:
            checkpoint_results[end] = result
            assert analyze_klines(raw[:end]) == result

    final = checkpoint_results[len(raw)]
    assert final["metadata"]["raw_kline_count"] == len(raw)
    assert final["metadata"]["pen_count"] == len(final["pens"])
    assert final["metadata"]["fractal_count"] == len(final["fractals"])
