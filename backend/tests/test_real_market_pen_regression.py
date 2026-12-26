import json
from pathlib import Path

from app.chan.models import PenStatus
from app.chan.pipeline import analyze_klines
from app.data.models import Kline


REAL_DATASET = (
    Path(__file__).resolve().parents[1]
    / "results"
    / "chan_600000_2024-01-01_2026-12-25.json"
)


def test_real_market_dataset_has_valid_extension_confirmation_chain():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw)
    metadata, pens, fractals, trace = (
        result["metadata"], result["pens"], result["fractals"], result["pen_trace"]
    )

    assert metadata["symbol"] == "600000"
    assert metadata["adjust"] == "qfq"
    assert metadata["raw_kline_count"] == 723
    assert metadata["normalized_kline_count"] == 534
    assert metadata["fractal_count"] == 231
    assert len(fractals) == 231
    assert pens
    assert pens[-1]["status"] == PenStatus.PROVISIONAL.value
    assert all(
        p["status"] == PenStatus.CONFIRMED.value
        for p in pens[:-2]
    )
    assert sum(p["status"] == PenStatus.PROVISIONAL.value for p in pens) <= 2
    assert {e["fractal_index"] for e in trace} == set(range(len(fractals)))

    confirmed_events = {
        (e["confirmed_pen_start_fractal_index"], e["confirmed_pen_end_fractal_index"]): e
        for e in trace if e["action"] == "previous_pen_confirmed"
    }
    for pen in pens:
        start = fractals[pen["start_fractal_index"]]
        end = fractals[pen["end_fractal_index"]]
        assert start["center_index"] == pen["start_center_index"]
        assert end["center_index"] == pen["end_center_index"]
        assert pen["end_center_index"] - pen["start_center_index"] >= 4
        if pen["direction"] == "up":
            assert start["kind"] == "bottom" and end["kind"] == "top"
            assert float(pen["end_price"]) > float(pen["start_price"])
        else:
            assert start["kind"] == "top" and end["kind"] == "bottom"
            assert float(pen["end_price"]) < float(pen["start_price"])

        event = confirmed_events.get(
            (pen["start_fractal_index"], pen["end_fractal_index"])
        )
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

    print(
        "PEN_V2_REAL_MARKET "
        f"raw={metadata['raw_kline_count']} normalized={metadata['normalized_kline_count']} "
        f"fractals={metadata['fractal_count']} pens={len(pens)} "
        f"confirmed={sum(p['status']=='confirmed' for p in pens)} "
        f"provisional={sum(p['status']=='provisional' for p in pens)} "
        f"up={sum(p['direction']=='up' for p in pens)} "
        f"down={sum(p['direction']=='down' for p in pens)}"
    )
