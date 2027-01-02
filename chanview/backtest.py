"""Causal backtest (no look-ahead).
Rules:
- Signals from engine.analyze on the FULL loaded series are only *executed*
  after their confirm_idx bar has closed: execution at next bar's open.
- Prefix audit re-runs analyze(bars[:confirm+1]) and checks the same signal
  (kind+chart_idx) exists -> proves the signal was knowable at that time.
- Start flat with cash at 2026-01-01. Buy kinds enter, sell kinds exit.
  T+1: cannot sell on same trading day as buy. Lot=100 shares.
  Order validity (user decision DEFER, CR-023, 2027-01-01; supersedes the
    CR-020 CANCELLATION proposal):
    a pending order executes at the next bar's open. If a sell's execution
    bar is still the buy day, T+1 blocks the fill and the sell order is
    DEFERRED: it stays pending and is retried at each subsequent bar open
    until it fills (including past limit-locked/suspended bars, i.e. the
    first tradable bar on/after the next trading day). A deferred sell is
    never replaced by later signals; the first sell signal stands. Other
    pending orders keep the one-shot rule: a single attempt at the
    execution bar, then expiry.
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
# NOT an unconditional buy. CR-026 (user decision 2027-01-01): the weekly
# exception is now explicit opt-in via ``weekly_pan_bottom_as_buy`` (default
# False). Only when enabled AND the signal level is ``weekly`` is a
# pan_divergence_bottom classified as a buy; on every other level (and by
# default everywhere) it stays exit/wait.
BUY_KINDS = {"buy1", "buy2", "buy3", "divergence_bottom"}
SELL_KINDS = {"sell1", "sell2", "sell3", "pan_divergence_top", "divergence_top"}
# pan_divergence_bottom: exit/wait only (if holding, treated as sell-side caution),
# unless weekly_pan_bottom_as_buy is enabled for weekly-level signals (CR-026).
PAN_BOTTOM = {"pan_divergence_bottom"}


def _pan_bottom_is_buy(level, weekly_pan_bottom_as_buy=False):
    """CR-026 predicate: weekly-level pan bottom buys only when opted in."""
    return bool(weekly_pan_bottom_as_buy) and level == "weekly"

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

def compute_metrics(trades, equity_values, cash0=1_000_000.0, bars_held=None, active_bars=None):
    """F2 + CR-039 PERF-001 metrics: drawdown, round-trip expectancy and
    distribution, exposure/holding stats when bar counts are supplied.

    Round trips pair each SELL with the preceding unmatched BUY (the
    executor is single-position). ``pnl`` is net of both legs' fees.
    ``expectancy``/``avg_pnl`` are None with zero closed trades -- a
    regression fixture with no round trip must not read as 0 expectancy.
    ``bars_held`` is the FULL execution-bar count (len of exec_bars);
    its last index (``bars_held - 1``) anchors open-position exposure
    in absolute exec_bar coordinates. ``active_bars`` (CR-044 PERF-004)
    is the ACTIVE evaluation-window bar count (executor equity bars,
    ``len(exec_bars) - start_i``) and is the exposure_share denominator;
    when omitted it falls back to ``bars_held`` for direct callers.
    ``exposure_share_full_history`` keeps the full-history ratio under
    its own name. Per-trade holding bars use exec_bar deltas.

    PERF-002 exposure contract (CR-040): ``exposure_bars`` is TOTAL
    position exposure = closed round-trip holding bars + the still-open
    final position held from its entry exec_bar to the last execution
    bar (index ``bars_held - 1``). ``avg_holding_bars`` remains
    closed-round-trip-only by definition. ``closed_exposure_bars`` /
    ``open_exposure_bars`` break the total down; open exposure is None
    (and total exposure None) when the final bar index is unknown
    (``bars_held`` not supplied) or exec_bar is missing, so an
    unmeasurable open interval is never silently counted as zero.
    Holding convention: ``exit_exec_bar - entry_exec_bar`` bars.
    """
    peak = cash0; max_dd = 0.0
    for v in equity_values:
        peak = max(peak, v)
        if peak > 0:
            max_dd = max(max_dd, (peak - v) / peak)
    pnls = []; hold_bars = []; entry = None; buys = sells = 0
    gross_loss = 0.0; gross_profit = 0.0
    for tr in trades:
        if tr["side"] == "BUY":
            buys += 1; entry = tr
        elif tr["side"] == "SELL" and entry is not None:
            sells += 1
            proceeds = tr["qty"] * tr["price"] - tr.get("fee", 0)
            cost = entry["qty"] * entry["price"] + entry.get("fee", 0)
            pnl = proceeds - cost; pnls.append(pnl)
            if pnl > 0: gross_profit += pnl
            else: gross_loss += -pnl
            if "exec_bar" in entry and "exec_bar" in tr:
                hold_bars.append(max(0, tr["exec_bar"] - entry["exec_bar"]))
            entry = None
    closed = len(pnls); wins = sum(1 for x in pnls if x > 0)
    _closed_exp = sum(hold_bars) if hold_bars else 0
    if entry is not None and "exec_bar" in entry and bars_held:
        _open_exp = max(0, (bars_held - 1) - entry["exec_bar"])
    elif entry is not None:
        _open_exp = None
    else:
        _open_exp = 0
    _denom = active_bars if active_bars is not None else bars_held
    _total_exp = (_closed_exp + _open_exp) if _open_exp is not None else None
    if _total_exp is None and entry is None and not hold_bars:
        _total_exp = None
    return {"max_drawdown": max_dd, "closed_trades": closed, "wins": wins,
            "losses": closed - wins,
            "win_rate": (wins / closed) if closed else None,
            "num_trades": len(trades), "buys": buys, "sells": sells,
            "open_position": entry is not None,
            "expectancy": (sum(pnls) / closed) if closed else None,
            "avg_pnl": (sum(pnls) / closed) if closed else None,
            "total_pnl": sum(pnls) if closed else 0.0,
            "gross_profit": gross_profit, "gross_loss": gross_loss,
            "profit_factor": (gross_profit / gross_loss) if gross_loss > 0 else None,
            "best_pnl": max(pnls) if pnls else None,
            "worst_pnl": min(pnls) if pnls else None,
            "avg_holding_bars": (sum(hold_bars) / len(hold_bars)) if hold_bars else None,
            "closed_exposure_bars": sum(hold_bars) if hold_bars else 0,
            "open_exposure_bars": _open_exp,
            "exposure_bars": _total_exp,
            "exposure_share": (_total_exp / _denom) if (_total_exp is not None and _denom) else None,
            "exposure_share_full_history": (_total_exp / bars_held) if (_total_exp is not None and bars_held) else None,
            "active_bars": _denom,
            "full_history_bars": bars_held,
            "equity_bars": bars_held}

def limit_pct_for_code(code, is_st=False, listing_trading_days=None):
    """Trading-rule table (A-share daily price limits), per CR-034/CR-035 BT-005.

    ``listing_trading_days`` is the 1-based listing-session index (first
    session after IPO == 1); ``None`` means unknown and the steady-state
    band applies -- callers must surface this assumption (run_generic
    profile records ``listing_age_assumption=unknown_assumed_mature``).
    Values <1 (or non-integer) raise ValueError rather than silently
    assuming a mature stock.

    No-limit IPO windows (current SSE/SZSE/BSE rules):
    - Main board (10% steady, ST 5%): first 5 sessions unlimited.
    - ChiNext/STAR (20% steady): first 5 sessions unlimited.
    - Beijing (30% steady): listing day 1 only unlimited.
    ST/*ST narrows only the 10% main-board band to 5%; ChiNext/STAR ST
    names keep the 20% band. Returns a fraction, or None for no limit."""
    digits = "".join(ch for ch in str(code) if ch.isdigit())[-6:]
    if listing_trading_days is not None:
        if isinstance(listing_trading_days, bool) or int(listing_trading_days) != listing_trading_days or int(listing_trading_days) < 1:
            raise ValueError(f"listing_trading_days must be a positive 1-based session index or None, got {listing_trading_days!r}")
        listing_trading_days = int(listing_trading_days)
    growth = digits.startswith(("300", "301", "688", "689"))
    beijing = (digits[:1] in ("4", "8") or digits.startswith("920")
               or digits.startswith(("43", "83", "87", "88")))
    if growth:
        board = 0.20
    elif beijing:
        board = 0.30
    else:
        board = 0.10
    if listing_trading_days is not None:
        if beijing and listing_trading_days == 1:
            return None  # BSE: no limit on listing day only
        if not beijing and listing_trading_days <= 5:
            return None  # SSE/SZSE main + ChiNext/STAR: first 5 sessions unlimited
    if is_st and board == 0.10:
        return 0.05
    return board


def resolve_limit_pct(code, limit_pct, is_st=False, listing_trading_days=None):
    """limit_pct: None -> disabled (legacy); "auto" -> board table;
    number -> explicit override. Returns fraction or None."""
    if limit_pct is None:
        return None
    if isinstance(limit_pct, str) and limit_pct.lower() == "auto":
        return limit_pct_for_code(code, is_st=is_st, listing_trading_days=listing_trading_days)
    return float(limit_pct)


def prev_trading_day_closes(bars):
    """CR-035 BT-006: for each bar, the previous TRADING DAY's last close.

    Exchange daily limits are prev-close x (1 +/- pct) where prev-close is
    the prior trading day's close, fixed for the whole day. Bars are
    assumed time-ordered; suspended/missing days simply do not appear, so
    the reference stays the last available trading day's close. The first
    day in the series has no reference (None)."""
    refs = []
    cur_day = None
    prev_day_last = None
    last_close = None
    for b in bars:
        d = b.time[:10]
        if cur_day is None:
            cur_day = d
        elif d != cur_day:
            prev_day_last = last_close
            cur_day = d
        refs.append(prev_day_last)
        last_close = b.close
    return refs


def point_in_time_factors(raw_close_by_day, adj_close_by_day):
    """CR-032 gate-2: daily adjustment factors using ONLY <=day information.

    factor[d] = adj_close[d]/raw_close[d] for days present in both series.
    Point-in-time application (apply_point_in_time_adjustment) always takes
    the last factor on/before the bar's day, so a future corporate action
    can never rewrite an earlier bar -- unlike a single full-sample qfq
    scaling. (A full-sample qfq series from a vendor embeds today's anchor;
    ratio-of-closes by day avoids that look-ahead when raw+adj pairs are
    themselves point-in-time snapshots.)"""
    fac = {}
    for d in sorted(set(raw_close_by_day) & set(adj_close_by_day)):
        raw = raw_close_by_day[d]
        if raw:
            fac[d] = adj_close_by_day[d] / raw
    return fac


def apply_point_in_time_adjustment(bars, factors_by_day):
    """Scale bars by the last known factor on/before each bar's day.
    Bars before the first known factor keep factor 1.0. Never looks ahead."""
    days = sorted(factors_by_day)

    def factor(day):
        lo = None
        for d in days:
            if d <= day:
                lo = d
            else:
                break
        return factors_by_day[lo] if lo else 1.0

    out = []
    for b in bars:
        f = factor(b.time[:10]) if len(b.time) >= 10 else 1.0
        out.append(Bar(b.index, b.time, round(b.open * f, 4), round(b.high * f, 4),
                       round(b.low * f, 4), round(b.close * f, 4), b.volume,
                       getattr(b, "closed", True)))
    return out


def _exec_price(bar, side, slippage_bps, ref_close, limit_pct, blocked):
    """F2 execution constraints. Returns adverse-slipped price or None if
    blocked (suspension / limit-locked). Appends reason to blocked list."""
    px = bar.open
    if getattr(bar, "volume", 0) == 0 and bar.open == bar.high == bar.low == bar.close:
        blocked.append({"time": bar.time, "side": side, "reason": "suspended(no volume)"})
        return None
    if limit_pct is not None and ref_close:
        if side == "buy":
            lim = round(ref_close * (1 + limit_pct), 2)
            if px >= lim - 1e-9:
                blocked.append({"time": bar.time, "side": side, "reason": f"limit_up {lim}"})
                return None
        else:
            lim = round(ref_close * (1 - limit_pct), 2)
            if px <= lim + 1e-9:
                blocked.append({"time": bar.time, "side": side, "reason": f"limit_down {lim}"})
                return None
    slip = slippage_bps / 10000.0 if slippage_bps else 0.0
    return px * (1 + slip) if side == "buy" else px * (1 - slip)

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
    sell_deferred = False  # CR-023 DEFER: a T+1-blocked sell stays pending
    for i in range(start_i, len(bars)):
        # execute pending at this bar's open
        if pending is not None:
            side, sig, _ = pending
            px = bars[i].open
            day = bars[i].time[:10]
            filled = False
            if side == "buy" and shares == 0:
                qty = int(cash / px // 100 * 100)
                if qty >= 100:
                    fee = max(5.0, qty * px * 0.00025)
                    cash -= qty * px + fee; shares = qty; buy_day = day
                    trades.append({"side":"BUY","exec_bar":i,"time":bars[i].time,"price":px,"qty":qty,"fee":round(fee,2),"signal":sig.kind,"signal_bar":sig.chart_idx,"confirm_bar":sig.confirm_idx,"reason":sig.title})
                    filled = True
            elif side == "sell" and shares > 0:
                if day != buy_day:  # T+1
                    fee = max(5.0, shares * px * 0.00025) + shares * px * 0.0005
                    cash += shares * px - fee
                    trades.append({"side":"SELL","exec_bar":i,"time":bars[i].time,"price":px,"qty":shares,"fee":round(fee,2),"signal":sig.kind,"signal_bar":sig.chart_idx,"confirm_bar":sig.confirm_idx,"reason":sig.title})
                    shares = 0; buy_day = None
                    filled = True
                else:
                    sell_deferred = True  # CR-023: DEFER, retry next bars
            if filled or side != "sell" or shares == 0:
                pending = None; sell_deferred = False
            # else: deferred sell stays pending, retried at next bar open
        # collect signals confirmed at this bar (knowable only after close -> pending for next bar)
        # CR-023: a deferred sell is never replaced by later signals.
        if pending is None and i in by_confirm:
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


def discover_causal_signals(bars, start_i, weekly_pan_bottom_as_buy=False, level=None):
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
    upgraded = set()  # CR-020 BT-001: keys whose one PAN->TREND upgrade is spent.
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
                           and i - prev_idx <= UPGRADE_WINDOW
                           and key not in upgraded)
                if not upgrade:
                    continue
                # BT-001: the single allowed upgrade is now spent; later
                # prefixes seeing the same TREND kind must not re-emit.
                # Keep prev_idx (original first-discovery) for window math.
                upgraded.add(key); seen[key] = [s.kind, prev_idx]
            else:
                seen[key] = [s.kind, i]
            if s.kind in PAN_BOTTOM:
                # spec 10.3 / CR-026: exit/wait, except weekly opt-in buy
                cat = "buy" if _pan_bottom_is_buy(level, weekly_pan_bottom_as_buy) else "wait"
            elif s.kind in BUY_KINDS: cat = "buy"
            elif s.kind in SELL_KINDS: cat = "sell"
            else: cat = s.side
            events.append({"kind":s.kind,"side":s.side,"cat":cat,"price":s.price,
                           "chart_idx":s.chart_idx,"chart_time":bars[s.chart_idx].time if s.chart_idx<len(bars) else None,
                           "discovery_idx":i,"discovery_time":bars[i].time,
                           "engine_confirm_idx":s.confirm_idx,"title":s.title,"evidence":s.evidence})
    return events

def causal_execute_events(bars, events, start="2026-01-01", cash0=1_000_000.0,
                          exec_bars=None, slippage_bps=0.0, limit_pct=None):
    """Execute causal events at next bar open on exec_bars (point-in-time raw
    prices; defaults to bars). F2: slippage_bps adverse slip, limit_pct
    blocks limit-locked / suspended executions, equity curve + metrics."""
    eb = exec_bars if exec_bars is not None else bars
    _prev_refs = prev_trading_day_closes(eb)
    start_i = next(i for i, b in enumerate(eb) if b.time >= start)
    by_disc={}
    for e in events: by_disc.setdefault(e["discovery_idx"],[]).append(e)
    cash, shares, buy_day = cash0, 0, None
    trades=[]; pending=None; blocked=[]; equity=[]
    sell_deferred=False  # CR-023 DEFER: T+1-blocked sell stays pending
    for i in range(start_i, len(eb)):
        if pending is not None:
            ev, side = pending; day=eb[i].time[:10]
            ref = _prev_refs[i]  # BT-006: prev trading-day close, fixed intraday
            px = _exec_price(eb[i], side, slippage_bps, ref, limit_pct, blocked)
            filled=False; defer=False
            if px is not None:
                if side=="buy" and shares==0:
                    qty=int(cash/px//100*100)
                    if qty>=100:
                        fee=max(5.0,qty*px*0.00025); cash-=qty*px+fee; shares=qty; buy_day=day
                        trades.append({"side":"BUY","exec_bar":i,"time":eb[i].time,"price":px,"qty":qty,"fee":round(fee,2),"signal":ev["kind"],"signal_bar":ev["chart_idx"],"confirm_bar":ev["discovery_idx"],"reason":ev["title"]})
                        filled=True
                elif side=="sell" and shares>0:
                    if day!=buy_day:
                        fee=max(5.0,shares*px*0.00025)+shares*px*0.0005; cash+=shares*px-fee
                        trades.append({"side":"SELL","exec_bar":i,"time":eb[i].time,"price":px,"qty":shares,"fee":round(fee,2),"signal":ev["kind"],"signal_bar":ev["chart_idx"],"confirm_bar":ev["discovery_idx"],"reason":ev["title"]})
                        shares=0; buy_day=None; filled=True
                    else:
                        sell_deferred=True; defer=True  # CR-023 DEFER
            elif side=="sell" and shares>0:
                # Blocked bar (limit-locked/suspended). CR-028 BT-003: a
                # blocked FIRST attempt whose bar is still the buy day is
                # T+1-blocked too -- enter DEFER (mark sell_deferred) instead
                # of expiring. A sell already deferred keeps retrying past
                # blocked bars; a fresh sell blocked on/after D+1 (not yet
                # deferred) keeps the one-shot rule.
                if sell_deferred or day==buy_day:
                    sell_deferred=True; defer=True
            if filled or not defer:
                pending=None; sell_deferred=False
            # else CR-023: deferred sell stays pending, retried next bar
        # CR-023: a deferred sell is never replaced by later signals.
        if pending is None and i in by_disc:
            cands=by_disc[i]; sells=[e for e in cands if e["cat"]=="sell"]; buys=[e for e in cands if e["cat"]=="buy"]
            pans=[e for e in cands if e["kind"] in PAN_BOTTOM and e.get("cat") != "buy"]
            if shares>0 and sells: pending=(sells[0],"sell")
            elif shares>0 and pans: pending=(pans[0],"sell")  # 10.3: exit/wait, not buy
            elif shares==0 and buys: pending=(buys[0],"buy")
        equity.append((i, eb[i].time, cash + shares * eb[i].close))
    final_value=cash+shares*eb[-1].close
    metrics = compute_metrics(trades, [v for _,_,v in equity], cash0, bars_held=len(eb), active_bars=len(eb)-start_i)
    return {"trades":trades,"final_cash":cash,"shares":shares,"final_value":final_value,"return":final_value/cash0-1,"start_i":start_i,"start_time":eb[start_i].time,
            "equity_curve": equity, "metrics": metrics, "blocked": blocked, "blocked_count": len(blocked)}

def discover_multilevel_signals(bars_by_level, start_time, profile="standard",
                                weekly_pan_bottom_as_buy=False, **_kw):
    """F1: causal multi-level events. Uses D1 executable nesting chains and
    D2 formal linkage on prefix-truncated levels. Event discovery_idx is
    expressed on the backbone (30m if present else coarsest available) bar
    axis: first backbone bar at/after executable_time (execution next bar)."""
    from .multilevel import analyze_multi
    # Full-sample chains are NOT used directly for execution timing here:
    # executable_time is when every link was knowable, so record that and
    # let executor trade next backbone bar. Prefix audit in run_generic
    # validates per-trade.
    res = analyze_multi(bars_by_level, weekly_pan_bottom_as_buy=weekly_pan_bottom_as_buy)
    backbone_lv = next((lv for lv in ("30m","5m","daily") if bars_by_level.get(lv)), list(bars_by_level)[-1])
    bb = bars_by_level[backbone_lv]
    def bb_idx_at_or_after(ts):
        for i,b in enumerate(bb):
            if b.time >= ts: return i
        return len(bb)-1
    events=[]
    formal = {(r["level"],r["kind"],r["confirm_time"]) for r in res.get("formal_linkage",[]) if r.get("formal")}
    for c in res.get("causal_nesting",[]):
        if not c.get("executable"): continue
        et=c["executable_time"]
        cat = "sell" if c["side"]=="sell" else "buy"
        events.append({"kind":c["links"][-1]["kind"],"side":c["side"],"cat":cat,"price":c["final_price"],
                       "chart_idx":bb_idx_at_or_after(c["final_time"]),"chart_time":c["final_time"],
                       "discovery_idx":bb_idx_at_or_after(et),"discovery_time":et,
                       "engine_confirm_idx":bb_idx_at_or_after(et),"title":f"因果区间套 {c['start_level']}->{c['final_level']} depth={c['depth']}",
                       "evidence":[f"executable_time={et}",f"formal_linkage见D2"]})
    if profile in ("standard","formal_only"):
        for r in res.get("formal_linkage",[]):
            if not r.get("formal"):
                continue
            if r["kind"] in PAN_BOTTOM:
                if not _pan_bottom_is_buy(r.get("level"), weekly_pan_bottom_as_buy):
                    continue
                cat = "buy"
            elif r["kind"] in BUY_KINDS:
                cat = "buy"
            elif r["kind"] in SELL_KINDS:
                cat = "sell"
            else:
                continue
            events.append({"kind":r["kind"],"side":r["side"],"cat":cat,"price":r["price"],
                           "chart_idx":bb_idx_at_or_after(r["chart_time"]),"chart_time":r["chart_time"],
                           "discovery_idx":bb_idx_at_or_after(r["confirm_time"]),"discovery_time":r["confirm_time"],
                           "engine_confirm_idx":bb_idx_at_or_after(r["confirm_time"]),"title":f"D2正式联立 {r['level']}",
                           "evidence":r.get("evidence",[])})
    # dedupe by discovery+cat+kind keeping first
    seen=set(); out=[]
    for e in sorted(events,key=lambda x:(x["discovery_idx"],x["kind"])):
        k=(e["discovery_idx"],e["cat"],e["kind"])
        if k in seen: continue
        seen.add(k); out.append(e)
    return out, res

def run_generic(code="002466", period="30m", start="2026-01-01", warmup_from=None, cash0=1_000_000.0,
                buy_kinds=None, sell_kinds=None, slippage_bps=0.0, limit_pct=None, use_cache_only=False,
                bars=None, exec_bars=None, multilevel=False, bars_by_level=None, profile="standard",
                weekly_pan_bottom_as_buy=False, is_st=False, listing_trading_days=None):
    """F1/F2 generalized causal backtest for any code/period/profile.
    Prices: analysis bars (qfq structure) drive discovery; exec_bars (raw
    point-in-time) drive fills. If exec_bars omitted they equal bars except
    002466/30m legacy adjusted path in run(). Multi-level profile trades
    D1/D2 executable/formal signals only."""
    # CR-032 gate-2: "auto" resolves via the board table; numbers pass through.
    resolved_limit_pct = resolve_limit_pct(code, limit_pct, is_st=is_st,
                                           listing_trading_days=listing_trading_days)
    global BUY_KINDS, SELL_KINDS
    orig_buy, orig_sell = set(BUY_KINDS), set(SELL_KINDS)
    if buy_kinds is not None: BUY_KINDS = set(buy_kinds)
    if sell_kinds is not None: SELL_KINDS = set(sell_kinds)
    try:
        if bars is None:
            from .sources import fetch_period, load_cached, clean_bars
            try:
                if use_cache_only: raise RuntimeError("cache only")
                bars, src = fetch_period(code, period=period, count=5000)
            except Exception:
                bars, _i = clean_bars(load_cached(code, period=period), period=period); src="cache"
        else:
            src="provided"
        if warmup_from:
            _w=[b for b in bars if b.time[:10]>=warmup_from[:10]]
            warm=[Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume,getattr(b,"closed",True)) for i,b in enumerate(_w)]
            if exec_bars is not None:
                _e=[b for b in exec_bars if b.time[:10]>=warmup_from[:10]]
                exec_bars=[Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume,getattr(b,"closed",True)) for i,b in enumerate(_e)]
        else:
            warm=[Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume,getattr(b,"closed",True)) for i,b in enumerate(bars)]
        if exec_bars is None: exec_bars=warm
        start_i=next(i for i,b in enumerate(warm) if b.time>=start)
        if multilevel and bars_by_level:
            # CR-020 BT-002: was discover_multilevel_signals(..., start, warm),
            # passing the Bar list as `profile`, silently skipping D2 events.
            # warm has no role in discovery (discovery uses bars_by_level);
            # profile is now an explicit keyword (default standard).
            events,res=discover_multilevel_signals(bars_by_level,start,profile=profile,weekly_pan_bottom_as_buy=weekly_pan_bottom_as_buy)
            # indices are on backbone axis; executor indexes exec_bars which caller keeps aligned to backbone
            exec_res=causal_execute_events(exec_bars,events,start=start,cash0=cash0,slippage_bps=slippage_bps,limit_pct=resolved_limit_pct)
            a=res["levels"].get("30m") or next(iter(res["levels"].values()))
        else:
            events=discover_causal_signals(warm,start_i,weekly_pan_bottom_as_buy=weekly_pan_bottom_as_buy,level=period)
            exec_res=causal_execute_events(exec_bars,events,start=start,cash0=cash0,slippage_bps=slippage_bps,limit_pct=resolved_limit_pct)
            a=analyze(warm)
        audit=[]
        for tr in exec_res["trades"]:
            cb=tr["confirm_bar"]; pref=analyze(warm[:cb+1]) if cb < len(warm) else a
            keys={(s.kind,s.chart_idx) for s in pref.signals}; charts={s.chart_idx for s in pref.signals}
            audit.append({"confirm_bar":cb,"time":warm[min(cb,len(warm)-1)].time if warm else None,"signal":tr["signal"],"signal_bar":tr["signal_bar"],
                          "exact_in_prefix":(tr["signal"],tr["signal_bar"]) in keys,"same_chart_in_prefix":tr["signal_bar"] in charts,"ok":tr["signal_bar"] in charts})
        si=exec_res["start_i"]; bench=exec_bars[-1].close/exec_bars[si].open-1 if exec_bars else 0
        out={"code":code,"level":period,"start":start,"warmup":warmup_from,"source":src,"multilevel":bool(multilevel),
             "multilevel_profile":profile if multilevel else None,
             "weekly_pan_bottom_as_buy":bool(weekly_pan_bottom_as_buy),
             "profile":{"buy_kinds":sorted(BUY_KINDS),"sell_kinds":sorted(SELL_KINDS),"slippage_bps":slippage_bps,"limit_pct":resolved_limit_pct,"limit_pct_requested":limit_pct,"is_st":bool(is_st),"listing_trading_days":listing_trading_days,"listing_age_assumption":("unknown_assumed_mature" if (listing_trading_days is None and isinstance(limit_pct,str) and limit_pct.lower()=="auto") else "provided_or_not_auto"),"multilevel_profile":profile if multilevel else None,"weekly_pan_bottom_as_buy":bool(weekly_pan_bottom_as_buy)},
             "bars_total_warm":len(warm),"engine_full_summary_only":{"pens":len(a.pens),"segments":len(a.segments),"centers":len(a.centers),"signals_total_full":len(a.signals)},
             "issues":a.issues,"trades":exec_res["trades"],"final_value":exec_res["final_value"],"final_cash":exec_res["final_cash"],
             "open_shares":exec_res["shares"],"return":exec_res["return"],"bench_buyhold_return":bench,
             "metrics":exec_res.get("metrics",{}),"blocked":exec_res.get("blocked",[]),"blocked_count":exec_res.get("blocked_count",0),
             "equity_curve":[[i,t,round(v,2)] for i,t,v in exec_res.get("equity_curve",[])],
             "prefix_audit":audit,"causal_events":events}
        return out,warm,a
    finally:
        BUY_KINDS, SELL_KINDS = orig_buy, orig_sell

def multilevel_backtest(code="002466", start="2026-01-01", cash0=1_000_000.0,
                        slippage_bps=0.0, limit_pct=None, profile="standard",
                        weekly_pan_bottom_as_buy=False, is_st=False,
                        listing_trading_days=None,
                        bars_by_level=None, chain_fn=None, exec_bars=None,
                        backbone=None, sources=None):
    """CR-024 (user decision, backbone-axis execution): multi-level causal
    backtest exposed to CLI/API.

    Level chain comes from ``build_level_chain_for`` (single backbone series,
    coarser levels aggregated, finer locator levels fetched separately)
    unless ``bars_by_level``/``chain_fn`` is injected. Execution axis is the
    backbone axis (30m preferred, then 5m, then daily -- the same axis
    ``discover_multilevel_signals`` anchors discovery_idx on): events fill
    at the next backbone bar open via ``causal_execute_events``. Returns
    ``(out, warm, analysis)`` like ``run_generic``, with ``out`` enriched by
    ``execution_axis``/``backbone``/``level_sources``/``levels``."""
    if bars_by_level is None:
        if chain_fn is None:
            from .sources import build_level_chain_for
            chain_fn = build_level_chain_for
        bars_by_level, sources, backbone = chain_fn(code)
    if backbone is None:
        backbone = next((lv for lv in ("30m", "5m", "daily")
                         if bars_by_level.get(lv)),
                        list(bars_by_level)[-1])
    bb = bars_by_level[backbone]
    out, warm, a = run_generic(code=code, period=backbone, start=start,
                               cash0=cash0, slippage_bps=slippage_bps,
                               limit_pct=limit_pct, bars=bb,
                               exec_bars=exec_bars if exec_bars is not None else bb,
                               multilevel=True, bars_by_level=bars_by_level,
                               profile=profile,
                               weekly_pan_bottom_as_buy=weekly_pan_bottom_as_buy,
                               is_st=is_st, listing_trading_days=listing_trading_days)
    out["execution_axis"] = backbone
    out["backbone"] = backbone
    out["level_sources"] = sources or {}
    out["levels"] = sorted(bars_by_level.keys())
    return out, warm, a


def run_and_save(path="results/backtest_generic.json", **kw):
    out,warm,a=run_generic(**kw)
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    return out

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
           "metrics": res.get("metrics",{}), "blocked": res.get("blocked",[]), "blocked_count": res.get("blocked_count",0), "prefix_audit": audit,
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
