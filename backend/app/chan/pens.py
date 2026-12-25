from collections.abc import Sequence

from .models import (
    Fractal,
    FractalKind,
    FractalStatus,
    Pen,
    PenDirection,
    PenStatus,
)


class PenConstructionError(ValueError):
    """Raised when the fractal sequence cannot be used to construct pens."""


def _validate_fractals(fractals: Sequence[Fractal]) -> None:
    previous_center = -1
    for fractal in fractals:
        if fractal.center_index <= previous_center:
            raise PenConstructionError(
                "fractals must be strictly ordered by center_index without duplicates"
            )
        if (
            fractal.left_index != fractal.center_index - 1
            or fractal.right_index != fractal.center_index + 1
        ):
            raise PenConstructionError(
                "each fractal must reference three consecutive normalized bars"
            )
        if fractal.high < fractal.low:
            raise PenConstructionError("fractal high must be >= low")
        previous_center = fractal.center_index


def _more_extreme(candidate: Fractal, previous: Fractal) -> bool:
    if candidate.kind is FractalKind.TOP:
        return candidate.high > previous.high
    return candidate.low < previous.low


def _compress_same_kind(
    fractals: Sequence[Fractal],
) -> list[tuple[int, Fractal]]:
    """Keep only the more extreme member of each consecutive same-kind run."""
    selected: list[tuple[int, Fractal]] = []
    for original_index, candidate in enumerate(fractals):
        if not selected or selected[-1][1].kind is not candidate.kind:
            selected.append((original_index, candidate))
            continue

        if _more_extreme(candidate, selected[-1][1]):
            selected[-1] = (original_index, candidate)
        # Equal extrema deliberately retain the earlier candidate.
    return selected


def build_pens(fractals: Sequence[Fractal]) -> tuple[Pen, ...]:
    """Build ChanView PEN-V1 strokes from an ordered fractal sequence.

    Same-kind runs are compressed to their more extreme fractal. Adjacent
    opposite-kind candidates form a pen only when their center indices are
    at least four normalized bars apart and their endpoint prices have
    strictly positive amplitude. Invalid pairs are not bridged.
    """
    source = tuple(fractals)
    _validate_fractals(source)
    if len(source) < 2:
        return ()

    candidates = _compress_same_kind(source)
    pens: list[Pen] = []

    for (start_index, start), (end_index, end) in zip(
        candidates, candidates[1:]
    ):
        if start.kind is end.kind:
            raise PenConstructionError(
                "same-kind fractals remain after same-kind compression"
            )

        if end.center_index - start.center_index < 4:
            continue

        if start.kind is FractalKind.BOTTOM:
            direction = PenDirection.UP
            start_price = start.low
            end_price = end.high
        else:
            direction = PenDirection.DOWN
            start_price = start.high
            end_price = end.low

        if direction is PenDirection.UP and end_price <= start_price:
            continue
        if direction is PenDirection.DOWN and end_price >= start_price:
            continue

        confirmed = (
            start.status is FractalStatus.CONFIRMED
            and end.status is FractalStatus.CONFIRMED
        )
        status = PenStatus.CONFIRMED if confirmed else PenStatus.PROVISIONAL

        pens.append(
            Pen(
                direction=direction,
                start_fractal_index=start_index,
                end_fractal_index=end_index,
                start_center_index=start.center_index,
                end_center_index=end.center_index,
                start_kind=start.kind,
                end_kind=end.kind,
                start_price=start_price,
                end_price=end_price,
                start_raw_start_index=start.center_start_raw_index,
                start_raw_end_index=start.center_end_raw_index,
                end_raw_start_index=end.center_start_raw_index,
                end_raw_end_index=end.center_end_raw_index,
                start_date=start.center_start_date,
                end_date=end.center_end_date,
                status=status,
                confirmation_index=(
                    end.confirmation_index if confirmed else None
                ),
            )
        )

    return tuple(pens)
