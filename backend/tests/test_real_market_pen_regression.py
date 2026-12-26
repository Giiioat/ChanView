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



def test_002466_real_market_replay_matches_saved_snapshot_and_source_comparison():
    data_dir = Path(__file__).resolve().parents[1] / "results" / "002466_validation"
    input_data = json.loads(
        (data_dir / "chan_002466_2024-01-01_2026-12-25.json").read_text(encoding="utf-8")
    )
    saved_replay = json.loads(
        (data_dir / "chan_002466_replayed.json").read_text(encoding="utf-8")
    )
    source_comparison = json.loads(
        (data_dir / "source_comparison.json").read_text(encoding="utf-8")
    )

    raw = [Kline.model_validate(item) for item in input_data["raw_klines"]]
    result = analyze_klines(raw)
    metadata, pens = result["metadata"], result["pens"]

    assert metadata["symbol"] == "002466"
    assert metadata["adjust"] == "qfq"
    assert metadata["start_date"] == "2024-01-02"
    assert metadata["end_date"] == "2026-12-25"
    assert metadata["raw_kline_count"] == 723
    assert metadata["normalized_kline_count"] == 568
    assert metadata["fractal_count"] == 260
    assert metadata["pen_count"] == 55
    assert sum(p["direction"] == "up" for p in pens) == 28
    assert sum(p["direction"] == "down" for p in pens) == 27
    assert sum(p["status"] == "confirmed" for p in pens) == 54
    assert sum(p["status"] == "provisional" for p in pens) == 1
    assert result["fractals"] == saved_replay["fractals"]
    assert result["pens"] == saved_replay["pens"]

    strict = source_comparison["strict_checks"]
    assert source_comparison["sources"]["baostock"]["rows"] == 723
    assert source_comparison["sources"]["sina"]["rows"] == 723
    assert source_comparison["pairwise"][0]["common_dates"] == 723
    assert strict["same_trade_dates"] is True
    assert strict["ohlc_mismatch_count"] == 0
    assert strict["volume_max_abs_diff"] == 0
    assert strict["amount_max_abs_diff"] == 0.5


def test_002466_prefix_audit_has_no_confirmed_pen_freeze_violations():
    from scripts.analyze_pen_prefix_changes import build_prefix_report

    data_dir = Path(__file__).resolve().parents[1] / "results" / "002466_validation"
    input_data = json.loads(
        (data_dir / "chan_002466_2024-01-01_2026-12-25.json").read_text(encoding="utf-8")
    )
    raw = [Kline.model_validate(item) for item in input_data["raw_klines"]]
    report = build_prefix_report(raw)
    summary = report["summary"]

    assert summary["confirmed_pen_freeze_violation_count"] == 0
    assert summary["endpoint_revision_invariant_violations"] == []
    assert summary["endpoint_revision_count"] == 57
    assert summary["endpoint_revision_pen_count"] == 23
    assert summary["max_endpoint_revisions_for_one_pen"] == 6
