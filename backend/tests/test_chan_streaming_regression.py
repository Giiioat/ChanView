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
        symbol="TEST",
        timeframe="daily",
        trade_date=date(2024, 1, 1) + timedelta(days=index),
        open=midpoint,
        high=high,
        low=low,
        close=midpoint,
        volume=Decimal("100"),
        amount=Decimal("1000"),
        adjust="qfq",
        source="test",
    )


def synthetic_wave():
    # Every adjacent interval moves in the same direction in both high and
    # low, so KLINE-V1 keeps one normalized bar per raw bar. This creates
    # confirmed top/bottom endpoints at centers 2 and 6.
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

    for pen in pens:
        start = fractals[pen["start_fractal_index"]]
        end = fractals[pen["end_fractal_index"]]
        assert start["center_index"] == pen["start_center_index"]
        assert end["center_index"] == pen["end_center_index"]
        assert pen["end_center_index"] - pen["start_center_index"] >= 4
        expected_status = (
            PenStatus.CONFIRMED.value
            if start["status"] == end["status"] == FractalStatus.CONFIRMED.value
            else PenStatus.PROVISIONAL.value
        )
        assert pen["status"] == expected_status

    for previous, current in zip(pens, pens[1:]):
        assert previous["end_fractal_index"] == current["start_fractal_index"]
        assert previous["end_center_index"] == current["start_center_index"]
        assert previous["direction"] != current["direction"]


def test_provisional_pen_upgrades_after_the_tail_bar_closes():
    raw = synthetic_wave()

    # At eight raw bars, center 6 has a right-hand bar at the tail. The
    # top-to-bottom pen exists, but its bottom endpoint is provisional.
    before = analyze_klines(raw[:8])
    assert [(item["kind"], item["center_index"], item["status"])
            for item in before["fractals"]] == [
        (FractalKind.TOP.value, 2, FractalStatus.CONFIRMED.value),
        (FractalKind.BOTTOM.value, 6, FractalStatus.PROVISIONAL.value),
    ]
    assert len(before["pens"]) == 1
    provisional_pen = before["pens"][0]
    assert provisional_pen["status"] == PenStatus.PROVISIONAL.value
    assert provisional_pen["confirmation_index"] is None

    # Appending the next raw bar closes the previous right-hand bar. Full
    # recalculation upgrades the same endpoint and pen to confirmed.
    after = analyze_klines(raw[:9])
    assert len(after["pens"]) == 1
    confirmed_pen = after["pens"][0]
    assert confirmed_pen["start_fractal_index"] == provisional_pen["start_fractal_index"]
    assert confirmed_pen["end_fractal_index"] == provisional_pen["end_fractal_index"]
    assert confirmed_pen["status"] == PenStatus.CONFIRMED.value
    assert confirmed_pen["confirmation_index"] == 8
    assert after["fractals"][1]["status"] == FractalStatus.CONFIRMED.value
    assert_prefix_invariants(before, 8)
    assert_prefix_invariants(after, 9)


def test_real_market_full_recalculation_is_valid_for_every_appended_prefix():
    dataset = (
        Path(__file__).resolve().parents[1]
        / "results"
        / "chan_600000_2024-01-01_2026-12-25.json"
    )
    saved = json.loads(dataset.read_text(encoding="utf-8"))
    raw = [Kline.model_validate(item) for item in saved["raw_klines"]]

    # Simulate streaming arrival without implementing an incremental state
    # cache: every prefix is deliberately recalculated from scratch, matching
    # the PEN-V1 contract. Tail status may change; structural invariants may not.
    checkpoints = {20, 50, 100, 200, 400, 600, len(raw)}
    checkpoint_results = {}
    for end in range(1, len(raw) + 1):
        result = analyze_klines(raw[:end])
        assert_prefix_invariants(result, end)
        if end in checkpoints:
            checkpoint_results[end] = result
            repeated = analyze_klines(raw[:end])
            assert repeated == result

    final = checkpoint_results[len(raw)]
    assert final["metadata"]["raw_kline_count"] == len(raw)
    assert final["metadata"]["pen_count"] == len(final["pens"])
    assert final["metadata"]["fractal_count"] == len(final["fractals"])
