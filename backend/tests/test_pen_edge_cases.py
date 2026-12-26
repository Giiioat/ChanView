import json
import random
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
from app.chan.pens import (
    MIN_CENTER_GAP,
    PenConstructionError,
    analyze_pens,
    build_pens,
)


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


def trace_actions(trace, index):
    return [event["action"] for event in trace if event["fractal_index"] == index]


@pytest.mark.parametrize("gap", [MIN_CENTER_GAP - 1, MIN_CENTER_GAP, MIN_CENTER_GAP + 1])
@pytest.mark.parametrize(
    ("first_kind", "first_high", "first_low", "second_kind", "second_high", "second_low"),
    [
        (FractalKind.BOTTOM, 12, 8, FractalKind.TOP, 20, 14),
        (FractalKind.TOP, 20, 14, FractalKind.BOTTOM, 12, 8),
    ],
)
def test_gap_boundary_in_both_directions(
    gap, first_kind, first_high, first_low, second_kind, second_high, second_low
):
    pens = build_pens([
        fractal(2, first_kind, first_high, first_low),
        fractal(2 + gap, second_kind, second_high, second_low),
    ])
    assert len(pens) == (1 if gap >= MIN_CENTER_GAP else 0)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ((FractalKind.BOTTOM, 12, 8), (FractalKind.TOP, 8, 7)),
        ((FractalKind.BOTTOM, 12, 8), (FractalKind.TOP, 8, 8)),
        # DOWN pen uses the top high and bottom low. Equal or higher lows
        # therefore produce zero or wrong-direction amplitude.
        ((FractalKind.TOP, 20, 14), (FractalKind.BOTTOM, 21, 20)),
        ((FractalKind.TOP, 20, 14), (FractalKind.BOTTOM, 22, 21)),
    ],
)
def test_zero_or_wrong_direction_amplitude_is_rejected(first, second):
    assert build_pens([
        fractal(2, *first),
        fractal(6, *second),
    ]) == ()


def test_all_invalid_initial_pairs_produce_no_pen_and_explain_rejections():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(5, FractalKind.TOP, 20, 14),
        fractal(8, FractalKind.BOTTOM, 11, 7),
    ])
    assert pens == ()
    assert any(event["action"] == "initial_pair_rejected" for event in trace)
    assert any(event["reason"] == "no_valid_initial_adjacent_pair" for event in trace)


def test_pending_is_cleared_when_same_kind_candidate_arrives_without_replacement():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 19, 13),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 6
    assert any(
        event["action"] == "kept_anchor"
        and event["reason"] == "not_more_extreme_than_active_anchor"
        for event in trace
    )
    assert any(
        event["action"] == "pending_cleared"
        and event["reason"] == "resolved_by_next_same_kind_candidate"
        for event in trace
    )


def test_pending_reversal_is_resolved_by_more_extreme_same_kind_candidate():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14, status=FractalStatus.PROVISIONAL),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 11
    assert pens[1].start_center_index == 11
    assert "replaced_anchor" in trace_actions(trace, 3)
    assert "anchor_replaced" in trace_actions(trace, 1)
    assert "pending_cleared" in trace_actions(trace, 2)


def test_provisional_start_or_end_makes_pen_provisional():
    provisional_bottom = fractal(
        2, FractalKind.BOTTOM, 12, 8, status=FractalStatus.PROVISIONAL
    )
    confirmed_top = fractal(6, FractalKind.TOP, 20, 14)
    provisional_top = fractal(
        6, FractalKind.TOP, 20, 14, status=FractalStatus.PROVISIONAL
    )
    confirmed_bottom = fractal(2, FractalKind.BOTTOM, 12, 8)

    for pair in (
        [provisional_bottom, confirmed_top],
        [confirmed_bottom, provisional_top],
    ):
        pen = build_pens(pair)[0]
        assert pen.status is PenStatus.PROVISIONAL
        assert pen.confirmation_index is None


