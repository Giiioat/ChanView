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


def test_real_market_up_pen_endpoint_revisions_follow_pending_resolution():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    # This is the most-revised UP pen in the reviewed 600000 sample:
    # bottom 2024-03-22 -> final top 2024-05-28.
    start_index = next(
        i for i, fractal in enumerate(fractals)
        if fractal["kind"] == "bottom"
        and fractal["center_start_date"] == "2024-03-22"
    )
    final_pen = next(
        pen for pen in result["pens"]
        if pen["direction"] == "up"
        and pen["start_fractal_index"] == start_index
    )
    assert final_pen["end_date"] == "2024-05-28"
    assert final_pen["end_fractal_index"] == 33

    revisions = [
        event for event in trace
        if event["action"] == "replaced_anchor"
        and event["fractal_index"] in {21, 23, 27, 29, 31, 33}
    ]
    assert [
        (
            event["fractal_index"],
            event["replaced_fractal_index"],
            event["pending_fractal_index"],
            event["date"],
            event["price"],
        )
        for event in revisions
    ] == [
        (21, 19, 20, "2024-04-09", "6.5528440800"),
        (23, 21, 22, "2024-04-18", "6.6690609600"),
        (27, 23, 26, "2024-05-06", "7.0534706400"),
        (29, 27, 28, "2024-05-13", "7.1339284800"),
        (31, 29, 30, "2024-05-22", "7.7060731200"),
        (33, 31, 32, "2024-05-28", "7.7239526400"),
    ]

    # A pending reversal followed by a less-extreme top must not move the anchor.
    kept = next(
        event for event in trace
        if event["action"] == "kept_anchor" and event["fractal_index"] == 25
    )
    assert kept["anchor_fractal_index"] == 23
    assert kept["pending_fractal_index"] == 24
    assert kept["price"] == "6.6422416800"



def test_real_market_other_high_revision_pens_resolve_only_after_pending_reversal():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    # Independently reviewed high-revision examples from the prefix audit.
    # Each tuple is: (new endpoint fractal, replaced endpoint, pending reversal).
    cases = [
        {
            "direction": "up",
            "start_date": "2026-09-23",
            "revisions": [
                (213, 211, 212),
                (215, 213, 214),
                (217, 215, 216),
                (219, 217, 218),
                (221, 219, 220),
            ],
        },
        {
            "direction": "down",
            "start_date": "2026-03-20",
            "revisions": [
                (182, 180, 181),
                (184, 182, 183),
                (186, 184, 185),
                (188, 186, 187),
            ],
        },
        {
            "direction": "down",
            "start_date": "2025-01-27",
            "revisions": [
                (88, 86, 87),
                (92, 88, 91),
                (94, 92, 93),
            ],
        },
        {
            "direction": "up",
            "start_date": "2025-12-05",
            "revisions": [
                (159, 157, 158),
                (161, 159, 160),
                (163, 161, 162),
            ],
        },
    ]

    for case in cases:
        start_index = next(
            i for i, fractal in enumerate(fractals)
            if fractal["kind"] == ("bottom" if case["direction"] == "up" else "top")
            and fractal["center_start_date"] == case["start_date"]
        )
        final_pen = next(
            pen for pen in result["pens"]
            if pen["direction"] == case["direction"]
            and pen["start_fractal_index"] == start_index
        )
        replacements = [
            event for event in trace
            if event["action"] == "replaced_anchor"
            and event.get("fractal_index") in {item[0] for item in case["revisions"]}
        ]
        actual = [
            (
                event["fractal_index"],
                event["replaced_fractal_index"],
                event["pending_fractal_index"],
            )
            for event in replacements
        ]
        assert actual == case["revisions"]

        # Every replacement must extend the same-kind anchor in the correct
        # direction. The short gap between old and new same-kind endpoints is
        # intentionally not subject to the >=4 opposite-endpoint pen rule.
        for new_index, old_index, pending_index in case["revisions"]:
            new = fractals[new_index]
            old = fractals[old_index]
            pending = fractals[pending_index]
            assert pending["kind"] != old["kind"]
            assert old["center_index"] < pending["center_index"] < new["center_index"]
            if case["direction"] == "up":
                assert new["kind"] == "top"
                assert Decimal(new["high"]) > Decimal(old["high"])
            else:
                assert new["kind"] == "bottom"
                assert Decimal(new["low"]) < Decimal(old["low"])

        assert final_pen["end_fractal_index"] == case["revisions"][-1][0]



def test_all_real_market_anchor_revisions_have_pending_and_extend_the_extreme():
    saved = json.loads(REAL_DATASET.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)
    fractals = result["fractals"]
    trace = result["pen_trace"]

    replacements = [
        event for event in trace
        if event["action"] == "replaced_anchor"
    ]
    assert len(replacements) == 53

    for event in replacements:
        new_index = event["fractal_index"]
        old_index = event["replaced_fractal_index"]
        pending_index = event["pending_fractal_index"]
        new = fractals[new_index]
        old = fractals[old_index]
        pending = fractals[pending_index]

        # A same-kind endpoint can only replace the active anchor after an
        # opposite-kind candidate was held as pending between the two.
        assert new["kind"] == old["kind"]
        assert pending["kind"] != old["kind"]
        assert old["center_index"] < pending["center_index"] < new["center_index"]

        # The replacement must extend the current directional extreme.
        if new["kind"] == "top":
            assert Decimal(new["high"]) > Decimal(old["high"])
        else:
            assert new["kind"] == "bottom"
            assert Decimal(new["low"]) < Decimal(old["low"])

        assert any(
            item["action"] == "anchor_replaced"
            and item["fractal_index"] == old_index
            and item["replacement_fractal_index"] == new_index
            for item in trace
        )
        assert any(
            item["action"] == "pending_cleared"
            and item["fractal_index"] == pending_index
            and item["resolver_fractal_index"] == new_index
            for item in trace
        )
