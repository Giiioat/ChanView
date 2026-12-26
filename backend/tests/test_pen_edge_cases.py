import json
import random
from datetime import date, timedelta
from decimal import Decimal

from app.chan.models import Fractal, FractalKind, FractalStatus, PenStatus
from app.chan.pens import MIN_CENTER_GAP, analyze_pens, build_pens


def f(center, kind, high, low, status=FractalStatus.CONFIRMED):
    return Fractal(
        kind=kind, center_index=center, left_index=center-1, right_index=center+1,
        center_start_raw_index=center*2, center_end_raw_index=center*2+1,
        center_start_date=date(2024,1,1)+timedelta(days=center*2),
        center_end_date=date(2024,1,1)+timedelta(days=center*2+1),
        high=Decimal(str(high)), low=Decimal(str(low)), status=status,
        confirmation_index=center+2 if status is FractalStatus.CONFIRMED else None,
    )


def test_initial_anchor_can_be_replaced_before_first_valid_pen():
    pens = build_pens([
        f(2, FractalKind.BOTTOM, 14, 10),
        f(6, FractalKind.BOTTOM, 12, 7),
        f(10, FractalKind.TOP, 20, 15),
    ])
    assert len(pens) == 1
    assert pens[0].start_center_index == 6


def test_gap_three_rejected_then_later_valid_reversal_accepted():
    pens, trace = analyze_pens([
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
        f(9, FractalKind.BOTTOM, 11, 7),
        f(10, FractalKind.TOP, 23, 16),
        f(14, FractalKind.BOTTOM, 18, 15),
    ])
    assert len(pens) == 2
    assert pens[0].end_center_index == 10
    assert pens[0].status is PenStatus.CONFIRMED
    assert any(e["action"] == "reversal_rejected" for e in trace)


def test_trace_json_and_randomized_chain_invariants():
    rng = random.Random(20261226)
    for _ in range(100):
        source = []
        center = 2
        kind = FractalKind.BOTTOM
        for _ in range(20):
            center += rng.choice((4, 5, 6))
            low = rng.randint(5, 20)
            high = low + rng.randint(1, 10)
            source.append(f(center, kind, high, low))
            kind = FractalKind.TOP if kind is FractalKind.BOTTOM else FractalKind.BOTTOM
        pens, trace = analyze_pens(source)
        json.dumps(trace)
        assert all(p.end_center_index - p.start_center_index >= MIN_CENTER_GAP for p in pens)
        for previous, current in zip(pens, pens[1:]):
            assert previous.end_fractal_index == current.start_fractal_index
            assert previous.direction is not current.direction
            assert previous.status is PenStatus.CONFIRMED
        if pens:
            assert pens[-1].status is PenStatus.PROVISIONAL
        assert {e["fractal_index"] for e in trace} == set(range(len(source)))


def test_confirmed_prefix_is_unchanged_when_a_valid_reverse_pen_is_appended():
    prefix = [
        f(2, FractalKind.BOTTOM, 12, 8),
        f(6, FractalKind.TOP, 20, 14),
    ]
    before = build_pens(prefix)
    assert before[-1].status is PenStatus.PROVISIONAL
    after = build_pens(prefix + [f(10, FractalKind.BOTTOM, 18, 15)])
    assert after[0].start_center_index == before[0].start_center_index
    assert after[0].end_center_index == before[0].end_center_index
    assert after[0].status is PenStatus.CONFIRMED
    assert after[0].confirmation_index == 12
