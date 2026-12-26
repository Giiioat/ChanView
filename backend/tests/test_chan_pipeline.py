from datetime import date, timedelta
from decimal import Decimal

from app.chan.fractals import detect_fractals
from app.chan.models import Direction, FractalKind, PenDirection, PenStatus, NormalizedKline
from app.chan.pens import build_pens


def normalized_bar(index, high, low):
    return NormalizedKline(
        high=Decimal(str(high)),
        low=Decimal(str(low)),
        direction=Direction.UP if index < 6 else Direction.DOWN,
        start_raw_index=index,
        end_raw_index=index,
        start_date=date(2024, 1, 1) + timedelta(days=index),
        end_date=date(2024, 1, 1) + timedelta(days=index),
        raw_count=1,
    )


def test_fractal_to_pen_pipeline_confirms_only_after_reverse_pen_forms():
    bars = [
        normalized_bar(0, 15, 10),
        normalized_bar(1, 14, 9),
        normalized_bar(2, 12, 7),   # bottom A
        normalized_bar(3, 14, 9),
        normalized_bar(4, 15, 10),
        normalized_bar(5, 16, 11),
        normalized_bar(6, 20, 15),  # top C
        normalized_bar(7, 16, 11),
        normalized_bar(8, 15, 10),
        normalized_bar(9, 14, 9),
        normalized_bar(10, 12, 7),  # bottom D
        normalized_bar(11, 14, 9),
        normalized_bar(12, 15, 10), # closes D's right-hand bar
    ]

    fractals = detect_fractals(bars)
    assert [(item.kind, item.center_index) for item in fractals] == [
        (FractalKind.BOTTOM, 2),
        (FractalKind.TOP, 6),
        (FractalKind.BOTTOM, 10),
    ]
    assert all(item.status.value == "confirmed" for item in fractals)

    pens = build_pens(fractals)
    assert len(pens) == 2
    assert pens[0].direction is PenDirection.UP
    assert pens[0].status is PenStatus.CONFIRMED
    assert pens[0].start_center_index == 2
    assert pens[0].end_center_index == 6
    assert pens[0].start_price == Decimal("7")
    assert pens[0].end_price == Decimal("20")
    assert pens[1].direction is PenDirection.DOWN
    assert pens[1].status is PenStatus.PROVISIONAL
    assert pens[1].start_center_index == 6
    assert pens[1].end_center_index == 10
