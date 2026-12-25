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


def test_invalid_pair_is_not_bridged_but_next_pair_is_checked():
    result = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(5, FractalKind.BOTTOM, 12, 8),  # too close to first
        fractal(9, FractalKind.TOP, 22, 15),
    ])
    assert len(result) == 1
    assert result[0].start_center_index == 5
    assert result[0].end_center_index == 9
    assert result[0].direction is PenDirection.UP


def test_adjacent_pens_can_share_endpoint_fractal():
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


def test_non_positive_price_amplitude_does_not_make_or_bridge_pen():
    result = build_pens([
        fractal(2, FractalKind.BOTTOM, 18, 15),
        fractal(6, FractalKind.TOP, 14, 12),
        fractal(10, FractalKind.BOTTOM, 10, 5),
    ])
    # First pair has top.high <= bottom.low; second pair remains eligible.
    assert len(result) == 1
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
