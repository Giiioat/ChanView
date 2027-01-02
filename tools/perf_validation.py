"""PERF-001 multi-symbol / multi-window validation harness (CR-042, expanded CR-043, corrected CR-044).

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



def round_trips_from_trades(trades):
    """Pair BUY->SELL legs (single-position executor) into round trips
    with per-trip pnl (net of fees, same formula as compute_metrics).

    CR-044 PERF-003: each trip carries a stable identity key
    [buy_time, buy_signal, buy_signal_bar, buy_confirm_bar,
     sell_time, sell_signal, sell_signal_bar, sell_confirm_bar]
    (times preferred; exec_bar fallback). The same trip executed in
    overlapping windows on the same fixture bars has the same key.
    """
    trips = []; entry = None
    for tr in trades or []:
        if tr.get("side") == "BUY":
            entry = tr
        elif tr.get("side") == "SELL" and entry is not None:
            pnl = (tr["qty"] * tr["price"] - tr.get("fee", 0)
                   - entry["qty"] * entry["price"] - entry.get("fee", 0))
            def _id(x, *ks):
                for k in ks:
                    if x.get(k) is not None:
                        return x.get(k)
                return None
            key = [_id(entry, "time", "exec_bar"), entry.get("signal"),
                   entry.get("signal_bar"), entry.get("confirm_bar"),
                   _id(tr, "time", "exec_bar"), tr.get("signal"),
                   tr.get("signal_bar"), tr.get("confirm_bar")]
            trips.append({"key": key, "pnl": pnl})
            entry = None
    return trips


def dedupe_round_trips(cells):
    """Unique round trips across cells by (code, period, key).

    Returns (unique_trips, duplicates_removed). Assumes cells come from
    one slippage regime; per-cell window observations remain in the
    cell dicts themselves.
    """
    seen = {}; total = 0
    for c in cells:
        for trip in c.get("round_trips") or []:
            total += 1
            k = (c.get("code"), c.get("period"), tuple(trip.get("key") or ()))
            if k not in seen:
                seen[k] = trip
    uniq = list(seen.values())
    return uniq, total - len(uniq)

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
    cell["round_trips"] = round_trips_from_trades(out.get("trades", []))
    return cell


def summarize(cells):
    """Pooled totals (CR-044 PERF-003).

    Headline totals are UNIQUE round trips deduplicated by stable
    trade identity across overlapping cells. Per-cell sums are kept
    separately as ``window_observations`` and must not be read as
    unique trades. When cells carry no ``round_trips`` (legacy stub
    dicts), falls back to per-cell sums with
    ``unique_pooled_available=False``. Expectancy is None at zero
    closed trades (never a fake 0).
    """
    obs_closed = sum(c["closed_trades"] or 0 for c in cells)
    obs_pnl = sum(c["total_pnl"] or 0.0 for c in cells)
    uniq, dups = dedupe_round_trips(cells)
    has_trips = any("round_trips" in c for c in cells)
    if has_trips:
        closed = len(uniq); pnl = sum(t["pnl"] for t in uniq)
    else:
        closed = obs_closed; pnl = obs_pnl
    return {"cells": len(cells), "total_closed_trades": closed,
            "total_pnl": pnl,
            "pooled_expectancy": (pnl / closed) if closed else None,
            "unique_pooled_available": bool(has_trips),
            "duplicates_removed": dups if has_trips else 0,
            "window_observations": {
                "closed_trades": obs_closed, "total_pnl": obs_pnl,
                "expectancy": (obs_pnl / obs_closed) if obs_closed else None},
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
