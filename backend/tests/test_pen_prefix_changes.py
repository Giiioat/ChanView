from datetime import date
from decimal import Decimal

from app.chan.pipeline import analyze_klines
from app.data.models import Kline
from scripts.analyze_pen_prefix_changes import build_prefix_report, diff_pen_chains, summarize_changes


def pen(
    direction="up", start_date="2024-01-01", start_price="10",
    end_date="2024-01-05", end_price="12", status="provisional",
    start_fractal_index=0, end_fractal_index=1,
    start_center_index=2, end_center_index=6, confirmation_index=None,
):
    return {
        "direction": direction,
        "start_date": start_date,
        "start_price": start_price,
        "end_date": end_date,
        "end_price": end_price,
        "status": status,
        "start_fractal_index": start_fractal_index,
        "end_fractal_index": end_fractal_index,
        "start_center_index": start_center_index,
        "end_center_index": end_center_index,
        "confirmation_index": confirmation_index,
    }


def test_diff_reports_added_removed_and_endpoint_replacement():
    old = [pen(), pen("down", "2024-01-05", "12", "2024-01-09", "9",
                      start_fractal_index=1, end_fractal_index=2,
                      start_center_index=6, end_center_index=10)]
    new = [
        pen(end_date="2024-01-08", end_price="13", end_fractal_index=3,
             end_center_index=8),
        pen("up", "2024-01-08", "9", "2024-01-12", "14",
            start_fractal_index=3, end_fractal_index=4,
            start_center_index=8, end_center_index=12),
    ]

    changes = diff_pen_chains(old, new)
    assert [item["type"] for item in changes] == ["modified", "added", "removed"]
    assert changes[0]["changed_fields"] == ["end_endpoint"]
    assert changes[0]["before"]["end_date"] == "2024-01-05"
    assert changes[0]["after"]["end_date"] == "2024-01-08"


def test_diff_reports_confirmation_without_endpoint_change():
    old = [pen(status="provisional")]
    new = [pen(status="confirmed")]
    changes = diff_pen_chains(old, new)
    assert len(changes) == 1
    assert changes[0]["type"] == "modified"
    assert changes[0]["changed_fields"] == ["status"]


def test_diff_reports_confirmation_index_change_on_a_confirmed_pen():
    old = [pen(status="confirmed", confirmation_index=12)]
    new = [pen(status="confirmed", confirmation_index=16)]
    changes = diff_pen_chains(old, new)
    assert len(changes) == 1
    assert changes[0]["changed_fields"] == ["confirmation_index"]


def test_diff_treats_changed_start_anchor_as_removed_and_added():
    old = [pen(start_date="2024-01-01")]
    new = [pen(start_date="2024-01-02")]
    changes = diff_pen_chains(old, new)
    assert [item["type"] for item in changes] == ["added", "removed"]


def test_prefix_report_is_deterministic_and_describes_full_recalculation():
    raw = [
        Kline(
            symbol="TEST", timeframe="daily",
            trade_date=date(2024, 1, day),
            open=Decimal("10"), high=Decimal("11"),
            low=Decimal("9"), close=Decimal("10"),
            volume=Decimal("100"), amount=Decimal("1000"),
            adjust="qfq", source="test",
        )
        for day in range(1, 7)
    ]
    first = build_prefix_report(raw)
    second = build_prefix_report(raw)
    assert first == second
    assert first["recalculation"] == "full_prefix_recalculation"
    assert first["raw_kline_count"] == 6
    assert first["final_pen_count"] == len(analyze_klines(raw)["pens"])
    assert first["summary"]["endpoint_revision_count"] == 0
    assert first["summary"]["endpoint_revision_invariant_violations"] == []
    assert first["summary"]["confirmed_pen_freeze_violation_count"] == 0


def test_prefix_report_rejects_invalid_start_prefix():
    raw = [
        Kline(
            symbol="TEST", timeframe="daily",
            trade_date=date(2024, 1, 1),
            open=Decimal("10"), high=Decimal("11"),
            low=Decimal("9"), close=Decimal("10"),
            volume=Decimal("100"), amount=Decimal("1000"),
            adjust="qfq", source="test",
        )
    ]
    try:
        build_prefix_report(raw, start_prefix=2)
    except ValueError as exc:
        assert "start_prefix" in str(exc)
    else:
        raise AssertionError("expected invalid start_prefix to fail")


