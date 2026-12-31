"""Independent recomputation of the CR-006 impact assets.

Baseline (before, Lesson-71 para-7 fix) was captured on commit 51d50e8
and stored in cr006-impact-before.json. This script recomputes ONLY the
"after" figures with the current code and compares them against
cr006-impact-summary.json. Run from the repository root:

    python3 tests/reviews/assets/reproduce_cr006_impact.py

Exit code 0 means the saved after-assets match a fresh recomputation.
Reviewer: run this on the pinned code SHA with the same data_cache
inputs; do not edit the saved JSONs while verifying.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from chanview.data import load_csv, sample_bars  # noqa: E402
from chanview.engine import analyze  # noqa: E402

HERE = Path(__file__).resolve().parent


def current_rows():
    rows = []
    for label, bars in (
        ("sample600", sample_bars(600)),
        ("daily", load_csv("data_cache/sz002466_qfq.csv")),
        ("30m", load_csv("data_cache/sz002466_30m_sinaraw.csv")),
    ):
        a = analyze(bars)
        rows.append(
            {
                "dataset": label,
                "after_segments": len(a.segments),
                "after_confirmed": sum(s.confirmed for s in a.segments),
                "after_centers": len(a.centers),
                "after_higher": len(a.higher_centers),
                "after_signals": len(a.signals),
                "after_signal_kinds": dict(Counter(s.kind for s in a.signals)),
                "after_segments_detail": [
                    [
                        s.pen_start,
                        s.pen_end,
                        s.direction,
                        s.confirmed,
                        s.confirm_idx,
                        round(s.start_price, 2),
                        round(s.end_price, 2),
                    ]
                    for s in a.segments
                ],
            }
        )
    return rows


def main():
    saved = json.loads((HERE / "cr006-impact-summary.json").read_text())
    by_label = {r["dataset"]: r for r in saved}
    ok = True
    for row in current_rows():
        ref = by_label[row["dataset"]]
        same = all(ref[k] == row[k] for k in row if k != "dataset")
        print(
            row["dataset"],
            f"segs={row['after_segments']} conf={row['after_confirmed']} "
            f"centers={row['after_centers']} higher={row['after_higher']} "
            f"signals={row['after_signals']} match_saved_after={same}",
        )
        ok = ok and same
    print("RESULT:", "MATCH" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
