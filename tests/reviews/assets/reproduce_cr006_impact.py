"""Independent before/after reproduction of the CR-006 impact assets.

Verifies, from a clean checkout:
  1. Pinned input data hashes (cr006-data-manifest.json; CSVs live in
     ./data/ so the ignored data_cache/ directory is NOT required).
  2. AFTER figures recomputed with the current code match
     cr006-impact-summary.json (after_* fields and segment detail).
  3. BEFORE figures recomputed on the pre-fix code snapshot
     (51d50e8, the commit before the Lesson-71 para-7 fix) match
     cr006-impact-before.json. The old snapshot is materialised with
     `git worktree` into a temp directory and run in a subprocess;
     no working-tree files are touched.

Run from the repository root:

    python3 tests/reviews/assets/reproduce_cr006_impact.py

Exit codes: 0 = all MATCH; 1 = MISMATCH; 2 = INCOMPLETE (a required
input/hash or the before-snapshot could not be obtained).
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
BEFORE_SHA = "51d50e8752d782e0e474af5ed5d0ef94331dd56f"
DATASETS = ("sample600", "daily", "30m")


def sha256_of(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_manifest() -> bool:
    manifest = json.loads((HERE / "cr006-data-manifest.json").read_text())
    ok = True
    for item in manifest["files"]:
        p = REPO / item["path"]
        actual = sha256_of(p) if p.exists() else None
        same = actual == item["sha256"]
        ok = ok and same
        print(f"DATA {item['dataset']}: sha256 match={same} ({item['path']})")
    return ok


def bars_for(label: str, code_root: Path):
    sys.path.insert(0, str(code_root))
    try:
        from chanview.data import load_csv, sample_bars
        if label == "sample600":
            return sample_bars(600)
        if label == "daily":
            return load_csv(str(HERE / "data" / "sz002466_qfq.csv"))
        return load_csv(str(HERE / "data" / "sz002466_30m_sinaraw.csv"))
    finally:
        sys.path.remove(str(code_root))


def summarize(analysis):
    return {
        "segments_detail": [
            [s.pen_start, s.pen_end, s.direction, s.confirmed, s.confirm_idx,
             round(s.start_price, 2), round(s.end_price, 2)]
            for s in analysis.segments
        ],
        "centers": len(analysis.centers),
        "higher": len(analysis.higher_centers),
        "signals": len(analysis.signals),
        "signal_kinds": dict(Counter(s.kind for s in analysis.signals)),
    }


CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from chanview.data import load_csv, sample_bars
from chanview.engine import analyze
from collections import Counter
here = sys.argv[2]
def bars(label):
    if label == "sample600":
        return sample_bars(600)
    if label == "daily":
        return load_csv(here + "/data/sz002466_qfq.csv")
    return load_csv(here + "/data/sz002466_30m_sinaraw.csv")
out = {}
for label in ("sample600", "daily", "30m"):
    a = analyze(bars(label))
    out[label] = {
        "segments": [[s.pen_start, s.pen_end, s.direction, s.confirmed, s.confirm_idx,
                      round(s.start_price, 2), round(s.end_price, 2)] for s in a.segments],
        "centers": len(a.centers),
        "higher": len(a.higher_centers),
        "signals": len(a.signals),
        "signal_kinds": dict(Counter(s.kind for s in a.signals)),
    }
print("RESULT_JSON=" + json.dumps(out))
"""


def before_figures():
    # `git archive` export (no .git/worktrees metadata, no sandbox writes
    # to .git) of the pre-fix snapshot, unpacked into a temp dir.
    git = shutil.which("git") or "/usr/bin/git"
    tmp = tempfile.mkdtemp(prefix="chanview-before-")
    try:
        export = subprocess.run([git, "-C", str(REPO), "archive", BEFORE_SHA],
                                capture_output=True, timeout=300)
        if export.returncode != 0:
            print("BEFORE: cannot export snapshot", BEFORE_SHA,
                  export.stderr.decode(errors="replace").strip()[:300])
            return None
        unpack = subprocess.run(["tar", "-xf", "-", "-C", tmp], input=export.stdout,
                                capture_output=True, timeout=300)
        if unpack.returncode != 0:
            print("BEFORE: cannot unpack snapshot:", unpack.stderr.decode(errors="replace").strip()[:300])
            return None
        r = subprocess.run([sys.executable, "-c", CHILD, tmp, str(HERE)],
                           capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            print("BEFORE: child failed:", r.stderr.strip()[-500:])
            return None
        for line in r.stdout.splitlines():
            if line.startswith("RESULT_JSON="):
                return json.loads(line[len("RESULT_JSON="):])
        print("BEFORE: no result marker in child output")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if not verify_manifest():
        print("RESULT: INCOMPLETE (pinned data hash mismatch)")
        return 2

    summary = {r["dataset"]: r for r in json.loads((HERE / "cr006-impact-summary.json").read_text())}
    before_saved = json.loads((HERE / "cr006-impact-before.json").read_text())
    ok = True

    # AFTER: current code vs saved after-assets.
    for label in DATASETS:
        from chanview.engine import analyze
        got = summarize(analyze(bars_for(label, REPO)))
        ref = summary[label]
        ref_detail = ref["after_segments_detail"]
        same = (
            got["segments_detail"] == ref_detail
            and got["centers"] == ref["after_centers"]
            and got["higher"] == ref["after_higher"]
            and got["signals"] == ref["after_signals"]
            and got["signal_kinds"] == ref["after_signal_kinds"]
        )
        ok = ok and same
        print(f"AFTER {label}: segs={len(got['segments_detail'])} centers={got['centers']} "
              f"higher={got['higher']} signals={got['signals']} match_saved_after={same}")

    # Internal consistency: summary before_* vs before-assets.
    for label in DATASETS:
        b = before_saved[label]
        ref = summary[label]
        same = (
            len(b["segments"]) == ref["before_segments"]
            and sum(1 for s in b["segments"] if s[3]) == ref["before_confirmed"]
            and b["centers"] == ref["before_centers"]
            and b["signals"] == ref["before_signals"]
            and b["signal_kinds"] == ref["before_signal_kinds"]
        )
        ok = ok and same
        print(f"ASSETS {label}: summary before_* consistent with before-assets={same}")

    # BEFORE: recompute on the pre-fix snapshot vs saved before-assets.
    before = before_figures()
    if before is None:
        print("RESULT: INCOMPLETE (before figures could not be recomputed)")
        return 2
    for label in DATASETS:
        got = before[label]
        ref = before_saved[label]
        same = got == ref
        ok = ok and same
        print(f"BEFORE {label}: segs={len(got['segments'])} centers={got['centers']} "
              f"higher={got['higher']} signals={got['signals']} match_saved_before={same}")

    print("RESULT:", "MATCH" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
