from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.chan.models import Fractal, FractalKind, FractalStatus, PenDirection, PenStatus
from app.chan.pens import MIN_CENTER_GAP, PenConstructionError, analyze_pens, build_pens


def f(center, kind, high, low, status=FractalStatus.CONFIRMED):
    return Fractal(
        kind=kind, center_index=center, left_index=center-1, right_index=center+1,
        center_start_raw_index=center*2, center_end_raw_index=center*2+1,
        center_start_date=date(2024, 1, 1)+timedelta(days=center*2),
        center_end_date=date(2024, 1, 1)+timedelta(days=center*2+1),
        high=Decimal(str(high)), low=Decimal(str(low)), status=status,
        confirmation_index=center+2 if status is FractalStatus.CONFIRMED else None,
    )


def test_empty_and_single_fractal():
    assert build_pens([]) == ()
    assert build_pens([f(2, FractalKind.BOTTOM, 12, 8)]) == ()


def test_first_pen_stays_provisional_even_when_both_fractals_are_confirmed():
    pen = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
    ])[0]
    assert pen.direction is PenDirection.UP
    assert pen.status is PenStatus.PROVISIONAL
    assert pen.confirmation_index is None


def test_higher_top_extends_up_pen_and_lower_bottom_extends_down_pen():
    up = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.TOP, 23, 16),
    ])[0]
    assert up.end_center_index == 10
    assert up.end_price == Decimal("23")
    assert up.status is PenStatus.PROVISIONAL

    down = build_pens([
        f(2, FractalKind.TOP, 20, 14),
        f(6, FractalKind.BOTTOM, 12, 8),
        f(10, FractalKind.BOTTOM, 10, 6),
    ])[0]
    assert down.end_center_index == 10
    assert down.end_price == Decimal("6")
    assert down.status is PenStatus.PROVISIONAL


def test_valid_reverse_pen_confirms_previous_pen_only():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),  # A
        f(6, FractalKind.TOP, 20, 14),    # B
        f(10, FractalKind.TOP, 23, 16),   # C: extend
        f(14, FractalKind.BOTTOM, 18, 15),# D: valid C->D
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 10
    assert pens[0].status is PenStatus.CONFIRMED
    assert pens[0].confirmation_index == 16
    assert pens[1].direction is PenDirection.DOWN
    assert pens[1].start_center_index == 10
    assert pens[1].status is PenStatus.PROVISIONAL


def test_confirmation_index_is_not_moved_when_new_pen_endpoint_later_extends():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),  # A
        f(6, FractalKind.TOP, 20, 14),    # C
        f(10, FractalKind.BOTTOM, 18, 15),# D confirms A->C
        f(14, FractalKind.BOTTOM, 16, 12),# E extends the new DOWN pen
    ])
    assert len(pens) == 2
    assert pens[0].status is PenStatus.CONFIRMED
    assert pens[0].end_center_index == 6
    assert pens[0].confirmation_index == 12
    assert pens[1].status is PenStatus.PROVISIONAL
    assert pens[1].end_center_index == 14
    assert pens[1].end_price == Decimal("12")


def test_down_pen_confirmation_is_symmetric():
    pens = build_pens([
        f(2, FractalKind.TOP, 20, 14),
        f(6, FractalKind.BOTTOM, 12, 8),
        f(10, FractalKind.BOTTOM, 10, 6),
        f(14, FractalKind.TOP, 13, 9),
    ])
    assert len(pens) == 2
    assert pens[0].direction is PenDirection.DOWN
    assert pens[0].end_center_index == 10
    assert pens[0].status is PenStatus.CONFIRMED
    assert pens[0].confirmation_index == 16
    assert pens[1].direction is PenDirection.UP
    assert pens[1].status is PenStatus.PROVISIONAL


def test_two_fractal_groups_need_one_independent_normalized_bar():
    assert MIN_CENTER_GAP == 4
    assert len(build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
    ])) == 1
    assert build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(5, FractalKind.TOP, 20, 14),
    ]) == ()


def test_too_close_reverse_fractal_does_not_end_current_pen():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(9, FractalKind.BOTTOM, 11, 7),
        f(10, FractalKind.TOP, 23, 16),
    ])
    assert len(pens) == 1
    assert pens[0].end_center_index == 10
    assert pens[0].status is PenStatus.PROVISIONAL


def test_non_extreme_and_equal_same_kind_fractals_keep_earlier_endpoint():
    pen = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.TOP, 20, 13),
        f(14, FractalKind.TOP, 19, 12),
    ])[0]
    assert pen.end_center_index == 6


def test_price_direction_is_required_to_form_reverse_pen():
    # The initial bottom-to-top pair has no positive UP amplitude.
    assert build_pens([
        f(2, FractalKind.BOTTOM, 30, 25),
        f(6, FractalKind.TOP, 20, 18),
    ]) == ()

    # A bottom above the current top's high cannot reverse the UP pen.
    up = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.BOTTOM, 22, 21),
        f(14, FractalKind.TOP, 24, 17),
    ])
    assert len(up) == 1
    assert up[0].direction is PenDirection.UP
    assert up[0].end_center_index == 14
    assert up[0].status is PenStatus.PROVISIONAL

    # A top below the current bottom's low cannot reverse the DOWN pen.
    down = build_pens([
        f(2, FractalKind.TOP, 20, 14),
        f(6, FractalKind.BOTTOM, 12, 8),
        f(10, FractalKind.TOP, 7, 6),
        f(14, FractalKind.BOTTOM, 5, 2),
    ])
    assert len(down) == 1
    assert down[0].direction is PenDirection.DOWN
    assert down[0].end_center_index == 14
    assert down[0].status is PenStatus.PROVISIONAL


def test_provisional_reverse_fractal_does_not_confirm_previous_pen():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.BOTTOM, 18, 15, FractalStatus.PROVISIONAL),
    ])
    assert len(pens) == 2
    assert all(p.status is PenStatus.PROVISIONAL for p in pens)


def test_chain_shares_endpoints_alternates_and_only_last_pen_is_provisional():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.BOTTOM, 18, 15),
        f(14, FractalKind.TOP, 19, 16),
        f(18, FractalKind.BOTTOM, 16, 13),
    ])
    assert len(pens) == 4
    for previous, current in zip(pens, pens[1:]):
        assert previous.end_fractal_index == current.start_fractal_index
        assert previous.end_center_index == current.start_center_index
        assert previous.direction is not current.direction
        assert previous.status is PenStatus.CONFIRMED
    assert pens[-1].status is PenStatus.PROVISIONAL


def test_trace_explains_extension_and_confirmation():
    pens, trace = analyze_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(10, FractalKind.TOP, 23, 16),
        f(14, FractalKind.BOTTOM, 18, 15),
    ])
    assert pens[0].status is PenStatus.CONFIRMED
    actions = [event["action"] for event in trace]
    assert "endpoint_extended" in actions
    assert "previous_pen_confirmed" in actions
    assert "next_pen_started" in actions


def test_unsorted_or_duplicate_fractal_centers_are_rejected():
    with pytest.raises(PenConstructionError, match="strictly ordered"):
        build_pens([f(6, FractalKind.BOTTOM, 12, 8), f(2, FractalKind.TOP, 20, 14)])
    with pytest.raises(PenConstructionError, match="strictly ordered"):
        build_pens([f(2, FractalKind.BOTTOM, 12, 8), f(2, FractalKind.TOP, 20, 14)])