def test_trace_is_json_serializable_and_accounts_for_every_input_fractal():
    source = [
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
        fractal(11, FractalKind.TOP, 23, 16),
        fractal(15, FractalKind.BOTTOM, 10, 6),
    ]
    pens, trace = analyze_pens(source)
    json.dumps(trace, ensure_ascii=False)
    seen = {event["fractal_index"] for event in trace}
    assert seen == set(range(len(source)))
    assert pens == build_pens(source)


def test_equal_same_kind_extreme_keeps_earlier_candidate():
    pens = build_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.TOP, 20, 13),
        fractal(10, FractalKind.BOTTOM, 12, 7),
    ])
    assert len(pens) == 1
    assert pens[0].start_center_index == 2


def test_duplicate_centers_are_rejected():
    with pytest.raises(PenConstructionError, match="strictly ordered"):
        build_pens([
            fractal(2, FractalKind.BOTTOM, 12, 8),
            fractal(2, FractalKind.TOP, 20, 14),
        ])



def test_invalid_price_amplitude_enters_pending_and_more_extreme_anchor_replaces_endpoint():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8, status=FractalStatus.PROVISIONAL),
        fractal(10, FractalKind.TOP, 7, 5),  # UP amplitude is invalid: 7 <= 8
        fractal(14, FractalKind.BOTTOM, 11, 7),  # lower low replaces old bottom
    ])

    assert len(pens) == 1
    assert pens[0].direction is PenDirection.DOWN
    assert pens[0].end_center_index == 14
    assert pens[0].end_price == Decimal("7")
    assert "pending" in trace_actions(trace, 2)
    assert "replaced_anchor" in trace_actions(trace, 3)
    assert any(
        event["fractal_index"] == 2
        and event["action"] == "pending"
        and event["reason"] == "UP pen must have positive price amplitude"
        for event in trace
    )


def test_invalid_price_pending_is_cleared_when_anchor_kind_candidate_is_not_more_extreme():
    pens, trace = analyze_pens([
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8),
        fractal(10, FractalKind.TOP, 7, 5),  # invalid UP amplitude, becomes pending
        fractal(14, FractalKind.BOTTOM, 13, 8.5),  # not a lower low
        fractal(18, FractalKind.TOP, 16, 12),  # valid UP from original bottom
    ])

    assert len(pens) == 2
    assert pens[0].direction is PenDirection.DOWN
    assert pens[0].end_center_index == 6
    assert pens[1].direction is PenDirection.UP
    assert pens[1].start_center_index == 6
    assert pens[1].end_center_index == 18
    assert "kept_anchor" in trace_actions(trace, 3)
    assert "pending_cleared" in trace_actions(trace, 2)



def test_trace_relationship_indices_and_state_transitions_are_consistent():
    source = [
        fractal(2, FractalKind.TOP, 20, 14),
        fractal(6, FractalKind.BOTTOM, 12, 8, status=FractalStatus.PROVISIONAL),
        fractal(10, FractalKind.TOP, 7, 5),
        fractal(14, FractalKind.BOTTOM, 11, 7),
        fractal(18, FractalKind.TOP, 17, 12),
    ]
    pens, trace = analyze_pens(source)

    assert len(pens) == 2
    assert {event["fractal_index"] for event in trace} == set(range(len(source)))

    relationship_fields = (
        "paired_fractal_index",
        "kept_fractal_index",
        "replaced_fractal_index",
        "replacement_fractal_index",
        "pending_fractal_index",
        "resolver_fractal_index",
        "anchor_fractal_index",
        "start_fractal_index",
    )
    for event in trace:
        index = event["fractal_index"]
        fractal_value = source[index]
        assert event["center_index"] == fractal_value.center_index
        assert event["kind"] == fractal_value.kind.value
        assert event["date"] == fractal_value.center_start_date.isoformat()
        expected_price = (
            fractal_value.high
            if fractal_value.kind is FractalKind.TOP
            else fractal_value.low
        )
        assert Decimal(event["price"]) == expected_price

        for field in relationship_fields:
            if field in event:
                related = event[field]
                assert isinstance(related, int)
                assert 0 <= related < len(source), (event, field, related)

        if "center_gap" in event and "anchor_fractal_index" in event:
            anchor_index = event["anchor_fractal_index"]
            expected_gap = abs(
                source[index].center_index - source[anchor_index].center_index
            )
            assert event["center_gap"] == expected_gap

    pending_events = [
        event for event in trace if event["action"] == "pending"
    ]
    assert len(pending_events) == 1
    assert pending_events[0]["reason"] == "UP pen must have positive price amplitude"
    pending_index = pending_events[0]["fractal_index"]

    resolution = next(
        event for event in trace
        if event["action"] == "pending_cleared"
        and event["fractal_index"] == pending_index
    )
    assert resolution["resolver_fractal_index"] == 3

    replacement = next(
        event for event in trace
        if event["action"] == "replaced_anchor"
    )
    assert replacement["replaced_fractal_index"] == 1
    assert replacement["pending_fractal_index"] == pending_index

    # The rebuilt previous pen and its successor must share the replacement.
    assert pens[0].end_fractal_index == 3
    assert pens[1].start_fractal_index == 3


