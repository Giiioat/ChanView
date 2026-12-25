import json
from pathlib import Path

from app.chan.models import PenDirection
from app.chan.pipeline import analyze_klines
from app.data.models import Kline


REAL_DATASET = (
    Path(__file__).resolve().parents[1]
    / "results"
    / "chan_600000_2024-01-01_2026-12-25.json"
)


def test_real_market_dataset_produces_a_continuous_pen_chain():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]

    result = analyze_klines(raw_klines)
    metadata = result["metadata"]
    pens = result["pens"]
    fractals = result["fractals"]
    pen_trace = result["pen_trace"]

    # Guard the replay input: this is the exact 600000 qfq dataset previously
    # reviewed, not a newly downloaded or silently changed market-data sample.
    assert metadata["symbol"] == "600000"
    assert metadata["adjust"] == "qfq"
    assert metadata["raw_kline_count"] == 723
    assert metadata["normalized_kline_count"] == 534
    assert metadata["fractal_count"] == 231
    assert len(fractals) == 231
    assert metadata["pen_trace_event_count"] == len(pen_trace)
    assert {event["fractal_index"] for event in pen_trace} == set(range(len(fractals)))
    assert all({"action", "reason", "center_index", "kind", "date", "price"} <= event.keys() for event in pen_trace)

    # Stable snapshot for this fixed raw dataset and PEN-V1 algorithm version.
    assert len(pens) == 51
    assert sum(pen["direction"] == PenDirection.UP.value for pen in pens) == 26
    assert sum(pen["direction"] == PenDirection.DOWN.value for pen in pens) == 25

    for pen in pens:
        start = fractals[pen["start_fractal_index"]]
        end = fractals[pen["end_fractal_index"]]
        assert start["center_index"] == pen["start_center_index"]
        assert end["center_index"] == pen["end_center_index"]
        assert pen["end_center_index"] - pen["start_center_index"] >= 4

    for previous, current in zip(pens, pens[1:]):
        assert previous["end_fractal_index"] == current["start_fractal_index"]
        assert previous["end_center_index"] == current["start_center_index"]
        assert previous["direction"] != current["direction"]

    directions = [pen["direction"] for pen in pens]
    assert all(left != right for left, right in zip(directions, directions[1:]))
    assert set(directions).issubset(
        {PenDirection.UP.value, PenDirection.DOWN.value}
    )
    assert all(pen["status"] == "confirmed" for pen in pens)

    # Keep useful before/after diagnostics in the CI log.
    old_pens = saved.get("pens", [])
    print(
        "REAL_MARKET_PEN_REGRESSION "
        f"raw={metadata['raw_kline_count']} "
        f"normalized={metadata['normalized_kline_count']} "
        f"fractals={metadata['fractal_count']} "
        f"old_pens={len(old_pens)} "
        f"new_pens={len(pens)} "
        f"up={directions.count('up')} "
        f"down={directions.count('down')} "
        f"shared_pairs={max(0, len(pens) - 1)} "
        f"same_direction_pairs=0"
    )
