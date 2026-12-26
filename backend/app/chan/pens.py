from collections.abc import Sequence

from .models import (
    Fractal, FractalKind, FractalStatus, Pen, PenDirection, PenStatus,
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
        if fractal.left_index != fractal.center_index - 1 or fractal.right_index != fractal.center_index + 1:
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


def _make_pen(start: tuple[int, Fractal], end: tuple[int, Fractal]) -> Pen:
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
    confirmed = start_fractal.status is FractalStatus.CONFIRMED and end_fractal.status is FractalStatus.CONFIRMED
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
        status=PenStatus.CONFIRMED if confirmed else PenStatus.PROVISIONAL,
        confirmation_index=end_fractal.confirmation_index if confirmed else None,
    )


def _pair_error(start: tuple[int, Fractal], end: tuple[int, Fractal]) -> str | None:
    if end[1].center_index - start[1].center_index < MIN_CENTER_GAP:
        return "center_gap_below_minimum"
    try:
        _make_pen(start, end)
    except PenConstructionError as exc:
        return str(exc)
    return None


def analyze_pens(fractals: Sequence[Fractal]) -> tuple[tuple[Pen, ...], list[dict]]:
    """Build PEN-V2 and return an event-by-event explanation for every input fractal.

    Trace entries are events, not mutually exclusive final labels: one fractal can
    first become pending and later be resolved or superseded by the state machine.
    """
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

    if len(source) < 2:
        for i in range(len(source)):
            emit(i, "not_used", "fewer_than_two_fractals")
        return (), trace

    # Before the first pen exists, compress only the uncommitted candidate
    # tail. The first valid pair is committed immediately when its right
    # endpoint arrives; later same-kind fractals must then pass through the
    # PEN-V2 state machine and may not rewrite a confirmed endpoint.
    candidates: list[tuple[int, Fractal]] = []
    rejected_pairs: set[tuple[int, int]] = set()
    first_pair: tuple[int, int] | None = None
    chain_input_index: int | None = None

    for input_index, candidate in enumerate(source):
        if not candidates or candidates[-1][1].kind is not candidate.kind:
            candidates.append((input_index, candidate))
            emit(input_index, "kept", "new_alternating_candidate")
        else:
            previous_i, previous = candidates[-1]
            if _more_extreme(candidate, previous):
                candidates[-1] = (input_index, candidate)
                emit(previous_i, "removed_by_compression", "less_extreme_same_kind",
                     kept_fractal_index=input_index)
                emit(input_index, "kept", "more_extreme_same_kind",
                     replaced_fractal_index=previous_i)
            else:
                emit(input_index, "removed_by_compression",
                     "not_more_extreme_or_equal", kept_fractal_index=previous_i)

        # A same-kind replacement can change the validity of the final
        # pre-chain pair, so re-check the current candidate list after each
        # input. Any earlier valid pair would already have started the chain.
        for pos in range(len(candidates) - 1):
            left, right = candidates[pos], candidates[pos + 1]
            pair_id = (left[0], right[0])
            error = _pair_error(left, right)
            if error is not None:
                if pair_id not in rejected_pairs:
                    emit(left[0], "initial_pair_rejected", error,
                         paired_fractal_index=right[0],
                         center_gap=right[1].center_index-left[1].center_index)
                    rejected_pairs.add(pair_id)
                continue
            first_pair = (pos, pos + 1)
            chain_input_index = input_index
            emit(left[0], "initial_pen_start", "first_valid_adjacent_pair",
                 paired_fractal_index=right[0])
            emit(right[0], "initial_pen_end", "first_valid_adjacent_pair",
                 paired_fractal_index=left[0])
            break
        if first_pair is not None:
            break

    if first_pair is None:
        for i, _ in candidates:
            emit(i, "not_used", "no_valid_initial_adjacent_pair")
        return (), trace

    left_pos, right_pos = first_pair
    pens: list[Pen] = [_make_pen(candidates[left_pos], candidates[right_pos])]
    anchor = candidates[right_pos]
    pending: tuple[int, Fractal] | None = None

    # From this point onward, do not run same-kind compression globally.
    # Only a pending reversal can propose replacing the active anchor, and
    # only while the previous pen is still provisional.
    assert chain_input_index is not None
    for input_index in range(chain_input_index + 1, len(source)):
        candidate = (input_index, source[input_index])
        gap = candidate[1].center_index - anchor[1].center_index
        if candidate[1].kind is anchor[1].kind:
            if pending is None:
                emit(candidate[0], "not_used", "same_kind_without_pending_reversal",
                     anchor_fractal_index=anchor[0], center_gap=gap)
                continue
            previous_pen = pens[-1]
            if _more_extreme(candidate[1], anchor[1]) and previous_pen.status is PenStatus.PROVISIONAL:
                old_anchor = anchor
                anchor = candidate
                previous_start = (
                    previous_pen.start_fractal_index,
                    source[previous_pen.start_fractal_index],
                )
                pens[-1] = _make_pen(previous_start, anchor)
                emit(candidate[0], "replaced_anchor", "more_extreme_same_kind_after_pending_provisional_pen",
                     replaced_fractal_index=old_anchor[0], pending_fractal_index=pending[0],
                     center_gap=gap, previous_pen_status=previous_pen.status.value)
                emit(old_anchor[0], "anchor_replaced", "superseded_by_more_extreme_candidate",
                     replacement_fractal_index=candidate[0])
            elif _more_extreme(candidate[1], anchor[1]) and previous_pen.status is PenStatus.CONFIRMED:
                emit(candidate[0], "anchor_frozen", "confirmed_pen_endpoint_cannot_be_replaced",
                     anchor_fractal_index=anchor[0], pending_fractal_index=pending[0],
                     center_gap=gap)
            else:
                emit(candidate[0], "kept_anchor", "not_more_extreme_than_active_anchor",
                     anchor_fractal_index=anchor[0], pending_fractal_index=pending[0],
                     center_gap=gap)
            emit(pending[0], "pending_cleared", "resolved_by_next_same_kind_candidate",
                 resolver_fractal_index=candidate[0])
            pending = None
            continue

        error = _pair_error(anchor, candidate)
        if error is None:
            pens.append(_make_pen(anchor, candidate))
            emit(candidate[0], "accepted_endpoint", "valid_reversal_from_active_anchor",
                 start_fractal_index=anchor[0], center_gap=gap)
            anchor = candidate
            pending = None
        else:
            if pending is not None:
                emit(pending[0], "pending_replaced", "newer_opposite_candidate",
                     replacement_fractal_index=candidate[0])
            pending = candidate
            emit(candidate[0], "pending", error, anchor_fractal_index=anchor[0],
                 center_gap=gap)

    if pending is not None:
        emit(pending[0], "pending_unresolved", "end_of_input_before_same_kind_resolution",
             anchor_fractal_index=anchor[0],
             center_gap=pending[1].center_index-anchor[1].center_index)

    return tuple(pens), trace


def build_pens(fractals: Sequence[Fractal]) -> tuple[Pen, ...]:
    """Compatibility wrapper: return only the PEN-V2 pen chain."""
    return analyze_pens(fractals)[0]
