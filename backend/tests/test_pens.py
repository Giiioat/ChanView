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
from app.chan.pens import PenConstructionError, build_pens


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


def test_empty_and_single_fractal_sequences_have_no_pens():
    assert build_pens([]) == ()
    assert build_pens([fractal(2, FractalKind.BOTTOM, 12, 8)]) == ()


def test_bottom_to_top_builds_up_pen():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
    ])
    assert len(result) == 1
    pen = result[0]
    assert pen.direction is PenDirection.UP
    assert pen.start_price == Decimal("8")
    assert pen.end_price == Decimal("20")
    assert pen.status is PenStatus.CONFIRMED
    assert pen.confirmation_index == 8


def test_top_to_bottom_builds_down_pen():
    result = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8),
    ])
    assert len(result) == 1
    assert result[0].direction is PenDirection.DOWN
    assert result[0].start_price == Decimal("20")
    assert result[0].end_price == Decimal("8")


def test_consecutive_tops_keep_the_higher_high():
    result = build_pens([
        fractal(2, FractalKind.TOP, 18, 12),
        fractal(6, FractalKind.TOP, 22, 15),
        fractal(10, FractalKind.BOTTOM, 12, 7),
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 6
    assert result[0].start_fractal_index == 1


def test_consecutive_bottoms_keep_the_lower_low():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 15, 9),
        fractal(6, FractalKind.BOTTOM, 12, 6),
        fractal(10, FractalKind.TOP, 20, 14),
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 6
    assert result[0].start_fractal_index == 1


def test_equal_same_kind_extreme_keeps_earlier_fractal():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 6),
        fractal(6, FractalKind.BOTTOM, 14, 6),
        fractal(10, FractalKind.TOP, 20, 15),
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 2
    assert result[0].start_fractal_index == 0


def test_center_distance_three_is_rejected_and_four_is_accepted():
    too_close = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(5, FractalKind.TOP, 20, 14),
    ])
    accepted = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
    ])
    assert too_close == ()
    assert len(accepted) == 1


def test_first_valid_pair_is_selected_after_invalid_prefix_pair():
    result = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(5, FractalKind.BOTTOM, 12, 8),  # too close to first
        fractal(9, FractalKind.TOP, 22, 15),
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 5
    assert result[0].end_center_index == 9
    assert result[0].direction is PenDirection.UP


def test_adjacent_pens_share_endpoint_and_alternate_direction():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(10, FractalKind.BOTTOM, 11, 6),
    ])
    assert len(result) == 2
    assert result[0].end_fractal_index == result[1].start_fractal_index == 1
    assert [pen.direction for pen in result] == [
        PenDirection.UP,
        PenDirection.DOWN,
    ]


def test_short_reversal_is_pending_and_more_extreme_same_kind_revises_shared_endpoint():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),   # A: initial bottom
        fractal(6, FractalKind.TOP, 20, 14, status=FractalStatus.PROVISIONAL),  # B: provisional UP endpoint
        fractal(9, FractalKind.BOTTOM, 11, 7),   # C: gap 3, pending
        fractal(11, FractalKind.TOP, 23, 16),    # D: higher top replaces B
        fractal(15, FractalKind.BOTTOM, 10, 6),  # E: valid DOWN endpoint
    ])

    assert len(result) == 2
    up, down = result
    assert up.direction is PenDirection.UP
    assert up.start_center_index == 2
    assert up.end_center_index == 11
    assert up.end_price == Decimal("23")
    assert down.direction is PenDirection.DOWN
    assert down.start_fractal_index == up.end_fractal_index
    assert down.start_center_index == 11
    assert down.end_center_index == 15
    assert [pen.direction for pen in result] == [
        PenDirection.UP,
        PenDirection.DOWN,
    ]


def test_less_extreme_same_kind_candidate_does_not_replace_active_endpoint():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),   # too close
        fractal(11, FractalKind.TOP, 19, 13),    # lower high; keep B
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])

    assert len(result) == 2
    assert result[0].end_center_index == 6
    assert result[1].start_center_index == 6
    assert result[1].end_center_index == 15


def test_unresolved_pending_tail_does_not_create_a_disconnected_pen():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),  # too close, no resolver yet
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 2
    assert result[0].end_center_index == 6


def test_provisional_endpoint_makes_pen_provisional():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(
            6,
            FractalKind.TOP,
            20,
            14,
            status=FractalStatus.PROVISIONAL,
        ),
    ])
    assert len(result) == 1
    assert result[0].status is PenStatus.PROVISIONAL
    assert result[0].confirmation_index is None


