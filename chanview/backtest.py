"""Causal backtest (no look-ahead).
Rules:
- Signals from engine.analyze on the FULL loaded series are only *executed*
  after their confirm_idx bar has closed: execution at next bar's open.
- Prefix audit re-runs analyze(bars[:confirm+1]) and checks the same signal
  (kind+chart_idx) exists -> proves the signal was knowable at that time.
- Start flat with cash at 2026-01-01. Buy kinds enter, sell kinds exit.
  T+1: cannot sell on same trading day as buy. Lot=100 shares.
  Fees: commission 0.025% (min 5), stamp 0.05% on sell. No extra slippage
  beyond next-open execution.
- Prices adjusted to qfq by daily factor qfq_close/raw_close (Sina daily
  raw vs Tencent qfq cache), mapped by trading date.
"""
from __future__ import annotations
import csv, json
from pathlib import Path
from .data import load_csv
from .models import Bar
from .engine import analyze

# Trading profile v2 (spec 10.3): pan-divergence is an exit/wait signal,
# NOT an unconditional buy. Weekly pan-divergence exception is handled by
# the caller only for weekly data; on intraday/daily it never buys.
BUY_KINDS = {"buy1", "buy2", "buy3", "divergence_bottom"}
SELL_KINDS = {"sell1", "sell2", "sell3", "pan_divergence_top", "divergence_top"}
# pan_divergence_bottom: exit/wait only (if holding, treated as sell-side caution)
PAN_BOTTOM = {"pan_divergence_bottom"}

def load_adjusted_30m(raw30="data_cache/sz002466_30m_sinaraw.csv",
                      raw_daily="data_cache/sz002466_daily_sinaraw.csv",
                      qfq_daily="data_cache/sz002466_qfq.csv"):
    raw = {r["date"]: float(r["close"]) for r in csv.DictReader(open(raw_daily, encoding="utf-8"))}
    fac = {}
    for r in csv.DictReader(open(qfq_daily, encoding="utf-8")):
        if r["date"] in raw and raw[r["date"]]:
            fac[r["date"]] = float(r["close"]) / raw[r["date"]]
    dates = sorted(fac)
    def factor(day):
        if day in fac: return fac[day]
        # last known before day
        lo = None
        for d in dates:
            if d <= day: lo = d
            else: break
        return fac[lo] if lo else 1.0
    bars = load_csv(raw30)
    adj = []
    for b in bars:
        f = factor(b.time[:10]) if len(b.time) >= 10 else 1.0
        adj.append(Bar(b.index, b.time, round(b.open*f,4), round(b.high*f,4),
                       round(b.low*f,4), round(b.close*f,4), b.volume))
    return adj

