from datetime import date, timedelta
from decimal import Decimal

from app.chan.models import Fractal, FractalKind, FractalStatus
from app.chan.pens import analyze_pens, build_pens


def make(center, kind, high, low, status=FractalStatus.CONFIRMED):
    return Fractal(
        kind=kind, center_index=center, left_index=center-1, right_index=center+1,
        center_start_raw_index=center*2, center_end_raw_index=center*2+1,
        center_start_date=date(2024,1,1)+timedelta(days=center*2),
        center_end_date=date(2024,1,1)+timedelta(days=center*2+1),
        high=Decimal(str(high)), low=Decimal(str(low)),
        status=status, confirmation_index=(center+2 if status is FractalStatus.CONFIRMED else None),
    )


def test_trace_records_pending_then_anchor_replacement_and_resolution():
    fractals = [
        make(2, FractalKind.BOTTOM, 12, 8),
        make(6, FractalKind.TOP, 20, 14, FractalStatus.PROVISIONAL),
        make(9, FractalKind.BOTTOM, 11, 7),
        make(11, FractalKind.TOP, 23, 16),
        make(15, FractalKind.BOTTOM, 10, 6),
    ]
    pens, trace = analyze_pens(fractals)
    assert pens == build_pens(fractals)
    events = [(x["fractal_index"], x["action"]) for x in trace]
    assert (2, "pending") in events
    assert (3, "replaced_anchor") in events
    assert (1, "anchor_replaced") in events
    assert (2, "pending_cleared") in events
    assert (4, "accepted_endpoint") in events


def test_trace_explains_same_kind_compression_with_kept_index():
    _, trace = analyze_pens([
        make(2, FractalKind.TOP, 18, 12),
        make(6, FractalKind.TOP, 22, 15),
        make(10, FractalKind.BOTTOM, 12, 7),
    ])
    removed = [x for x in trace if x["fractal_index"] == 0 and x["action"] == "removed_by_compression"]
    assert len(removed) == 1
    assert removed[0]["kept_fractal_index"] == 1


def test_trace_marks_unresolved_tail_pending():
    _, trace = analyze_pens([
        make(2, FractalKind.BOTTOM, 12, 8),
        make(6, FractalKind.TOP, 20, 14),
        make(9, FractalKind.BOTTOM, 11, 7),
    ])
    assert any(x["action"] == "pending_unresolved" and x["fractal_index"] == 2 for x in trace)
