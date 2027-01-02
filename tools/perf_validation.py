"""PERF-001 multi-symbol / multi-window validation harness (CR-042, expanded CR-043).

Runs the production causal backtest (`run_generic`) over several
code x period x start cells on TRACKED fixtures only, and summarises
closed round trips, expectancy, drawdown, exposure (PERF-002 contract),
return vs buy-and-hold benchmark, and blocked counts.

This is an evidence harness, not a strategy-validity claim: cells with
zero closed trades report expectancy=None, and pooled expectancy is
None when no cell closed a round trip. Windows on the same symbol
overlap (full history is the warmup, trades start at `start`), so
cells are NOT independent samples -- they are regime/window slices of
one history per symbol. Out-of-sample honesty comes from the caller
choosing starts after any tuning window; this tool records the slice
start and slip sensitivity explicitly.

Usage:
    PYTHONPATH=. python tools/perf_validation.py [--quick] [--slippage-bps 10]
    PYTHONPATH=. python tools/perf_validation.py --out results/perf_validation.json
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "tests" / "reviews" / "assets" / "data"

# (code, period, fixture, start bar index into that fixture's bar list)
DEFAULT_CELLS = [
    ("002466", "30m", "sz002466_30m_sinaraw.csv", 1000),
    ("002466", "30m", "sz002466_30m_sinaraw.csv", 3000),
    ("600000", "30m", "sh600000_30m_qfq.csv", 2500),
    ("600000", "30m", "sh600000_30m_qfq.csv", 4000),
    ("002466", "daily", "sz002466_qfq.csv", 200),
    ("600000", "daily", "sh600000_qfq.csv", 200),
    # CR-043: additional tracked symbols across boards (tencent qfq daily,
    # fetched 2027-01-02; see CR-043-response.md provenance).
    ("300750", "daily", "sz300750_qfq.csv", 200),
    ("300750", "daily", "sz300750_qfq.csv", 450),
    ("688981", "daily", "sh688981_qfq.csv", 200),
    ("000001", "daily", "sz000001_qfq.csv", 200),
    ("000001", "30m", "sz000001_30m_sinaraw.csv", 3000),
    ("600519", "daily", "sh600519_qfq.csv", 200),
    ("601398", "daily", "sh601398_qfq.csv", 200),
    ("002594", "daily", "sz002594_qfq.csv", 200),
]
QUICK_CELLS = [
    ("002466", "30m", "sz002466_30m_sinaraw.csv", 3000),
    ("600000", "daily", "sh600000_qfq.csv", 200),
]


def run_cell(code, period, bars, start_time, slippage_bps=0.0):
    """One validation cell: production run_generic -> compact summary."""
    from chanview.backtest import run_generic

    out, _warm, _a = run_generic(code=code, period=period, bars=bars,
                                  start=start_time, slippage_bps=slippage_bps)
    m = out.get("metrics", {}) or {}
    keys = ("closed_trades", "wins", "losses", "win_rate", "expectancy",
            "total_pnl", "profit_factor", "max_drawdown", "avg_holding_bars",
            "exposure_bars", "exposure_share", "open_position")
    cell = {"code": code, "period": period, "start": start_time,
            "slippage_bps": slippage_bps, "bars": len(bars),
            "num_trades": len(out.get("trades", [])),
            "return": out.get("return"),
            "bench_buyhold_return": out.get("bench_buyhold_return"),
            "blocked_count": out.get("blocked_count", 0)}
    for k in keys:
        cell[k] = m.get(k)
    return cell


def summarize(cells):
    """Pooled totals. Expectancy is pooled total_pnl / closed trades,
    None when closed==0 (never a fake 0)."""
    closed = sum(c["closed_trades"] or 0 for c in cells)
    pnl = sum(c["total_pnl"] or 0.0 for c in cells)
    return {"cells": len(cells), "total_closed_trades": closed,
            "total_pnl": pnl,
            "pooled_expectancy": (pnl / closed) if closed else None,
            "cells_with_trades": sum(1 for c in cells if c["closed_trades"]),
            "verdict": ("evidence collected" if closed >= 10 else
                        "insufficient closed round trips -- strategy "
                        "validity NOT established")}


def run_cells(cells_spec, slippage_bps=0.0, loader=None):
    from chanview.data import load_csv

    if loader is None:
        loader = load_csv
    cache = {}
    results = []
    for code, period, fixture, start_idx in cells_spec:
        if fixture not in cache:
            cache[fixture] = loader(str(ASSETS / fixture))
        bars = cache[fixture]
        start_time = bars[min(start_idx, len(bars) - 1)].time
        results.append(run_cell(code, period, bars, start_time,
                                slippage_bps=slippage_bps))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quick", action="store_true",
                    help="only the two cheapest cells")
    ap.add_argument("--slippage-bps", type=float, default=0.0)
    ap.add_argument("--out", default="results/perf_validation.json")
    args = ap.parse_args(argv)

    cells = run_cells(QUICK_CELLS if args.quick else DEFAULT_CELLS,
                      slippage_bps=args.slippage_bps)
    summary = summarize(cells)
    payload = {"slippage_bps": args.slippage_bps,
               "cells": cells, "summary": summary}
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print(f"{'code':<8}{'period':<7}{'start':<22}{'trades':>7}"
          f"{'closed':>7}{'return%':>10}{'bench%':>10}{'expectancy':>14}")
    for c in cells:
        exp = c["expectancy"]
        print(f"{c['code']:<8}{c['period']:<7}{str(c['start']):<22}"
              f"{c['num_trades']:>7}{c['closed_trades'] or 0:>7}"
              f"{(c['return'] or 0) * 100:>10.2f}"
              f"{(c['bench_buyhold_return'] or 0) * 100:>10.2f}"
              f"{('<none>' if exp is None else f'{exp:,.0f}'):>14}")
    print(json.dumps(summary, ensure_ascii=False))
    print(f"wrote {out_path}")
    return payload


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