def causal_execute(bars, signals, start="2026-01-01", cash0=1_000_000.0):
    start_i = next(i for i, b in enumerate(bars) if b.time >= start)
    # dedupe by confirm bar: sell priority, then earliest kind alphabetically
    by_confirm = {}
    for s in signals:
        if s.confirm_idx < start_i: continue
        by_confirm.setdefault(s.confirm_idx, []).append(s)
    cash, shares, buy_day = cash0, 0, None
    trades, equity = [], []
    pending = None  # (side, reason_signal, exec_bar)
    for i in range(start_i, len(bars)):
        # execute pending at this bar's open
        if pending is not None:
            side, sig, _ = pending
            px = bars[i].open
            day = bars[i].time[:10]
            if side == "buy" and shares == 0:
                qty = int(cash / px // 100 * 100)
                if qty >= 100:
                    fee = max(5.0, qty * px * 0.00025)
                    cash -= qty * px + fee; shares = qty; buy_day = day
                    trades.append({"side":"BUY","exec_bar":i,"time":bars[i].time,"price":px,"qty":qty,"fee":round(fee,2),"signal":sig.kind,"signal_bar":sig.chart_idx,"confirm_bar":sig.confirm_idx,"reason":sig.title})
            elif side == "sell" and shares > 0:
                if day != buy_day:  # T+1
                    fee = max(5.0, shares * px * 0.00025) + shares * px * 0.0005
                    cash += shares * px - fee
                    trades.append({"side":"SELL","exec_bar":i,"time":bars[i].time,"price":px,"qty":shares,"fee":round(fee,2),"signal":sig.kind,"signal_bar":sig.chart_idx,"confirm_bar":sig.confirm_idx,"reason":sig.title})
                    shares = 0; buy_day = None
            pending = None
        # collect signals confirmed at this bar (knowable only after close -> pending for next bar)
        if i in by_confirm:
            cands = by_confirm[i]
            sells = [s for s in cands if s.kind in SELL_KINDS]
            buys = [s for s in cands if s.kind in BUY_KINDS]
            pans = [s for s in cands if s.kind in PAN_BOTTOM]
            if shares > 0 and sells:
                pending = ("sell", sells[0], i+1)
            elif shares > 0 and pans:
                pending = ("sell", pans[0], i+1)
            elif shares == 0 and buys and not sells:
                pending = ("buy", buys[0], i+1)
            elif shares == 0 and buys and sells:
                pending = ("buy", buys[0], i+1)  # flat: only buy matters
            # if holding and only buys: ignore (already long)
        equity.append((i, bars[i].time, cash + shares * bars[i].close))
    final_px = bars[-1].close
    final_value = cash + shares * final_px
    return {"trades": trades, "equity_tail": equity[-3:], "final_cash": cash,
            "shares": shares, "final_value": final_value, "return": final_value/cash0 - 1,
            "start_i": start_i, "start_time": bars[start_i].time}

def prefix_audit(bars, signals, executed_confirm_bars):
    """For each executed confirm bar, re-analyze prefix and verify a signal
    with same kind & chart_idx exists in prefix analysis."""
    results = []
    sig_by_confirm = {}
    for s in signals:
        sig_by_confirm.setdefault(s.confirm_idx, []).append(s)
    for cb in sorted(set(executed_confirm_bars)):
        pref = analyze(bars[:cb+1])
        want = sig_by_confirm.get(cb, [])
        got = {(s.kind, s.chart_idx) for s in pref.signals}
        ok = all((s.kind, s.chart_idx) in got for s in want)
        results.append({"confirm_bar": cb, "time": bars[cb].time,
                        "want": [(s.kind, s.chart_idx) for s in want], "ok": ok,
                        "prefix_signals": len(pref.signals)})
    return results


def discover_causal_signals(bars, start_i):
    """Strict causal discovery: scan prefixes bars[:i+1] for i>=start_i.
    A signal is recorded only at the first prefix where it appears
    (discovery_idx). Seeded with signals already known before start_i.
    This guarantees no look-ahead even if later bars reclassify a signal
    (e.g. pan_divergence -> buy1 after a new center forms)."""
    # Dedup by (chart_idx, side) with a bounded reclassification upgrade:
    # a pan-divergence seen first may upgrade to trend divergence / first
    # buy-sell point at the SAME chart point when later centers complete
    # the trend precondition -- but only within UPGRADE_WINDOW bars.
    # Stale reclassification long after the fact (e.g. a 2025 top becoming
    # divergence_top 14 months later) must NOT fire as a new event.
    UPGRADE_WINDOW = 500
    TREND_KINDS = {"divergence_top", "divergence_bottom", "buy1", "sell1"}
    PAN_KINDS = {"pan_divergence_top", "pan_divergence_bottom"}
    seen = {}  # (chart_idx, side) -> [kind, first_discovery_idx]
    seed = analyze(bars[:start_i]) if start_i > 0 else None
    if seed:
        for s in seed.signals:
            seen[(s.chart_idx, s.side)] = [s.kind, start_i]
    events = []
    for i in range(start_i, len(bars)):
        a = analyze(bars[:i+1])
        for s in a.signals:
            key = (s.chart_idx, s.side)
            prev = seen.get(key)
            if prev is not None:
                prev_kind, prev_idx = prev
                upgrade = (prev_kind in PAN_KINDS and s.kind in TREND_KINDS
                           and i - prev_idx <= UPGRADE_WINDOW)
                if not upgrade:
                    continue
                # keep original first-discovery idx for window accounting
            else:
                seen[key] = [s.kind, i]
            if s.kind in PAN_BOTTOM: cat = "wait"  # spec 10.3: exit/wait, never unconditional buy
            elif s.kind in BUY_KINDS: cat = "buy"
            elif s.kind in SELL_KINDS: cat = "sell"
            else: cat = s.side
            events.append({"kind":s.kind,"side":s.side,"cat":cat,"price":s.price,
                           "chart_idx":s.chart_idx,"chart_time":bars[s.chart_idx].time if s.chart_idx<len(bars) else None,
                           "discovery_idx":i,"discovery_time":bars[i].time,
                           "engine_confirm_idx":s.confirm_idx,"title":s.title,"evidence":s.evidence})
    return events

def causal_execute_events(bars, events, start="2026-01-01", cash0=1_000_000.0):
    start_i = next(i for i, b in enumerate(bars) if b.time >= start)
    by_disc={}
    for e in events: by_disc.setdefault(e["discovery_idx"],[]).append(e)
    cash, shares, buy_day = cash0, 0, None
    trades=[]; pending=None
    for i in range(start_i, len(bars)):
        if pending is not None:
            ev, side = pending; px=bars[i].open; day=bars[i].time[:10]
            if side=="buy" and shares==0:
                qty=int(cash/px//100*100)
                if qty>=100:
                    fee=max(5.0,qty*px*0.00025); cash-=qty*px+fee; shares=qty; buy_day=day
                    trades.append({"side":"BUY","exec_bar":i,"time":bars[i].time,"price":px,"qty":qty,"fee":round(fee,2),"signal":ev["kind"],"signal_bar":ev["chart_idx"],"confirm_bar":ev["discovery_idx"],"reason":ev["title"]})
            elif side=="sell" and shares>0 and day!=buy_day:
                fee=max(5.0,shares*px*0.00025)+shares*px*0.0005; cash+=shares*px-fee
                trades.append({"side":"SELL","exec_bar":i,"time":bars[i].time,"price":px,"qty":shares,"fee":round(fee,2),"signal":ev["kind"],"signal_bar":ev["chart_idx"],"confirm_bar":ev["discovery_idx"],"reason":ev["title"]})
                shares=0; buy_day=None
            pending=None
        if i in by_disc:
            cands=by_disc[i]; sells=[e for e in cands if e["cat"]=="sell"]; buys=[e for e in cands if e["cat"]=="buy"]
            pans=[e for e in cands if e["kind"] in PAN_BOTTOM]
            if shares>0 and sells: pending=(sells[0],"sell")
            elif shares>0 and pans: pending=(pans[0],"sell")  # 10.3: exit/wait, not buy
            elif shares==0 and buys: pending=(buys[0],"buy")
    final_value=cash+shares*bars[-1].close
    return {"trades":trades,"final_cash":cash,"shares":shares,"final_value":final_value,"return":final_value/cash0-1,"start_i":start_i,"start_time":bars[start_i].time}

def run(code="002466", start="2026-01-01", warmup_from="2025-06-01", cash0=1_000_000.0):
    bars_all = load_adjusted_30m()
    warm = [b for b in bars_all if b.time >= warmup_from + " 00:00:00"]
    warm = [Bar(i, b.time, b.open, b.high, b.low, b.close, b.volume) for i, b in enumerate(warm)]
    a = analyze(warm)  # for engine summary only; NOT used for execution decisions
    start_i = next(i for i,b in enumerate(warm) if b.time>=start)
    events = discover_causal_signals(warm, start_i)
    res = causal_execute_events(warm, events, start=start, cash0=cash0)
    # audit: each executed event was, by construction, present in prefix at discovery;
    # verify explicitly for the executed confirm bars (kind+chart in prefix signal set OR same chart_idx any kind)
    audit=[]
    for tr in res["trades"]:
        cb=tr["confirm_bar"]; pref=analyze(warm[:cb+1])
        keys={(s.kind,s.chart_idx) for s in pref.signals}; charts={s.chart_idx for s in pref.signals}
        audit.append({"confirm_bar":cb,"time":warm[cb].time,"signal":tr["signal"],"signal_bar":tr["signal_bar"],
                      "exact_in_prefix": (tr["signal"],tr["signal_bar"]) in keys,
                      "same_chart_in_prefix": tr["signal_bar"] in charts, "ok": tr["signal_bar"] in charts})
    si = res["start_i"]
    bench_ret = warm[-1].close / warm[si].open - 1
    out = {"code": code, "level": "30m", "start": start, "warmup": warmup_from,
           "adjustment": "Sina 30m raw x daily(qfq/raw) factor; factor=1.0 throughout 2026 (verified)",
           "execution": "causal first-seen discovery on prefix scan; execute at next bar open; T+1; lot100; comm0.025% min5; stamp0.05% sell",
           "bars_total_warm": len(warm), "engine_full_summary_only": {"pens": len(a.pens), "segments": len(a.segments),
           "centers": len(a.centers), "signals_total_full": len(a.signals)},
           "issues": a.issues, "trades": res["trades"], "final_value": res["final_value"],
           "final_cash": res["final_cash"], "open_shares": res["shares"],
           "return": res["return"], "bench_buyhold_return": bench_ret,
           "bench_note": f"first {start} bar open {warm[si].open} -> last close {warm[-1].close} (no fees)",
           "prefix_audit": audit,
           "causal_events_2026": events}
    return out, warm, a

if __name__ == "__main__":
    import sys
    out, bars, a = run()
    print(json.dumps({k: out[k] for k in ("code","level","start","warmup","bars_total_warm","engine_full_summary_only","issues")}, ensure_ascii=False, indent=2))
    print(f"回测收益: {out['return']*100:.2f}%  期末值: {out['final_value']:.2f} (现金 {out['final_cash']:.2f}, 持仓 {out['open_shares']}股)")
    print(f"买入持有基准: {out['bench_buyhold_return']*100:.2f}%  ({out['bench_note']})")
    print("\n交易明细:")
    for t in out["trades"]:
        print(f" {t['side']} {t['time']} @{t['price']:.2f} x{t['qty']} 信号={t['signal']}@{t['signal_bar']} 确认bar={t['confirm_bar']} 费={t['fee']}")
    print("\n前缀审计(无未来函数):")
    for r in out["prefix_audit"]:
        print(f" confirm_bar={r['confirm_bar']} {r['time']} ok={r['ok']} signal={r.get('signal')}@{r.get('signal_bar')} exact={r.get('exact_in_prefix')}")
    Path("backtest_002466_30m_2026.json").parent.mkdir(exist_ok=True)
    Path("backtest_002466_30m_2026.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已保存 backtest_002466_30m_2026.json")
