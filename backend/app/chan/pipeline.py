"""End-to-end Chan analysis pipeline for a single ordered K-line series."""
from collections.abc import Sequence

from app.data.models import Kline
from .fractals import detect_fractals
from .klines import normalize_klines
from .pens import build_pens


def analyze_klines(klines: Sequence[Kline]) -> dict:
    """Run KLINE-V1 -> FRACTAL-V1 -> PEN-V1 and return JSON-ready output.

    The function is deterministic and has no network or storage side effects.
    """
    raw = tuple(klines)
    normalized = normalize_klines(raw)
    fractals = detect_fractals(normalized.bars)
    pens = build_pens(fractals)
    sources = sorted({item.source for item in raw})
    return {
        "schema_version": "chan-analysis-v1",
        "algorithm_specs": {
            "klines": "KLINE-V1",
            "fractals": "FRACTAL-V1",
            "pens": "PEN-V1",
        },
        "metadata": {
            "symbol": raw[0].symbol if raw else None,
            "timeframe": raw[0].timeframe if raw else None,
            "adjust": raw[0].adjust if raw else None,
            "start_date": raw[0].trade_date.isoformat() if raw else None,
            "end_date": raw[-1].trade_date.isoformat() if raw else None,
            "sources": sources,
            "raw_kline_count": len(raw),
            "normalized_kline_count": len(normalized.bars),
            "fractal_count": len(fractals),
            "pen_count": len(pens),
            "direction_initialized": normalized.direction_initialized,
            "initial_direction": (
                normalized.initial_direction.value
                if normalized.initial_direction is not None else None
            ),
        },
        "raw_klines": [item.model_dump(mode="json") for item in raw],
        "normalized_klines": [
            item.model_dump(mode="json") for item in normalized.bars
        ],
        "fractals": [item.model_dump(mode="json") for item in fractals],
        "pens": [item.model_dump(mode="json") for item in pens],
    }
