import json
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.chan.models import (
    Fractal,
    FractalKind,
    FractalStatus,
    PenDirection,
    PenStatus,
)
from app.chan.pens import (
    MIN_CENTER_GAP,
    PenConstructionError,
    analyze_pens,
    build_pens,
)


def fractal(center, kind, high, low, *, status=FractalStatus.CONFIRMED):
    return Fractal(
        kind=kind,
        center_index=center,
        left_index=center - 1,
        right_index=center + 1,
        center_start_raw_index=center * 2,
        center_end_raw_index=center * 2 + 1,
        center_start_date=date(2024, 1, 1) + timedelta(days=center * 2),
        center_end_date=date(2024, 1, 1) + timedelta(days=center * 2 + 1),
        high=Decimal(str(high)),
        low=Decimal(str(low)),
        status=status,
        confirmation_index=(
            center + 2 if status is FractalStatus.CONFIRMED else None
        ),
    )


def trace_actions(trace, index):
    return [event["action"] for event in trace if event["fractal_index"] == index]


@pytest.mark.parametrize("gap", [MIN_CENTER_GAP - 1, MIN_CENTER_GAP, MIN_CENTER_GAP + 1])
@pytest.mark.parametrize(
    ("first_kind", "first_high", "first_low", "second_kind", "second_high", "second_low"),
    [
        (FractalKind.BOTTOM, 12, 8, FractalKind.TOP, 20, 14),
        (FractalKind.TOP, 20, 14, FractalKind.BOTTOM, 12, 8),
    ],
)
def test_gap_boundary_in_both_directions(
    gap, first_kind, first_high, first_low, second_kind, second_high, second_low
):
    pens = build_pens([
        fractal(2, first_kind, first_high, first_low),
        fractal(2 + gap, second_kind, second_high, second_low),
    ])
    assert len(pens) == (1 if gap >= MIN_CENTER_GAP else 0)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ((FractalKind.BOTTOM, 12, 8), (FractalKind.TOP, 8, 7)),
        ((FractalKind.BOTTOM, 12, 8), (FractalKind.TOP, 8, 8)),
        # DOWN pen uses the top high and bottom low. Equal or higher lows
        # therefore produce zero or wrong-direction amplitude.
        ((FractalKind.TOP, 20, 14), (FractalKind.BOTTOM, 21, 20)),
        ((FractalKind.TOP, 20, 14), (FractalKind.BOTTOM, 22, 21)),
    ],
)
def test_zero_or_wrong_direction_amplitude_is_rejected(first, second):
    assert build_pens([
        fractal(2, *first),
        fractal(6, *second),
    ]) == ()


def test_all_invalid_initial_pairs_produce_no_pen_and_explain_rejections():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(5, FractalKind.TOP, 20, 14),
        fractal(8, FractalKind.BOTTOM, 11, 7),
    ])
    assert pens == ()
    assert any(event["action"] == "initial_pair_rejected" for event in trace)
    assert any(event["reason"] == "no_valid_initial_adjacent_pair" for event in trace)


def test_pending_is_cleared_when_same_kind_candidate_arrives_without_replacement():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 19, 13),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 6
    assert any(
        event["action"] == "kept_anchor"
        and event["reason"] == "not_more_extreme_than_active_anchor"
        for event in trace
    )
    assert any(
        event["action"] == "pending_cleared"
        and event["reason"] == "resolved_by_next_same_kind_candidate"
        for event in trace
    )


def test_pending_reversal_is_resolved_by_more_extreme_same_kind_candidate():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 11
    assert pens[1].start_center_index == 11
    assert "replaced_anchor" in trace_actions(trace, 3)
    assert "anchor_replaced" in trace_actions(trace, 1)
    assert "pending_cleared" in trace_actions(trace, 2)


def test_provisional_start_or_end_makes_pen_provisional():
    provisional_bottom = fractal(
        2, FractalKind.BOTTOM, 12, 8, status=FractalStatus.PROVISIONAL
    )
    confirmed_top = fractal(6, FractalKind.TOP, 20, 14)
    provisional_top = fractal(
        6, FractalKind.TOP, 20, 14, status=FractalStatus.PROVISIONAL
    )
    confirmed_bottom = fractal(2, FractalKind.BOTTOM, 12, 8)

    for pair in (
        [provisional_bottom, confirmed_top],
        [confirmed_bottom, provisional_top],
    ):
        pen = build_pens(pair)[0]
        assert pen.status is PenStatus.PROVISIONAL
        assert pen.confirmation_index is None


def test_trace_is_json_serializable_and_accounts_for_every_input_fractal():
    source = [
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ]
    pens, trace = analyze_pens(source)
    json.dumps(trace, ensure_ascii=False)
    seen = {event["fractal_index"] for event in trace}
    assert seen == set(range(len(source)))
    assert pens == build_pens(source)


def test_equal_same_kind_extreme_keeps_earlier_candidate():
    pens = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.TOP, 20, 13),
        fractal(10, FractalKind.BOTTOM, 12, 7),
    ])
    assert len(pens) == 1
    assert pens[0].start_center_index == 2


def test_duplicate_centers_are_rejected():
    with pytest.raises(PenConstructionError, match="strictly ordered"):
        build_pens([
            fractal(2, FractalKind.BOTTOM, 12, 8),
            fractal(2, FractalKind.TOP, 20, 14),
        ])



def test_invalid_price_amplitude_enters_pending_and_more_extreme_anchor_replaces_endpoint():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8),
        fractal(10, FractalKind.TOP, 7, 5),  # UP amplitude is invalid: 7 <= 8
        fractal(14, FractalKind.BOTTOM, 11, 7),  # lower low replaces old bottom
    ])

    assert len(pens) == 1
    assert pens[0].direction is PenDirection.DOWN
    assert pens[0].end_center_index == 14
    assert pens[0].end_price == Decimal("7")
    assert "pending" in trace_actions(trace, 2)
    assert "replaced_anchor" in trace_actions(trace, 3)
    assert any(
        event["fractal_index"] == 2
        and event["action"] == "pending"
        and event["reason"] == "UP pen must have positive price amplitude"
        for event in trace
    )


def test_invalid_price_pending_is_cleared_when_anchor_kind_candidate_is_not_more_extreme():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8),
        fractal(10, FractalKind.TOP, 7, 5),  # invalid UP amplitude, becomes pending
        fractal(14, FractalKind.BOTTOM, 13, 8.5),  # not a lower low
        fractal(18, FractalKind.TOP, 16, 12),  # valid UP from original bottom
    ])

    assert len(pens) == 2
    assert pens[0].direction is PenDirection.DOWN
    assert pens[0].end_center_index == 6
    assert pens[1].direction is PenDirection.UP
    assert pens[1].start_center_index == 6
    assert pens[1].end_center_index == 18
    assert "kept_anchor" in trace_actions(trace, 3)
    assert "pending_cleared" in trace_actions(trace, 2)
