"""Audit how the PEN-V2 chain changes as raw K-lines arrive.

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
        "direction": pen.get("direction"),
        "start_date": pen["start_date"],
        "start_price": str(pen["start_price"]),
        "start_kind": pen.get("start_kind"),
        "start_fractal_index": pen["start_fractal_index"],
        "start_center_index": pen["start_center_index"],
        "start_raw_start_index": pen.get("start_raw_start_index"),
        "start_raw_end_index": pen.get("start_raw_end_index"),
        "end_date": pen["end_date"],
        "end_price": str(pen["end_price"]),
        "end_kind": pen.get("end_kind"),
        "end_fractal_index": pen["end_fractal_index"],
        "end_center_index": pen["end_center_index"],
        "end_raw_start_index": pen.get("end_raw_start_index"),
        "end_raw_end_index": pen.get("end_raw_end_index"),
        "status": pen["status"],
        "confirmation_index": pen.get("confirmation_index"),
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
        start_fields = (
            "start_price", "start_kind", "start_fractal_index",
            "start_center_index", "start_raw_start_index", "start_raw_end_index",
        )
        end_fields = (
            "end_date", "end_price", "end_kind", "end_fractal_index",
            "end_center_index", "end_raw_start_index", "end_raw_end_index",
        )
        if any(old.get(field) != pen.get(field) for field in start_fields):
            fields.append("start_endpoint")
        if any(old.get(field) != pen.get(field) for field in end_fields):
            fields.append("end_endpoint")
        if old.get("direction") != pen.get("direction"):
            fields.append("direction")
        if old.get("status") != pen.get("status"):
            fields.append("status")
        if old.get("confirmation_index") != pen.get("confirmation_index"):
            fields.append("confirmation_index")
        if old.get("confirmation_index") != pen.get("confirmation_index"):
            fields.append("confirmation_index")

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


def summarize_changes(snapshots: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate prefix changes and verify endpoint revisions move outward."""
    event_counts: Counter[str] = Counter()
    changed_fields: Counter[str] = Counter()
    status_transitions: Counter[str] = Counter()
    revisions_per_pen: Counter[tuple[str, str]] = Counter()
    violations: list[dict[str, Any]] = []
    confirmed_freeze_violations: list[dict[str, Any]] = []
    endpoint_revision_count = 0
    status_only_count = 0

    for snapshot in snapshots:
        for change in snapshot["changes"]:
            change_type = change["type"]
            event_counts[change_type] += 1
            fields = change.get("changed_fields", [])
            changed_fields.update(fields)
            if change_type == "removed":
                before = change["before"]
                if before.get("status") == "confirmed":
                    confirmed_freeze_violations.append({
                        "raw_count": snapshot["raw_count"],
                        "as_of_date": snapshot["as_of_date"],
                        "type": "confirmed_pen_removed",
                        "identity": change["identity"],
                        "before": before,
                    })
                continue
            if change_type != "modified":
                continue
            before, after = change["before"], change["after"]
            if before.get("status") == "confirmed" and fields:
                confirmed_freeze_violations.append({
                    "raw_count": snapshot["raw_count"],
                    "as_of_date": snapshot["as_of_date"],
                    "type": "confirmed_pen_modified",
                    "identity": change["identity"],
                    "changed_fields": fields,
                    "before": before,
                    "after": after,
                })
            if before["status"] != after["status"]:
                transition = str(before["status"]) + "->" + str(after["status"])
                status_transitions[transition] += 1
            if fields == ["status"]:
                status_only_count += 1
            if "end_endpoint" not in fields:
                continue
            endpoint_revision_count += 1
            identity = change["identity"]
            key = (identity["direction"], identity["start_date"])
            revisions_per_pen[key] += 1
            moved_later = after["end_center_index"] > before["end_center_index"]
            if identity["direction"] == "up":
                moved_more_extreme = float(after["end_price"]) > float(before["end_price"])
            else:
                moved_more_extreme = float(after["end_price"]) < float(before["end_price"])
            if not moved_later or not moved_more_extreme:
                violations.append({
                    "raw_count": snapshot["raw_count"],
                    "as_of_date": snapshot["as_of_date"],
                    "identity": identity,
                    "moved_later": moved_later,
                    "moved_more_extreme": moved_more_extreme,
                    "before": {"end_date": before["end_date"], "end_price": before["end_price"], "end_center_index": before["end_center_index"]},
                    "after": {"end_date": after["end_date"], "end_price": after["end_price"], "end_center_index": after["end_center_index"]},
                })
    most_revised = sorted(revisions_per_pen.items(), key=lambda item: (-item[1], item[0][1], item[0][0]))[:10]
    return {
        "event_counts": dict(event_counts),
        "changed_field_counts": dict(changed_fields),
        "status_transition_counts": dict(status_transitions),
        "status_only_modifications": status_only_count,
        "endpoint_revision_count": endpoint_revision_count,
        "endpoint_revision_pen_count": len(revisions_per_pen),
        "max_endpoint_revisions_for_one_pen": max(revisions_per_pen.values(), default=0),
        "most_revised_pens": [{"direction": key[0], "start_date": key[1], "revision_count": count} for key, count in most_revised],
        "endpoint_revision_invariant_violations": violations,
        "confirmed_pen_freeze_violation_count": len(confirmed_freeze_violations),
        "confirmed_pen_freeze_violations": confirmed_freeze_violations,
    }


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
    summary = summarize_changes(snapshots)
    return {
        "symbol": final_result["metadata"]["symbol"],
        "adjust": final_result["metadata"]["adjust"],
        "raw_kline_count": len(raw_klines),
        "algorithm": "PEN-V2",
        "recalculation": "full_prefix_recalculation",
        "matching_rule": "direction + start_date; start-anchor changes are removal + addition",
        "total_change_events": dict(totals),
        "summary": summary,
        "prefixes_with_changes": len(snapshots),
        "change_snapshots": snapshots,
        "final_pen_count": len(final_result["pens"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit PEN-V2 confirmed-pen stability over every raw K-line prefix."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--start-prefix", type=int, default=2)
    parser.add_argument(
        "--fail-on-confirmed-freeze-violations", action="store_true",
        help="exit non-zero after writing the report if a prior confirmed pen changed or disappeared",
    )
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
        "confirmed_pen_freeze_violation_count": report["summary"]["confirmed_pen_freeze_violation_count"],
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
    if (
        args.fail_on_confirmed_freeze_violations
        and report["summary"]["confirmed_pen_freeze_violation_count"]
    ):
        raise SystemExit(
            "PEN-V2 confirmed-pen freeze audit failed: "
            f"{report['summary']['confirmed_pen_freeze_violation_count']} violation(s); "
            f"see {output}"
        )


if __name__ == "__main__":
    main()
