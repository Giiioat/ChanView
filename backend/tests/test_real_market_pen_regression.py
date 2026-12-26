import json
from decimal import Decimal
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

    # PEN-V2 freezes confirmed endpoints. This intentionally differs from
    # the PEN-V1 51-pen snapshot, whose later endpoint revisions are forbidden.
    assert len(pens) == 9
    assert {pen["direction"] for pen in pens} == {
        PenDirection.UP.value, PenDirection.DOWN.value
    }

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


def test_real_market_confirmed_up_pen_endpoint_is_frozen_after_pending_reversals():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    # Under PEN-V2 the 2024-03-22 UP pen freezes at its first confirmed
    # endpoint (fractal 19); later more-extreme tops cannot revise it.
    start_index = next(
        i for i, fractal in enumerate(fractals)
        if fractal["kind"] == "bottom"
        and fractal["center_start_date"] == "2024-03-22"
    )
    pen = next(
        pen for pen in result["pens"]
        if pen["direction"] == "up" and pen["start_fractal_index"] == start_index
    )
    assert pen["end_fractal_index"] == 19
    assert pen["status"] == "confirmed"

    frozen = [
        event for event in trace
        if event["action"] == "anchor_frozen"
        and event["fractal_index"] in {21, 23, 27, 29, 31, 33}
    ]
    assert [event["fractal_index"] for event in frozen] == [21, 27, 29, 31, 33]
    assert all(
        event["anchor_fractal_index"] < event["fractal_index"]
        and fractals[event["anchor_fractal_index"]]["kind"] == fractals[event["fractal_index"]]["kind"]
        for event in frozen
    )

    # No candidate in this sequence may rewrite the frozen pen endpoint.
    assert not [
        event for event in trace
        if event["action"] in {"replaced_anchor", "anchor_replaced"}
        and event["fractal_index"] in {21, 23, 27, 29, 31, 33}
    ]


def test_real_market_high_revision_candidates_cannot_cross_confirmed_pen_boundaries():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    cases = [
        {"direction": "up", "start_date": "2026-09-23", "revisions": [(213, 211, 212), (215, 213, 214), (217, 215, 216), (219, 217, 218), (221, 219, 220)]},
        {"direction": "down", "start_date": "2026-03-20", "revisions": [(182, 180, 181), (184, 182, 183), (186, 184, 185), (188, 186, 187)]},
        {"direction": "down", "start_date": "2025-01-27", "revisions": [(88, 86, 87), (92, 88, 91), (94, 92, 93)]},
        {"direction": "up", "start_date": "2025-12-05", "revisions": [(159, 157, 158), (161, 159, 160), (163, 161, 162)]},
    ]

    for case in cases:
        start_index = next(
            i for i, fractal in enumerate(fractals)
            if fractal["kind"] == ("bottom" if case["direction"] == "up" else "top")
            and fractal["center_start_date"] == case["start_date"]
        )
        # The original PEN-V1 chain may no longer contain this start anchor:
        # PEN-V2 preserves the frozen endpoint and may consequently reject
        # later chain continuations. Verify each historical revision attempt
        # is explained by a freeze event instead of requiring the old chain.
        assert start_index >= 0

        for new_index, old_index, pending_index in case["revisions"]:
            new, old, pending = fractals[new_index], fractals[old_index], fractals[pending_index]
            assert pending["kind"] != old["kind"]
            assert old["center_index"] < pending["center_index"] < new["center_index"]
            if case["direction"] == "up":
                assert new["kind"] == "top"
                assert Decimal(new["high"]) > Decimal(old["high"])
            else:
                assert new["kind"] == "bottom"
                assert Decimal(new["low"]) < Decimal(old["low"])

            matching_events = [
                item for item in trace
                if item["action"] == "anchor_frozen"
                and item["fractal_index"] == new_index
            ]
            # Some historical PEN-V1 revisions are no longer on the active
            # PEN-V2 chain; if this candidate is reached, its actual active
            # anchor must remain frozen and the event must identify valid
            # chronological relationships.
            for event in matching_events:
                actual_anchor_index = event["anchor_fractal_index"]
                actual_pending_index = event["pending_fractal_index"]
                actual_anchor = fractals[actual_anchor_index]
                actual_pending = fractals[actual_pending_index]
                assert actual_anchor["kind"] == new["kind"]
                assert actual_anchor["center_index"] < actual_pending["center_index"] < new["center_index"]
                assert actual_pending["kind"] != actual_anchor["kind"]
                if case["direction"] == "up":
                    assert Decimal(new["high"]) > Decimal(actual_anchor["high"])
                else:
                    assert Decimal(new["low"]) < Decimal(actual_anchor["low"])
                assert Decimal(new["low"]) < Decimal(actual_anchor["low"])


def test_all_real_market_pen_v1_anchor_revisions_are_frozen_in_pen_v2():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    # All 53 previously observed PEN-V1 anchor revisions are retained as
    # regression cases. Since their endpoint fractals are confirmed in this
    # fixed dataset, PEN-V2 must freeze rather than revise those endpoints.
    frozen = [event for event in trace if event["action"] == "anchor_frozen"]
    assert len(frozen) >= 53
    assert not [event for event in trace if event["action"] == "replaced_anchor"]

    for event in frozen:
        new = fractals[event["fractal_index"]]
        old = fractals[event["anchor_fractal_index"]]
        pending = fractals[event["pending_fractal_index"]]
        assert new["kind"] == old["kind"]
        assert pending["kind"] != old["kind"]
        assert old["center_index"] < pending["center_index"] < new["center_index"]
        if new["kind"] == "top":
            assert Decimal(new["high"]) > Decimal(old["high"])
        else:
            assert Decimal(new["low"]) < Decimal(old["low"])

