from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.data.models import Kline
from app.chan.klines import KlineNormalizationError, normalize_klines
from app.chan.models import Direction


def make_kline(index, high, low, *, symbol="600000", timeframe="daily", adjust="qfq"):
    day = date(2024, 1, 1) + timedelta(days=index)
    high, low = Decimal(str(high)), Decimal(str(low))
    return Kline(
        symbol=symbol,
        timeframe=timeframe,
        trade_date=day,
        open=(high + low) / 2,
        high=high,
        low=low,
        close=(high + low) / 2,
        volume=Decimal("100"),
        amount=Decimal("1000"),
        adjust=adjust,
    )


def ranges(result):
    return [(bar.low, bar.high) for bar in result.bars]


def test_empty_input_has_no_direction():
    result = normalize_klines([])
    assert result.bars == ()
    assert result.direction_initialized is False
    assert result.initial_direction is None


def test_single_bar_is_returned_without_inventing_direction():
    result = normalize_klines([make_kline(0, 10, 5)])
    assert len(result.bars) == 1
    assert result.bars[0].direction is None
    assert result.direction_initialized is False


def test_upward_initialization_and_inclusion_merge():
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, 12, 7),
        make_kline(2, 11, 8),
        make_kline(3, 14, 9),
    ])
    assert result.initial_direction is Direction.UP
    assert ranges(result) == [
        (Decimal("5"), Decimal("10")),
        (Decimal("8"), Decimal("12")),
        (Decimal("9"), Decimal("14")),
    ]


def test_downward_initialization_and_inclusion_merge():
    result = normalize_klines([
        make_kline(0, 14, 9),
        make_kline(1, 12, 7),
        make_kline(2, 11, 8),
    ])
    assert result.initial_direction is Direction.DOWN
    assert ranges(result) == [
        (Decimal("9"), Decimal("14")),
        (Decimal("7"), Decimal("11")),
    ]


def test_initial_inclusion_is_replayed_after_direction_bootstrap():
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, 9, 6),
        make_kline(2, 11, 7),
    ])
    assert result.initial_direction is Direction.UP
    assert ranges(result) == [
        (Decimal("6"), Decimal("10")),
        (Decimal("7"), Decimal("11")),
    ]
    assert result.bars[0].start_raw_index == 0
    assert result.bars[0].end_raw_index == 1


def test_all_inclusive_multiple_bars_do_not_guess_direction():
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, 9, 6),
        make_kline(2, 8, 7),
    ])
    assert result.bars == ()
    assert result.direction_initialized is False


@pytest.mark.parametrize(
    "second",
    [
        (10, 4),  # equal high
        (11, 5),  # equal low
        (10, 5),  # identical interval
    ],
)
def test_equal_boundaries_are_inclusive(second):
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, second[0], second[1]),
        make_kline(2, 12, 7),
    ])
    assert result.direction_initialized is True
    assert result.bars[0].start_raw_index == 0
    assert result.bars[0].end_raw_index == 1


def test_multiple_inclusions_keep_merging_same_normalized_bar():
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, 12, 7),
        make_kline(2, 11, 8),
        make_kline(3, 10, 9),
        make_kline(4, 13, 10),
    ])
    assert ranges(result) == [
        (Decimal("5"), Decimal("10")),
        (Decimal("9"), Decimal("12")),
        (Decimal("10"), Decimal("13")),
    ]
    merged = result.bars[1]
    assert (merged.start_raw_index, merged.end_raw_index, merged.raw_count) == (1, 3, 3)


def test_direction_changes_on_new_bar_after_reversal():
    result = normalize_klines([
        make_kline(0, 10, 5),
        make_kline(1, 12, 7),
        make_kline(2, 14, 9),
        make_kline(3, 11, 6),
    ])
    # The reversal bar is a new, separate normalized bar. The preceding
    # peak bar retains the UP direction that formed it.
    assert ranges(result) == [
        (Decimal("5"), Decimal("10")),
        (Decimal("7"), Decimal("12")),
        (Decimal("9"), Decimal("14")),
        (Decimal("6"), Decimal("11")),
    ]
    assert [bar.direction for bar in result.bars] == [
        Direction.UP, Direction.UP, Direction.UP, Direction.DOWN
    ]


def test_raw_index_ranges_are_contiguous_and_cover_all_input():
    raw = [
        make_kline(0, 10, 5),
        make_kline(1, 12, 7),
        make_kline(2, 11, 8),
        make_kline(3, 14, 9),
        make_kline(4, 16, 11),
    ]
    result = normalize_klines(raw)
    assert result.bars[0].start_raw_index == 0
    assert result.bars[-1].end_raw_index == len(raw) - 1
    for left, right in zip(result.bars, result.bars[1:]):
        assert left.end_raw_index + 1 == right.start_raw_index
    for bar in result.bars:
        assert bar.raw_count == bar.end_raw_index - bar.start_raw_index + 1
        assert bar.end_date >= bar.start_date


@pytest.mark.parametrize(
    "raw, message",
    [
        (
            [make_kline(1, 10, 5), make_kline(0, 11, 6)],
            "strictly ordered",
        ),
        (
            [make_kline(0, 10, 5), make_kline(0, 11, 6)],
            "strictly ordered",
        ),
        (
            [make_kline(0, 10, 5), make_kline(1, 11, 6, symbol="000001")],
            "share symbol",
        ),
        (
            [make_kline(0, 10, 5), make_kline(1, 11, 6, timeframe="weekly")],
            "share symbol",
        ),
        (
            [make_kline(0, 10, 5), make_kline(1, 11, 6, adjust="")],
            "share symbol",
        ),
    ],
)
def test_invalid_series_is_rejected(raw, message):
    with pytest.raises(KlineNormalizationError, match=message):
        normalize_klines(raw)


def test_prices_remain_decimal():
    result = normalize_klines([
        make_kline(0, "10.10", "5.10"),
        make_kline(1, "12.20", "7.20"),
        make_kline(2, "11.30", "8.30"),
    ])
    assert isinstance(result.bars[1].high, Decimal)
    assert result.bars[1].high == Decimal("12.20")
