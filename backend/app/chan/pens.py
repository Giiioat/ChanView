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


MIN_CENTER_GAP = 4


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
    if candidate.kind is not previous.kind:
        raise PenConstructionError("extreme comparison requires same-kind fractals")
    if candidate.kind is FractalKind.TOP:
        return candidate.high > previous.high
    return candidate.low < previous.low


def _compress_same_kind(
    fractals: Sequence[Fractal],
) -> list[tuple[int, Fractal]]:
    """Compress consecutive same-kind runs, retaining the more extreme fractal."""
    selected: list[tuple[int, Fractal]] = []
    for original_index, candidate in enumerate(fractals):
        if not selected or selected[-1][1].kind is not candidate.kind:
            selected.append((original_index, candidate))
            continue

        if _more_extreme(candidate, selected[-1][1]):
            selected[-1] = (original_index, candidate)
        # Equal extrema deliberately retain the earlier candidate.
    return selected


def _make_pen(
    start: tuple[int, Fractal],
    end: tuple[int, Fractal],
) -> Pen:
    start_index, start_fractal = start
    end_index, end_fractal = end

    if start_fractal.kind is end_fractal.kind:
        raise PenConstructionError("pen endpoints must have opposite fractal kinds")

    if end_fractal.center_index - start_fractal.center_index < MIN_CENTER_GAP:
        raise PenConstructionError("pen endpoints do not satisfy minimum center gap")

    if start_fractal.kind is FractalKind.BOTTOM:
        direction = PenDirection.UP
        start_price = start_fractal.low
        end_price = end_fractal.high
        if end_price <= start_price:
            raise PenConstructionError("UP pen must have positive price amplitude")
    else:
        direction = PenDirection.DOWN
        start_price = start_fractal.high
        end_price = end_fractal.low
        if end_price >= start_price:
            raise PenConstructionError("DOWN pen must have positive price amplitude")

    confirmed = (
        start_fractal.status is FractalStatus.CONFIRMED
        and end_fractal.status is FractalStatus.CONFIRMED
    )
    status = PenStatus.CONFIRMED if confirmed else PenStatus.PROVISIONAL

    return Pen(
        direction=direction,
        start_fractal_index=start_index,
        end_fractal_index=end_index,
        start_center_index=start_fractal.center_index,
        end_center_index=end_fractal.center_index,
        start_kind=start_fractal.kind,
        end_kind=end_fractal.kind,
        start_price=start_price,
        end_price=end_price,
        start_raw_start_index=start_fractal.center_start_raw_index,
        start_raw_end_index=start_fractal.center_end_raw_index,
        end_raw_start_index=end_fractal.center_start_raw_index,
        end_raw_end_index=end_fractal.center_end_raw_index,
        start_date=start_fractal.center_start_date,
        end_date=end_fractal.center_end_date,
        status=status,
        confirmation_index=(
            end_fractal.confirmation_index if confirmed else None
        ),
    )


def _is_valid_pair(
    start: tuple[int, Fractal],
    end: tuple[int, Fractal],
) -> bool:
    if end[1].center_index - start[1].center_index < MIN_CENTER_GAP:
        return False

    try:
        _make_pen(start, end)
    except PenConstructionError:
        return False
    return True


def build_pens(fractals: Sequence[Fractal]) -> tuple[Pen, ...]:
    """Build a continuous PEN-V1 stroke chain from an ordered fractal sequence.

    The first pen is the first valid adjacent pair after same-kind compression.
    Once a chain exists, a short/invalid opposite fractal is held as pending.
    The next same-kind fractal may replace the active endpoint; if it does, the
    preceding pen is rebuilt so adjacent pens continue to share that endpoint.
    Every call recomputes the complete chain from the supplied fractals.
    """
    source = tuple(fractals)
    _validate_fractals(source)
    if len(source) < 2:
        return ()

    candidates = _compress_same_kind(source)
    if len(candidates) < 2:
        return ()

    # Before the first pen exists there is no prior endpoint to preserve.
    # Find the first valid adjacent pair; do not bridge across an endpoint.
    first_pair_index = None
    for index in range(len(candidates) - 1):
        if _is_valid_pair(candidates[index], candidates[index + 1]):
            first_pair_index = index
            break

    if first_pair_index is None:
        return ()

    first_start = candidates[first_pair_index]
    first_end = candidates[first_pair_index + 1]
    pens: list[Pen] = [_make_pen(first_start, first_end)]
    anchor = first_end
    pending_opposite: tuple[int, Fractal] | None = None

    for candidate in candidates[first_pair_index + 2 :]:
        if candidate[1].kind is anchor[1].kind:
            # This same-kind candidate resolves the pending short/invalid
            # reversal. It can extend the active endpoint only if more extreme.
            if pending_opposite is None:
                raise PenConstructionError(
                    "unexpected same-kind candidate without a pending reversal"
                )

            if _more_extreme(candidate[1], anchor[1]):
                anchor = candidate
                previous_pen = pens[-1]
                previous_start = (
                    previous_pen.start_fractal_index,
                    source[previous_pen.start_fractal_index],
                )
                pens[-1] = _make_pen(previous_start, anchor)

            pending_opposite = None
            continue

        # Candidate is opposite to the active endpoint.
        if _is_valid_pair(anchor, candidate):
            pens.append(_make_pen(anchor, candidate))
            anchor = candidate
            pending_opposite = None
        else:
            # Keep it pending until the next same-kind candidate resolves
            # whether the active endpoint should be replaced.
            pending_opposite = candidate

    # A pending tail candidate is intentionally not emitted as a pen.
    return tuple(pens)