def test_non_positive_price_amplitude_skips_initial_pair_and_checks_next_pair():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 18, 15),
        fractal(6, FractalKind.TOP, 14, 12),  # invalid UP amplitude
        fractal(10, FractalKind.BOTTOM, 10, 5),
    ])
    assert len(result) == 1
    assert result[0].direction is PenDirection.DOWN
    assert result[0].start_center_index == 6
    assert result[0].end_center_index == 10


def test_unsorted_or_duplicate_centers_are_rejected():
    items = [
        fractal(6, FractalKind.BOTTOM, 12, 8),
        fractal(2, FractalKind.TOP, 20, 14),
    ]
    with pytest.raises(PenConstructionError, match="strictly ordered"):
        build_pens(items)


def test_decimal_prices_and_raw_date_mapping_are_preserved():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, "12.10", "8.10"),
        fractal(6, FractalKind.TOP, "20.30", "14.20"),
    ])
    pen = result[0]
    assert pen.start_price == Decimal("8.10")
    assert pen.end_price == Decimal("20.30")
    assert pen.start_raw_start_index == 4
    assert pen.start_raw_end_index == 5
    assert pen.end_raw_start_index == 12
    assert pen.end_raw_end_index == 13
    assert pen.start_date == date(2024, 1, 5)
    assert pen.end_date == date(2024, 1, 14)


def test_all_emitted_pens_form_one_continuous_alternating_chain():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
        fractal(19, FractalKind.TOP, 25, 18),
    ])
    for previous, current in zip(result, result[1:]):
        assert previous.end_fractal_index == current.start_fractal_index
        assert previous.end_center_index == current.start_center_index
        assert previous.direction is not current.direction


def test_short_reversal_can_replace_down_pen_bottom_endpoint():
    result = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),       # initial DOWN start
        fractal(6, FractalKind.BOTTOM, 12, 8, status=FractalStatus.PROVISIONAL),  # provisional DOWN endpoint
        fractal(9, FractalKind.TOP, 22, 15),       # short pending reversal
        fractal(11, FractalKind.BOTTOM, 11, 6),    # lower low replaces endpoint
        fractal(15, FractalKind.TOP, 25, 18),      # valid UP endpoint
    ])

    assert len(result) == 2
    down, up = result
    assert down.direction is PenDirection.DOWN
    assert down.start_center_index == 2
    assert down.end_center_index == 11
    assert down.end_price == Decimal("6")
    assert up.direction is PenDirection.UP
    assert up.start_fractal_index == down.end_fractal_index
    assert up.start_center_index == 11
    assert up.end_center_index == 15


def test_confirmed_pen_endpoint_is_frozen_after_pending_reversal():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(result) == 2
    up, down = result
    assert up.status is PenStatus.CONFIRMED
    assert up.end_center_index == 6
    assert up.end_price == Decimal("20")
    assert down.start_center_index == 6
    assert down.end_center_index == 15


def test_provisional_pen_endpoint_can_be_replaced_after_pending_reversal():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14, status=FractalStatus.PROVISIONAL),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(result) == 2
    up, down = result
    assert up.end_center_index == 11
    assert up.end_price == Decimal("23")
    assert up.status is PenStatus.CONFIRMED
    assert down.start_center_index == 11


def test_confirmed_anchor_freeze_is_visible_in_trace():
    from app.chan.pens import analyze_pens
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
    ])
    assert pens[0].end_center_index == 6
    frozen = [event for event in trace if event["action"] == "anchor_frozen"]
    assert len(frozen) == 1
    assert frozen[0]["fractal_index"] == 3
    assert frozen[0]["anchor_fractal_index"] == 1


def test_same_kind_extreme_after_confirmed_chain_start_cannot_be_globally_compressed():
    from app.chan.pens import analyze_pens

    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),   # first pair commits here
        fractal(10, FractalKind.TOP, 23, 16),  # later top is not a pre-chain candidate
        fractal(14, FractalKind.BOTTOM, 10, 6),
    ])

    assert len(pens) == 2
    assert pens[0].end_fractal_index == 1
    assert pens[1].start_fractal_index == 1
    assert pens[1].end_fractal_index == 3
    assert any(
        event["fractal_index"] == 2
        and event["action"] == "not_used"
        and event["reason"] == "same_kind_without_pending_reversal"
        for event in trace
    )
    assert not any(
        event["fractal_index"] == 1
        and event["action"] == "removed_by_compression"
        for event in trace
    )
