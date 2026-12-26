"""Explain how the PEN-V1 chain changes as raw K-lines arrive.

Offline only: reads a saved dataset and recalculates every requested prefix.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.chan.pipeline import analyze_klines
from app.data.models import Kline


DEFAULT_INPUT = (
    Path(__file__).resolve().parents[1]
    / "results"
    / "chan_600000_2024-01-01_2026-12-25.json"
)


def _identity(pen: dict[str, Any]) -> tuple[str, str]:
    """Stable-enough display identity: direction plus the start endpoint date."""
    return str(pen["direction"]), str(pen["start_date"])


def _endpoint(pen: dict[str, Any]) -> dict[str, Any]:
    return {
        "start_date": pen["start_date"],
        "start_price": str(pen["start_price"]),
        "end_date": pen["end_date"],
        "end_price": str(pen["end_price"]),
        "status": pen["status"],
        "start_fractal_index": pen["start_fractal_index"],
        "end_fractal_index": pen["end_fractal_index"],
        "start_center_index": pen["start_center_index"],
        "end_center_index": pen["end_center_index"],
    }


def diff_pen_chains(
    previous: list[dict[str, Any]], current: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Describe changes between adjacent full-recalculation snapshots.

    Matching by (direction, start_date) lets an end-point revision remain one
    identifiable pen. A changed start date is deliberately reported as removal
    plus addition because it changes the pen's starting anchor.
    """
    old_by_id = {_identity(pen): pen for pen in previous}
    new_by_id = {_identity(pen): pen for pen in current}
    changes: list[dict[str, Any]] = []

    for pen in current:
        key = _identity(pen)
        old = old_by_id.get(key)
        if old is None:
            changes.append({
                "type": "added",
                "identity": {"direction": key[0], "start_date": key[1]},
                "after": _endpoint(pen),
            })
            continue

        fields = []
        if (
            old["start_price"] != pen["start_price"]
            or old["start_fractal_index"] != pen["start_fractal_index"]
            or old["start_center_index"] != pen["start_center_index"]
        ):
            fields.append("start_endpoint")
        if (
            old["end_date"] != pen["end_date"]
            or old["end_price"] != pen["end_price"]
            or old["end_fractal_index"] != pen["end_fractal_index"]
            or old["end_center_index"] != pen["end_center_index"]
        ):
            fields.append("end_endpoint")
        if old["status"] != pen["status"]:
            fields.append("status")

        if fields:
            changes.append({
                "type": "modified",
                "changed_fields": fields,
                "identity": {"direction": key[0], "start_date": key[1]},
                "before": _endpoint(old),
                "after": _endpoint(pen),
            })

    for pen in previous:
        key = _identity(pen)
        if key not in new_by_id:
            changes.append({
                "type": "removed",
                "identity": {"direction": key[0], "start_date": key[1]},
                "before": _endpoint(pen),
            })

    return changes


def build_prefix_report(raw_klines: list[Kline], start_prefix: int = 2) -> dict:
    if start_prefix < 1 or start_prefix > len(raw_klines):
        raise ValueError("start_prefix must be within the raw K-line sequence")

    previous_pens: list[dict[str, Any]] = []
    snapshots = []
    totals: Counter[str] = Counter()

    for prefix_size in range(1, len(raw_klines) + 1):
        result = analyze_klines(raw_klines[:prefix_size])
        current_pens = result["pens"]
        if prefix_size >= start_prefix:
            changes = diff_pen_chains(previous_pens, current_pens)
            if changes:
                counts = Counter(change["type"] for change in changes)
                totals.update(counts)
                snapshots.append({
                    "raw_count": prefix_size,
                    "as_of_date": raw_klines[prefix_size - 1].trade_date.isoformat(),
                    "pen_count": len(current_pens),
                    "change_count": len(changes),
                    "change_types": dict(counts),
                    "changes": changes,
                })
        previous_pens = current_pens

    final_result = analyze_klines(raw_klines)
    return {
        "symbol": final_result["metadata"]["symbol"],
        "adjust": final_result["metadata"]["adjust"],
        "raw_kline_count": len(raw_klines),
        "recalculation": "full_prefix_recalculation",
        "matching_rule": "direction + start_date; start-anchor changes are removal + addition",
        "total_change_events": dict(totals),
        "prefixes_with_changes": len(snapshots),
        "change_snapshots": snapshots,
        "final_pen_count": len(final_result["pens"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Report PEN-V1 chain changes over every raw K-line prefix."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--start-prefix", type=int, default=2)
    args = parser.parse_args()

    saved = json.loads(args.input.read_text(encoding="utf-8"))
    raw = [Kline.model_validate(item) for item in saved["raw_klines"]]
    report = build_prefix_report(raw, start_prefix=args.start_prefix)
    output = args.output or args.input.with_name(
        f"{args.input.stem}_pen_prefix_changes.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    most_changed = sorted(
        report["change_snapshots"],
        key=lambda item: (-item["change_count"], item["raw_count"]),
    )[:10]
    print(json.dumps({
        "input": str(args.input),
        "output": str(output),
        "symbol": report["symbol"],
        "adjust": report["adjust"],
        "raw_kline_count": report["raw_kline_count"],
        "final_pen_count": report["final_pen_count"],
        "prefixes_with_changes": report["prefixes_with_changes"],
        "total_change_events": report["total_change_events"],
        "most_changed_prefixes": [
            {
                "raw_count": item["raw_count"],
                "as_of_date": item["as_of_date"],
                "pen_count": item["pen_count"],
                "change_count": item["change_count"],
                "change_types": item["change_types"],
                "changes": item["changes"][:5],
            }
            for item in most_changed
        ],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
