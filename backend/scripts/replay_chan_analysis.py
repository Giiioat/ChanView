"""Replay a saved Chan analysis dataset through the current algorithms.

This is an offline regression utility: it never contacts a market-data provider.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from app.chan.pipeline import analyze_klines
from app.data.models import Kline


DEFAULT_INPUT = (
    Path(__file__).resolve().parents[1]
    / "results"
    / "chan_600000_2024-01-01_2026-12-25.json"
)


def _signature(pen: dict) -> tuple:
    return (
        pen["direction"],
        pen["start_date"],
        str(pen["start_price"]),
        pen["end_date"],
        str(pen["end_price"]),
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Re-run current Chan algorithms on a saved raw K-line dataset."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    saved = json.loads(args.input.read_text(encoding="utf-8"))
    raw_klines = [Kline.model_validate(item) for item in saved["raw_klines"]]
    result = analyze_klines(raw_klines)

    output = args.output or args.input.with_name(
        f"{args.input.stem}_replayed.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    old_pens = saved.get("pens", [])
    new_pens = result["pens"]
    old_signatures = [_signature(pen) for pen in old_pens]
    new_signatures = [_signature(pen) for pen in new_pens]
    changed_positions = sum(
        old != new for old, new in zip(old_signatures, new_signatures)
    ) + abs(len(old_signatures) - len(new_signatures))
    directions = Counter(pen["direction"] for pen in new_pens)
    shared_pairs = sum(
        previous["end_fractal_index"] == current["start_fractal_index"]
        for previous, current in zip(new_pens, new_pens[1:])
    )
    same_direction_pairs = sum(
        previous["direction"] == current["direction"]
        for previous, current in zip(new_pens, new_pens[1:])
    )
    center_gaps = [
        pen["end_center_index"] - pen["start_center_index"]
        for pen in new_pens
    ]
    provisional_count = sum(
        pen["status"] == "provisional" for pen in new_pens
    )

    print(json.dumps({
        "input": str(args.input),
        "output": str(output),
        "symbol": result["metadata"]["symbol"],
        "adjust": result["metadata"]["adjust"],
        "raw_kline_count": result["metadata"]["raw_kline_count"],
        "normalized_kline_count": result["metadata"]["normalized_kline_count"],
        "fractal_count": result["metadata"]["fractal_count"],
        "old_pen_count": len(old_pens),
        "new_pen_count": len(new_pens),
        "up_pen_count": directions.get("up", 0),
        "down_pen_count": directions.get("down", 0),
        "provisional_pen_count": provisional_count,
        "minimum_center_gap": min(center_gaps) if center_gaps else None,
        "shared_endpoint_pairs": shared_pairs,
        "expected_endpoint_pairs": max(0, len(new_pens) - 1),
        "same_direction_pairs": same_direction_pairs,
        "changed_pen_positions_vs_saved_result": changed_positions,
        "first_pen": new_pens[0] if new_pens else None,
        "last_pen": new_pens[-1] if new_pens else None,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
