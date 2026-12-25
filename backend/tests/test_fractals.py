from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.chan.fractals import FractalDetectionError, detect_fractals
from app.chan.models import (
    Direction,
    FractalKind,
    FractalStatus,
    NormalizedKline,
)


def bar(index, high, low, *, raw_start=None, raw_end=None):
    raw_start = index if raw_start is None else raw_start
    raw_end = raw_start if raw_end is None else raw_end
    return NormalizedKline(
        high=Decimal(str(high)),
        low=Decimal(str(low)),
        direction=Direction.UP,
        start_raw_index=raw_start,
        end_raw_index=raw_end,
        start_date=date(2024, 1, 1) + timedelta(days=raw_start),
        end_date=date(2024, 1, 1) + timedelta(days=raw_end),
        raw_count=raw_end - raw_start + 1,
    )


def test_empty_and_short_sequences_have_no_fractals():
    assert detect_fractals([]) == ()
    assert detect_fractals([bar(0, 10, 5)]) == ()
    assert detect_fractals([bar(0, 10, 5), bar(1, 12, 7)]) == ()


def test_detects_top_fractal_as_provisional_at_tail():
    result = detect_fractals([
        bar(0, 10, 5),
        bar(1, 12, 7),
        bar(2, 15, 9),
        bar(3, 13, 8),
    ])
    assert len(result) == 1
    fractal = result[0]
    assert fractal.kind is FractalKind.TOP
    assert fractal.center_index == 2
    assert fractal.status is FractalStatus.PROVISIONAL
    assert fractal.confirmation_index is None
    assert (fractal.high, fractal.low) == (Decimal("15"), Decimal("9"))


def test_detects_bottom_fractal():
    result = detect_fractals([
        bar(0, 15, 10),
        bar(1, 13, 8),
        bar(2, 11, 5),
        bar(3, 12, 7),
        bar(4, 14, 9),
    ])
    assert len(result) == 1
    assert result[0].kind is FractalKind.BOTTOM
    assert result[0].center_index == 2
    assert result[0].status is FractalStatus.CONFIRMED
    assert result[0].confirmation_index == 4


@pytest.mark.parametrize(
    "values",
    [
        [(10, 5), (12, 7), (12, 9), (11, 8)],  # equal high
        [(10, 5), (12, 7), (15, 7), (13, 8)],  # equal low
        [(10, 5), (12, 7), (15, 9), (15, 8)],  # equal right high
    ],
)
def test_equal_boundaries_do_not_form_top(values):
    assert detect_fractals([bar(i, h, l) for i, (h, l) in enumerate(values)]) == ()


def test_high_only_or_low_only_extreme_is_not_a_fractal():
    high_only = [bar(0, 10, 5), bar(1, 15, 6), bar(2, 12, 7)]
    # The center has the lowest low, but its high is between the neighbors.
    low_only = [bar(0, 10, 5), bar(1, 11, 1), bar(2, 12, 2)]
    assert detect_fractals(high_only) == ()
    assert detect_fractals(low_only) == ()


def test_first_and_last_bars_are_never_centers():
    # With exactly three bars, only index 1 is eligible as a center.
    result = detect_fractals([
        bar(0, 10, 5), bar(1, 15, 9), bar(2, 12, 7)
    ])
    assert len(result) == 1
    assert result[0].center_index == 1


def test_multiple_fractals_are_ordered_by_center_index():
    result = detect_fractals([
        bar(0, 10, 5),
        bar(1, 15, 9),
        bar(2, 12, 7),
        bar(3, 8, 3),
        bar(4, 11, 6),
        bar(5, 14, 8),
    ])
    assert [item.center_index for item in result] == [1, 3]
    assert [item.kind for item in result] == [
        FractalKind.TOP,
        FractalKind.BOTTOM,
    ]


def test_provisional_fractal_upgrades_to_confirmed_when_right_bar_closes():
    prefix = [bar(0, 10, 5), bar(1, 15, 9), bar(2, 12, 7)]
    provisional = detect_fractals(prefix)
    assert provisional[0].status is FractalStatus.PROVISIONAL

    extended = detect_fractals(prefix + [bar(3, 13, 8)])
    assert extended[0].status is FractalStatus.CONFIRMED
    assert extended[0].confirmation_index == 3


def test_fractal_carries_center_raw_range_and_dates():
    result = detect_fractals([
        bar(0, 10, 5, raw_start=0, raw_end=1),
        bar(1, 15, 9, raw_start=2, raw_end=4),
        bar(2, 12, 7, raw_start=5, raw_end=6),
    ])
    fractal = result[0]
    assert (fractal.center_start_raw_index, fractal.center_end_raw_index) == (2, 4)
    assert fractal.center_start_date == date(2024, 1, 3)
    assert fractal.center_end_date == date(2024, 1, 5)


def test_invalid_raw_ranges_are_rejected():
    bars = [bar(0, 10, 5), bar(1, 12, 7, raw_start=3), bar(2, 15, 9, raw_start=4)]
    with pytest.raises(FractalDetectionError, match="contiguous"):
        detect_fractals(bars)


def test_prices_are_compared_as_decimal():
    result = detect_fractals([
        bar(0, "10.10", "5.10"),
        bar(1, "12.20", "7.20"),
        bar(2, "15.30", "9.30"),
        bar(3, "13.40", "8.40"),
    ])
    assert result[0].high == Decimal("15.30")
    assert isinstance(result[0].high, Decimal)
