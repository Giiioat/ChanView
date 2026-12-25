from collections.abc import Sequence

from .models import (
    Fractal,
    FractalKind,
    FractalStatus,
    NormalizedKline,
)


class FractalDetectionError(ValueError):
    """Raised when normalized klines are not a valid ordered series."""


def _validate_input(bars: Sequence[NormalizedKline]) -> None:
    for index, bar in enumerate(bars):
        if bar.high < bar.low:
            raise FractalDetectionError("normalized kline high must be >= low")
        if bar.raw_count != bar.end_raw_index - bar.start_raw_index + 1:
            raise FractalDetectionError("normalized kline raw_count is inconsistent")
        if index == 0:
            continue
        previous = bars[index - 1]
        if bar.start_raw_index != previous.end_raw_index + 1:
            raise FractalDetectionError(
                "normalized kline raw index ranges must be contiguous and non-overlapping"
            )
        if bar.start_date < previous.end_date:
            raise FractalDetectionError(
                "normalized klines must be ordered by date"
            )


def detect_fractals(bars: Sequence[NormalizedKline]) -> tuple[Fractal, ...]:
    """Detect strict three-bar top and bottom fractals.

    A fractal is provisional while its right-hand normalized bar is the
    current tail. It becomes confirmed once a subsequent normalized bar
    exists and therefore closes that right-hand bar.
    """
    normalized = tuple(bars)
    _validate_input(normalized)

    if len(normalized) < 3:
        return ()

    result: list[Fractal] = []
    last_index = len(normalized) - 1

    for center_index in range(1, last_index):
        left = normalized[center_index - 1]
        center = normalized[center_index]
        right = normalized[center_index + 1]

        if (
            center.high > left.high
            and center.high > right.high
            and center.low > left.low
            and center.low > right.low
        ):
            kind = FractalKind.TOP
        elif (
            center.high < left.high
            and center.high < right.high
            and center.low < left.low
            and center.low < right.low
        ):
            kind = FractalKind.BOTTOM
        else:
            continue

        right_is_tail = center_index + 1 == last_index
        status = (
            FractalStatus.PROVISIONAL
            if right_is_tail
            else FractalStatus.CONFIRMED
        )
        result.append(
            Fractal(
                kind=kind,
                center_index=center_index,
                left_index=center_index - 1,
                right_index=center_index + 1,
                center_start_raw_index=center.start_raw_index,
                center_end_raw_index=center.end_raw_index,
                center_start_date=center.start_date,
                center_end_date=center.end_date,
                high=center.high,
                low=center.low,
                status=status,
                confirmation_index=None if right_is_tail else center_index + 2,
            )
        )

    return tuple(result)