def test_summary_counts_endpoint_revisions_and_checks_outward_movement():
    before = pen(direction="up", end_date="2024-01-05", end_price="12", status="confirmed", end_center_index=6)
    after = pen(direction="up", end_date="2024-01-08", end_price="13", status="provisional", end_center_index=8)
    snapshots = [{"raw_count": 12, "as_of_date": "2024-01-08", "changes": [{"type": "modified", "changed_fields": ["end_endpoint", "status"], "identity": {"direction": "up", "start_date": "2024-01-01"}, "before": before, "after": after}]}]
    summary = summarize_changes(snapshots)
    assert summary["endpoint_revision_count"] == 1
    assert summary["endpoint_revision_pen_count"] == 1
    assert summary["status_transition_counts"] == {"confirmed->provisional": 1}
    assert summary["endpoint_revision_invariant_violations"] == []


def test_summary_flags_endpoint_revision_that_is_not_more_extreme():
    before = pen(direction="down", end_date="2024-01-05", end_price="9", status="confirmed", end_center_index=6)
    after = pen(direction="down", end_date="2024-01-08", end_price="9.5", status="provisional", end_center_index=8)
    snapshots = [{"raw_count": 12, "as_of_date": "2024-01-08", "changes": [{"type": "modified", "changed_fields": ["end_endpoint", "status"], "identity": {"direction": "down", "start_date": "2024-01-01"}, "before": before, "after": after}]}]
    summary = summarize_changes(snapshots)
    assert len(summary["endpoint_revision_invariant_violations"]) == 1
    violation = summary["endpoint_revision_invariant_violations"][0]
    assert violation["moved_later"] is True
    assert violation["moved_more_extreme"] is False



def test_summary_flags_modified_confirmed_pen_even_when_revision_moves_outward():
    before = pen(status="confirmed", end_date="2024-01-05", end_price="12", end_center_index=6)
    after = pen(status="confirmed", end_date="2024-01-08", end_price="13", end_center_index=8)
    snapshots = [{
        "raw_count": 13, "as_of_date": "2024-01-08",
        "changes": [{
            "type": "modified", "changed_fields": ["end_endpoint"],
            "identity": {"direction": "up", "start_date": "2024-01-01"},
            "before": before, "after": after,
        }],
    }]
    summary = summarize_changes(snapshots)
    assert summary["confirmed_pen_freeze_violation_count"] == 1
    assert summary["confirmed_pen_freeze_violations"][0]["type"] == "confirmed_pen_modified"


def test_summary_flags_removed_confirmed_pen():
    before = pen(status="confirmed")
    snapshots = [{
        "raw_count": 13, "as_of_date": "2024-01-08",
        "changes": [{
            "type": "removed",
            "identity": {"direction": "up", "start_date": "2024-01-01"},
            "before": before,
        }],
    }]
    summary = summarize_changes(snapshots)
    assert summary["confirmed_pen_freeze_violation_count"] == 1
    assert summary["confirmed_pen_freeze_violations"][0]["type"] == "confirmed_pen_removed"


def test_summary_allows_provisional_pen_to_change_or_disappear():
    before = pen(status="provisional")
    changed = pen(status="provisional", end_date="2024-01-08", end_price="13", end_center_index=8)
    snapshots = [{
        "raw_count": 13, "as_of_date": "2024-01-08",
        "changes": [
            {
                "type": "modified", "changed_fields": ["end_endpoint"],
                "identity": {"direction": "up", "start_date": "2024-01-01"},
                "before": before, "after": changed,
            },
            {
                "type": "removed",
                "identity": {"direction": "down", "start_date": "2024-01-05"},
                "before": pen(direction="down", start_date="2024-01-05", status="provisional"),
            },
        ],
    }]
    summary = summarize_changes(snapshots)
    assert summary["confirmed_pen_freeze_violation_count"] == 0
