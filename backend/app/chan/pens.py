from collections.abc import Sequence

from .models import Fractal, FractalKind, FractalStatus, Pen, PenDirection, PenStatus


class PenConstructionError(ValueError):
    """Raised when the fractal sequence cannot be used to construct pens."""


# Each fractal occupies three normalized bars. One independent bar between
# the two groups means their center indices differ by at least four.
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


def _make_pen(
    start: tuple[int, Fractal],
    end: tuple[int, Fractal],
    *,
    status: PenStatus = PenStatus.PROVISIONAL,
    confirmation_index: int | None = None,
) -> Pen:
    start_index, start_fractal = start
    end_index, end_fractal = end
    if start_fractal.kind is end_fractal.kind:
        raise PenConstructionError("pen endpoints must have opposite fractal kinds")
    if end_fractal.center_index - start_fractal.center_index < MIN_CENTER_GAP:
        raise PenConstructionError("pen endpoints do not satisfy minimum center gap")

    if start_fractal.kind is FractalKind.BOTTOM:
        direction = PenDirection.UP
        start_price, end_price = start_fractal.low, end_fractal.high
        if end_price <= start_price:
            raise PenConstructionError("UP pen must have positive price amplitude")
    else:
        direction = PenDirection.DOWN
        start_price, end_price = start_fractal.high, end_fractal.low
        if end_price >= start_price:
            raise PenConstructionError("DOWN pen must have positive price amplitude")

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
        confirmation_index=confirmation_index,
    )


def _pair_error(
    start: tuple[int, Fractal], end: tuple[int, Fractal]
) -> str | None:
    if end[1].center_index - start[1].center_index < MIN_CENTER_GAP:
        return "center_gap_below_minimum"
    try:
        _make_pen(start, end)
    except PenConstructionError as exc:
        return str(exc)
    return None


def analyze_pens(fractals: Sequence[Fractal]) -> tuple[tuple[Pen, ...], list[dict]]:
    """Build pens by extending the active extreme until a valid reverse pen forms."""
    source = tuple(fractals)
    _validate_fractals(source)
    trace: list[dict] = []

    def emit(index: int, action: str, reason: str, **details) -> None:
        f = source[index]
        trace.append({
            "fractal_index": index,
            "center_index": f.center_index,
            "kind": f.kind.value,
            "date": f.center_start_date.isoformat(),
            "price": str(f.high if f.kind is FractalKind.TOP else f.low),
            "action": action,
            "reason": reason,
            **details,
        })

    if not source:
        return (), trace

    anchor: tuple[int, Fractal] = (0, source[0])
    active_start: tuple[int, Fractal] | None = None
    pens: list[Pen] = []
    emit(0, "anchor_started", "first_fractal")

    for input_index in range(1, len(source)):
        candidate = (input_index, source[input_index])
        gap = candidate[1].center_index - anchor[1].center_index

        if candidate[1].kind is anchor[1].kind:
            if _more_extreme(candidate[1], anchor[1]):
                old_anchor = anchor
                anchor = candidate
                if active_start is None:
                    emit(
                        input_index, "anchor_updated",
                        "more_extreme_initial_start_candidate",
                        previous_anchor_fractal_index=old_anchor[0],
                    )
                else:
                    pens[-1] = _make_pen(active_start, anchor)
                    emit(
                        input_index, "endpoint_extended",
                        "more_extreme_same_kind_fractal",
                        previous_endpoint_fractal_index=old_anchor[0],
                        active_start_fractal_index=active_start[0],
                    )
            else:
                emit(
                    input_index, "same_kind_ignored",
                    "not_more_extreme_or_equal",
                    anchor_fractal_index=anchor[0],
                )
            continue

        error = _pair_error(anchor, candidate)
        if error is not None:
            emit(
                input_index, "reversal_rejected", error,
                anchor_fractal_index=anchor[0],
                center_gap=gap,
            )
            continue

        if active_start is None:
            active_start = anchor
            pens.append(_make_pen(active_start, candidate))
            emit(
                input_index, "first_pen_started", "valid_opposite_fractal_pair",
                start_fractal_index=active_start[0],
                center_gap=gap,
            )
        else:
            previous_pen = pens[-1]
            previous_start = source[previous_pen.start_fractal_index]
            previous_end = source[previous_pen.end_fractal_index]
            if (
                previous_start.status is FractalStatus.CONFIRMED
                and previous_end.status is FractalStatus.CONFIRMED
                and candidate[1].status is FractalStatus.CONFIRMED
            ):
                pens[-1] = _make_pen(
                    active_start,
                    anchor,
                    status=PenStatus.CONFIRMED,
                    confirmation_index=candidate[1].confirmation_index,
                )
                emit(
                    input_index, "previous_pen_confirmed",
                    "valid_opposite_pen_formed",
                    confirmed_pen_start_fractal_index=active_start[0],
                    confirmed_pen_end_fractal_index=anchor[0],
                    confirmation_index=candidate[1].confirmation_index,
                )
            else:
                emit(
                    input_index, "previous_pen_still_provisional",
                    "opposite_pair_not_fractally_confirmed",
                    active_start_fractal_index=active_start[0],
                    active_end_fractal_index=anchor[0],
                )

            active_start = anchor
            pens.append(_make_pen(active_start, candidate))
            emit(
                input_index, "next_pen_started", "valid_opposite_fractal_pair",
                start_fractal_index=active_start[0],
                center_gap=gap,
            )

        anchor = candidate

    # The latest leg has no valid opposite successor and therefore stays provisional.
    return tuple(pens), trace


def build_pens(fractals: Sequence[Fractal]) -> tuple[Pen, ...]:
    """Compatibility wrapper returning only the PEN-V2 pen chain."""
    return analyze_pens(fractals)[0]
