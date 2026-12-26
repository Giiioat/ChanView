from datetime import date, timedelta
from decimal import Decimal

from app.chan.models import Fractal, FractalKind, FractalStatus, PenStatus
from app.chan.pens import analyze_pens, build_pens


def make(center, kind, high, low, status=FractalStatus.CONFIRMED):
    return Fractal(
        kind=kind, center_index=center, left_index=center-1, right_index=center+1,
        center_start_raw_index=center*2, center_end_raw_index=center*2+1,
        center_start_date=date(2024,1,1)+timedelta(days=center*2),
        center_end_date=date(2024,1,1)+timedelta(days=center*2+1),
        high=Decimal(str(high)), low=Decimal(str(low)), status=status,
        confirmation_index=center+2 if status is FractalStatus.CONFIRMED else None,
    )


def test_trace_records_endpoint_extension_and_reverse_pen_confirmation():
    source = [
        make(2, FractalKind.BOTTOM, 12, 8),
        make(6, FractalKind.TOP, 20, 14),
        make(10, FractalKind.TOP, 23, 16),
        make(14, FractalKind.BOTTOM, 18, 15),
    ]
    pens, trace = analyze_pens(source)
    assert pens == build_pens(source)
    assert any(e["action"] == "endpoint_extended" and e["fractal_index"] == 2 for e in trace)
    assert any(e["action"] == "previous_pen_confirmed" and e["fractal_index"] == 3 for e in trace)
    assert pens[0].status is PenStatus.CONFIRMED
    assert pens[1].status is PenStatus.PROVISIONAL


def test_trace_records_rejected_reversal_without_ending_active_pen():
    pens, trace = analyze_pens([
        make(2, FractalKind.BOTTOM, 12, 8),
        make(6, FractalKind.TOP, 20, 14),
        make(9, FractalKind.BOTTOM, 11, 7),
    ])
    assert len(pens) == 1
    assert pens[0].status is PenStatus.PROVISIONAL
    assert any(e["action"] == "reversal_rejected" and e["reason"] == "center_gap_below_minimum" for e in trace)