def test_trace_records_unresolved_pending_only_at_the_tail():
    source = [
        fractal(2, FractalKind.BOTTOM, 12, 8),
        fractal(6, FractalKind.TOP, 20, 14),
        fractal(9, FractalKind.BOTTOM, 11, 7),
    ]
    pens, trace = analyze_pens(source)

    assert len(pens) == 1
    unresolved = [event for event in trace if event["action"] == "pending_unresolved"]
    assert len(unresolved) == 1
    assert unresolved[0]["fractal_index"] == 2
    assert unresolved[0]["anchor_fractal_index"] == 1
    assert unresolved[0]["center_gap"] == 3



def test_deterministic_generated_sequences_preserve_pen_chain_and_trace_invariants():
    rng = random.Random(20261226)

    for case_index in range(60):
        source = []
        center = 2
        kind = FractalKind.BOTTOM if case_index % 2 == 0 else FractalKind.TOP
        for _ in range(18):
            center += rng.choice((2, 3, 4, 5))
            low = rng.randint(5, 25)
            high = low + rng.randint(0, 15)
            source.append(fractal(center, kind, high, low))
            kind = (
                FractalKind.TOP
                if kind is FractalKind.BOTTOM
                else FractalKind.BOTTOM
            )

        pens, trace = analyze_pens(source)
        assert pens == build_pens(source), f"case={case_index}"
        assert {event["fractal_index"] for event in trace} == set(range(len(source)))

        # Same-kind compression makes the candidate stream strictly
        # alternating. After an invalid opposite candidate, the next
        # candidate must match the active anchor and resolve pending. Thus
        # these two defensive state-machine branches are unreachable for
        # valid compressed input under PEN-V1.
        assert not any(event["action"] == "pending_replaced" for event in trace)
        assert not any(
            event["action"] == "not_used"
            and event["reason"] == "same_kind_without_pending_reversal"
            for event in trace
        )

        for pen in pens:
            assert pen.end_fractal_index > pen.start_fractal_index
            assert pen.end_center_index - pen.start_center_index >= MIN_CENTER_GAP
            assert pen.start_kind is not pen.end_kind
            if pen.direction is PenDirection.UP:
                assert pen.start_kind is FractalKind.BOTTOM
                assert pen.end_kind is FractalKind.TOP
                assert pen.end_price > pen.start_price
            else:
                assert pen.start_kind is FractalKind.TOP
                assert pen.end_kind is FractalKind.BOTTOM
                assert pen.end_price < pen.start_price

        for previous, current in zip(pens, pens[1:]):
            assert previous.end_fractal_index == current.start_fractal_index
            assert previous.end_center_index == current.start_center_index
            assert previous.direction is not current.direction

        for event in trace:
            assert 0 <= event["fractal_index"] < len(source)
            for field in (
                "paired_fractal_index",
                "kept_fractal_index",
                "replaced_fractal_index",
                "replacement_fractal_index",
                "pending_fractal_index",
                "resolver_fractal_index",
                "anchor_fractal_index",
                "start_fractal_index",
            ):
                if field in event:
                    assert 0 <= event[field] < len(source), (
                        case_index, event, field
                    )
