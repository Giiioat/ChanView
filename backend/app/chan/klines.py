from collections.abc import Sequence

from app.data.models import Kline

from .models import Direction, NormalizationResult, NormalizedKline


class KlineNormalizationError(ValueError):
    """Raised when raw klines cannot form one ordered, homogeneous series."""


def _validate_input(klines: Sequence[Kline]) -> None:
    if not klines:
        return

    first = klines[0]
    previous_date = first.trade_date
    for index, kline in enumerate(klines):
        if (
            kline.symbol != first.symbol
            or kline.timeframe != first.timeframe
            or kline.adjust != first.adjust
        ):
            raise KlineNormalizationError(
                "all klines must share symbol, timeframe and adjustment"
            )
        if index and kline.trade_date <= previous_date:
            raise KlineNormalizationError(
                "klines must be strictly ordered by trade_date with no duplicates"
            )
        previous_date = kline.trade_date


def _contains(a: NormalizedKline, b: Kline) -> bool:
    """Return True when either inclusive price interval contains the other."""
    return (
        a.high >= b.high and a.low <= b.low
    ) or (
        b.high >= a.high and b.low <= a.low
    )


def _direction_between(a: NormalizedKline, b: Kline) -> Direction:
    if b.high > a.high and b.low > a.low:
        return Direction.UP
    if b.high < a.high and b.low < a.low:
        return Direction.DOWN
    raise KlineNormalizationError(
        "non-containing intervals must move both high and low in one direction"
    )


def _merge(
    current: NormalizedKline,
    raw: Kline,
    raw_index: int,
    direction: Direction,
) -> NormalizedKline:
    if direction is Direction.UP:
        high = max(current.high, raw.high)
        low = max(current.low, raw.low)
    else:
        high = min(current.high, raw.high)
        low = min(current.low, raw.low)

    return NormalizedKline(
        high=high,
        low=low,
        direction=direction,
        start_raw_index=current.start_raw_index,
        end_raw_index=raw_index,
        start_date=current.start_date,
        end_date=raw.trade_date,
        raw_count=raw_index - current.start_raw_index + 1,
    )


def normalize_klines(klines: Sequence[Kline]) -> NormalizationResult:
    """Remove K-line inclusions using ChanView's KLINE-V1 draft rules.

    Direction is bootstrapped from the first adjacent pair of raw bars whose
    price intervals do not contain one another. Once found, the entire prefix
    is replayed using that direction. A single raw bar is returned as an
    undirected seed; a multi-bar all-inclusive sequence returns no bars.
    """
    raw = list(klines)
    _validate_input(raw)

    if not raw:
        return NormalizationResult(
            bars=(), direction_initialized=False, initial_direction=None
        )

    if len(raw) == 1:
        bar = NormalizedKline(
            high=raw[0].high,
            low=raw[0].low,
            direction=None,
            start_raw_index=0,
            end_raw_index=0,
            start_date=raw[0].trade_date,
            end_date=raw[0].trade_date,
            raw_count=1,
        )
        return NormalizationResult(
            bars=(bar,), direction_initialized=False, initial_direction=None
        )

    initial_direction = None
    for previous, current in zip(raw, raw[1:]):
        previous_range = NormalizedKline(
            high=previous.high,
            low=previous.low,
            direction=None,
            start_raw_index=0,
            end_raw_index=0,
            start_date=previous.trade_date,
            end_date=previous.trade_date,
            raw_count=1,
        )
        if not _contains(previous_range, current):
            initial_direction = _direction_between(previous_range, current)
            break

    if initial_direction is None:
        return NormalizationResult(
            bars=(), direction_initialized=False, initial_direction=None
        )

    direction = initial_direction
    first = raw[0]
    current_bar = NormalizedKline(
        high=first.high,
        low=first.low,
        direction=direction,
        start_raw_index=0,
        end_raw_index=0,
        start_date=first.trade_date,
        end_date=first.trade_date,
        raw_count=1,
    )
    result: list[NormalizedKline] = []

    for raw_index, item in enumerate(raw[1:], start=1):
        if _contains(current_bar, item):
            current_bar = _merge(current_bar, item, raw_index, direction)
            continue

        next_direction = _direction_between(current_bar, item)
        result.append(current_bar)
        direction = next_direction
        current_bar = NormalizedKline(
            high=item.high,
            low=item.low,
            direction=direction,
            start_raw_index=raw_index,
            end_raw_index=raw_index,
            start_date=item.trade_date,
            end_date=item.trade_date,
            raw_count=1,
        )

    result.append(current_bar)
    return NormalizationResult(
        bars=tuple(result),
        direction_initialized=True,
        initial_direction=initial_direction,
    )
