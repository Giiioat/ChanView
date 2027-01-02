"""Multi-level engine (chan108.v2, spec section 10).

Level chain (fixed order, fine -> coarse):
    1m -> 5m -> 30m -> daily -> weekly
4-hour K-bars are deliberately NOT a level: an A-share trading day is
exactly 240 minutes, so a 4h bar is identical to the daily bar.

Two v2 constructions on top of the single-chart v1 engine:

1) 区间套 (nesting, lessons 27/61): for a divergence on level L whose
   "divergence segment" is the C segment (signal.seg_index), look inside
   that segment's time span on the next finer level for a same-side
   divergence; recurse while found. The chain records each level's
   candidate segment, price extreme and times. The final (finest) link
   localizes the turning point. Entry-level links are computed on the
   full series for display; links also carry confirm times, and causal
   consumers must only use a link at/after its confirm time.

2) 级别联立 (level linkage): a buy/sell point on a finer level is
   "linked" when it agrees with the posture of every coarser level at
   its confirm time:
   - buy at level L: no coarser level has an active top divergence
     (divergence_top/sell1) whose confirm time is <= the fine signal's
     confirm time and > the previous fine signal time window... in
     practice: the latest coarser signal knowable at confirm time
     (confirm_idx mapped by time) must not be a sell-side divergence.
   - sell mirrored.
   A signal with no coarser contradiction is reported as `linked`
   with evidence; contradicted signals are reported with
   `linked=False` and the contradicting coarser signal as evidence.
"""
from __future__ import annotations
from dataclasses import dataclass, field

LEVELS = ("1m", "5m", "30m", "daily", "weekly")
_LEVEL_IDX = {lv: i for i, lv in enumerate(LEVELS)}

def level_index(level):
    return _LEVEL_IDX[level]

def finer_level(level):
    i = _LEVEL_IDX[level]
    return LEVELS[i-1] if i > 0 else None

def coarser_levels(level):
    return LEVELS[_LEVEL_IDX[level]+1:]

def _time_of(bars, idx):
    if idx is None or idx < 0 or idx >= len(bars):
        return None
    return bars[idx].time

def _seg_span_times(bars, seg):
    return (_time_of(bars, seg.start_chart_idx), _time_of(bars, seg.end_chart_idx))

def _find_signal_in_span(analysis, start_time, end_time, side):
    """First same-side divergence-ish signal whose chart time lies in span."""
    bars = analysis.bars
    for s in analysis.signals:
        if s.side != side:
            continue
        if not ("divergence" in s.kind or s.kind in ("buy1", "sell1", "buy2", "sell2")):
            continue
        t = _time_of(bars, s.chart_idx)
        if t is None:
            continue
        if start_time <= t <= end_time:
            return s
    return None

def _find_causal_signal_in_span(analysis, start_time, end_time, side, parent_extreme_price, parent_direction):
    """D1 exclusion (lessons 27/61): inside the parent C span, only the
    same-side divergence that (a) is charted inside the span, (b) remains
    the extreme of the span so far, and (c) does not break beyond the
    parent segment extreme can continue the nesting. A finer segment that
    makes a NEW extreme beyond the parent extreme before its own
    divergence confirms invalidates (excludes) that candidate."""
    bars = analysis.bars
    cands = []
    for s in analysis.signals:
        if s.side != side:
            continue
        if not ("divergence" in s.kind or s.kind in ("buy1", "sell1")):
            continue
        tt = _time_of(bars, s.chart_idx)
        if tt is None or not (start_time <= tt <= end_time):
            continue
        cands.append(s)
    if not cands:
        return None
    # extreme of span must be the candidate itself (turning point localization)
    if parent_direction == "up":
        best_price = max(s.price for s in cands)
        if parent_extreme_price is not None and best_price > parent_extreme_price:
            return None  # new extreme beyond parent -> excluded
        pool = [s for s in cands if s.price == best_price]
    else:
        best_price = min(s.price for s in cands)
        if parent_extreme_price is not None and best_price < parent_extreme_price:
            return None
        pool = [s for s in cands if s.price == best_price]
    pool.sort(key=lambda s: _time_of(bars, s.confirm_idx) or "")
    cand = pool[0]
    # CR-020 NEST-001 invalidation window (spec §11.5): a candidate is
    # falsified only by facts KNOWABLE no later than the candidate's own
    # confirmation, inside the parent span:
    #  (a) a finer confirmed segment (no same-side signal required) whose
    #      span overlaps the parent span and whose high/low strictly breaks
    #      beyond the parent extreme, confirmed by candidate-confirm time;
    #  (b) a new center / higher center fully formed strictly before the
    #      candidate segment and knowable by candidate-confirm time, with
    #      all constituent segments inside the parent span.
    # Facts knowable only after the candidate confirms cannot retroactively
    # falsify it (they belong to later links / later decisions).
    cand_confirm_t = _time_of(bars, cand.confirm_idx)
    if parent_extreme_price is not None and cand_confirm_t is not None:
        segs = getattr(analysis, "segments", []) or []
        # CR-021 Gap A: boundary-straddling segments must not import an
        # extreme attained outside the parent span. Segment stores only
        # whole-segment peak/trough, so recompute in-span extreme from
        # in-span bars + in-span pen endpoints for partial overlaps.
        _pidx = [k for k, b in enumerate(bars) if start_time <= b.time <= end_time]
        _plo = _pidx[0] if _pidx else None
        _phi = _pidx[-1] if _pidx else None
        _pens = getattr(analysis, "pens", []) or []
        for seg in segs:
            if not getattr(seg, "confirmed", True):
                continue
            st_t = _time_of(bars, seg.start_chart_idx); en_t = _time_of(bars, seg.end_chart_idx)
            if st_t is None or en_t is None or en_t < start_time or st_t > end_time:
                continue
            seg_conf_t = _time_of(bars, seg.confirm_idx)
            if seg_conf_t is None or seg_conf_t > cand_confirm_t:
                continue
            if st_t >= start_time and en_t <= end_time:
                _shi, _slo = seg.high, seg.low
            else:
                if _plo is None:
                    continue
                _lk = max(seg.start_chart_idx, _plo); _hk = min(seg.end_chart_idx, _phi)
                _hs = [bars[k].high for k in range(_lk, _hk + 1)]
                _ls = [bars[k].low for k in range(_lk, _hk + 1)]
                for _pen in _pens[seg.pen_start:seg.pen_end + 1]:
                    if _plo <= _pen.start_chart_idx <= _phi:
                        _hs.append(_pen.start_price); _ls.append(_pen.start_price)
                    if _plo <= _pen.end_chart_idx <= _phi:
                        _hs.append(_pen.end_price); _ls.append(_pen.end_price)
                if not _hs:
                    continue
                _shi, _slo = max(_hs), min(_ls)
            if parent_direction == "up" and _shi > parent_extreme_price:
                return None
            if parent_direction == "down" and _slo < parent_extreme_price:
                return None
        cand_seg = cand.seg_index if cand.seg_index is not None else len(segs)
        for centers in (getattr(analysis, "centers", []) or [],
                        getattr(analysis, "higher_centers", []) or []):
            for c in centers:
                # CR-021 Gap B: governance is confirm-time based, not index
                # based. A center (incl. extension ending at/after cand_seg)
                # falsifies only if ALL constituent segments lie inside the
                # parent span AND its last segment was knowable by
                # cand_confirm_t; otherwise it cannot retroactively falsify.
                if c.seg_end >= len(segs) or c.seg_start < 0:
                    continue
                s0, s1 = segs[c.seg_start], segs[c.seg_end]
                ct0 = _time_of(bars, s0.start_chart_idx); ct1 = _time_of(bars, s1.end_chart_idx)
                if ct0 is None or ct1 is None or ct0 < start_time or ct1 > end_time:
                    continue
                conf_t = _time_of(bars, s1.confirm_idx)
                if conf_t is not None and conf_t <= cand_confirm_t:
                    return None
    return cand

def build_causal_nesting(per_level):
    """D1: executable nesting. Descends only while each finer link is
    confirmed no later than the moment the chain becomes usable; the
    chain's executable_time is max(confirm_time of all links) -- nothing
    is consumed before every link was knowable. Chains are labelled
    executable=True only when depth>=2 or a single-level trend divergence."""
    out = []
    for level in LEVELS:
        a = per_level.get(level)
        if a is None:
            continue
        for s in a.signals:
            if s.seg_index is None or not ("divergence" in s.kind or s.kind in ("buy1", "sell1")):
                continue
            if s.kind not in ("divergence_top", "divergence_bottom", "buy1", "sell1"):
                continue
            seg = a.segments[s.seg_index] if s.seg_index < len(a.segments) else None
            if seg is None or not getattr(seg, "confirmed", True):
                continue
            chain = {"side": s.side, "direction": "up" if s.side == "sell" else "down",
                     "start_level": level, "links": [], "causal": True}
            cur_level, cur_sig, cur_seg = level, s, seg
            while True:
                st, et = _seg_span_times(per_level[cur_level].bars, cur_seg)
                link = {"level": cur_level, "kind": cur_sig.kind, "price": cur_sig.price,
                        "chart_time": _time_of(per_level[cur_level].bars, cur_sig.chart_idx),
                        "confirm_time": _time_of(per_level[cur_level].bars, cur_sig.confirm_idx),
                        "seg_start_time": st, "seg_end_time": et,
                        "seg_direction": cur_seg.direction, "evidence": list(cur_sig.evidence)}
                chain["links"].append(link)
                nxt = finer_level(cur_level)
                if nxt is None or nxt not in per_level:
                    break
                na = per_level[nxt]
                parent_extreme = cur_seg.high if cur_seg.direction == "up" else cur_seg.low
                nsig = _find_causal_signal_in_span(na, st, et, s.side, parent_extreme, cur_seg.direction)
                if nsig is None or nsig.seg_index is None or nsig.seg_index >= len(na.segments):
                    break
                nseg = na.segments[nsig.seg_index]
                if not getattr(nseg, "confirmed", True):
                    break
                cur_level, cur_sig, cur_seg = nxt, nsig, nseg
            confirms = [l["confirm_time"] for l in chain["links"] if l["confirm_time"]]
            chain["depth"] = len(chain["links"])
            chain["executable_time"] = max(confirms) if confirms else None
            chain["final_level"] = chain["links"][-1]["level"]
            chain["final_price"] = chain["links"][-1]["price"]
            chain["final_time"] = chain["links"][-1]["chart_time"]
            chain["executable"] = bool(chain["executable_time"]) and (
                chain["depth"] >= 2 or chain["links"][0]["kind"] in ("divergence_top", "divergence_bottom", "buy1", "sell1"))
            chain["kind_note"] = "因果区间套: 全部环节确认后(executable_time)方可执行"
            out.append(chain)
    out.sort(key=lambda c: (c["executable_time"] or "", c["start_level"]))
    return out

def _bar_index_at(bars, when_time):
    """index of last bar with time <= when_time (string times are ISO-sortable)."""
    lo, hi = 0, len(bars)
    while lo < hi:
        mid = (lo + hi) // 2
        if bars[mid].time <= when_time:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1

def level_state_at(analysis, level, when_time):
    """D2 state machine snapshot for one level at a knowable moment.

    CR-005 (user ruling 2026-12-30): latest-known-posture semantics. The
    returned state is the most recently *confirmed* trend posture at the
    query index. higher_consolidation becomes knowable only at its
    confirm_idx (always after its represented span) and stays in effect
    until a later confirmed trend (trend_up/trend_down/consolidation/new
    higher_consolidation) supersedes it. It no longer permanently masks
    subsequent trends. `state_since_idx` reports the confirm index of the
    posture now in effect; `known_higher_center` is diagnostic provenance."""
    if analysis is None or not when_time:
        return {"level": level, "state": "unknown"}
    bars = analysis.bars
    idx = _bar_index_at(bars, when_time)
    if idx < 0:
        return {"level": level, "state": "unknown", "time": when_time}
    # centers fully knowable: their seg_end segment confirmed by idx
    known_centers = [c for c in analysis.centers
                     if c.seg_end < len(analysis.segments) and analysis.segments[c.seg_end].confirm_idx <= idx]
    active_center = None
    for c in known_centers:
        s0 = analysis.segments[c.seg_start]; s1 = analysis.segments[c.seg_end]
        if s0.start_chart_idx <= idx <= s1.end_chart_idx:
            active_center = c
    # CR-005 latest-known posture: among trend entries knowable at idx
    # (their seg_range end segment confirmed), pick the one with the
    # greatest confirm index (ties: later list position wins). Trend
    # entries already include higher_consolidation expansions, so a later
    # confirmed trend supersedes an earlier higher center instead of
    # being permanently masked by it.
    last_trend = None; last_trend_since = None
    for pos, tr in enumerate(analysis.trends or []):
        sr = tr.get("seg_range")
        if not sr or sr[1] >= len(analysis.segments):
            continue
        cidx = analysis.segments[sr[1]].confirm_idx
        if cidx <= idx and (last_trend_since is None or cidx >= last_trend_since):
            last_trend = tr; last_trend_since = cidx
    # latest knowable signal
    sigs = [s for s in analysis.signals if s.confirm_idx <= idx]
    last_sig = sigs[-1] if sigs else None
    higher = [h for h in getattr(analysis, "higher_centers", []) if h.seg_end < len(analysis.segments)
              and analysis.segments[h.seg_end].confirm_idx <= idx]
    known_higher = higher[-1] if higher else None
    state_since = None
    if last_trend is not None:
        state = last_trend["type"]
        direction = "up" if state == "trend_up" else "down" if state == "trend_down" else None
        state_since = last_trend_since
    elif active_center is not None or known_centers:
        state = "consolidation"; direction = None
        base = active_center or known_centers[-1]
        state_since = analysis.segments[base.seg_end].confirm_idx
    else:
        state = "forming"; direction = None
    div_candidate = None
    if last_sig is not None and "divergence" in last_sig.kind:
        div_candidate = {"kind": last_sig.kind, "side": last_sig.side, "price": last_sig.price,
                         "confirm_time": _time_of(bars, last_sig.confirm_idx)}
    return {"level": level, "state": state, "direction": direction, "time": when_time,
            "state_since_idx": state_since,
            "known_higher_center": known_higher.cid if known_higher else None,
            "active_center": active_center.cid if active_center else None,
            "last_trend": last_trend["type"] if last_trend else None,
            "divergence_candidate": div_candidate,
            "last_signal": ({"kind": last_sig.kind, "side": last_sig.side} if last_sig else None)}

def build_formal_linkage(per_level, weekly_pan_bottom_as_buy=False):
    """D2: formal linked signals. A fine signal is formally linked when
    every coarser level's knowable state does not contradict it:
    buy contradicts if coarser is trend_down or has an active top
    divergence candidate; sell mirrored. Unknown/forming does not link:
    at least one coarser level must present a usable (confirmed-trend /
    consolidation / higher-consolidation) state; if ALL available coarser
    levels are unknown/forming the signal is NOT formal (CR-002).
    Mixed-state contract (explicit, CR-002): a confirmed non-contradicting
    coarser state links the signal while unknown/forming coarser levels
    are neutral. This is an engineering contract, not a theory rule."""
    rows = []
    for level in LEVELS:
        a = per_level.get(level)
        if a is None:
            continue
        coarse = [lv for lv in coarser_levels(level) if lv in per_level]
        for s in a.signals:
            if s.side not in ("buy", "sell"):
                continue
            ct = _time_of(a.bars, s.confirm_idx)
            if not ct:
                continue
            states = []; formal = bool(coarse); contradicting = []
            has_usable = False  # at least one confirmed (non unknown/forming) coarse state
            for lv in coarse:
                st = level_state_at(per_level[lv], lv, ct)
                states.append(st)
                if st["state"] in ("unknown", "forming"):
                    continue
                has_usable = True
                div = st.get("divergence_candidate") or {}
                contra = (
                    (s.side == "buy" and (st["state"] == "trend_down" or (div.get("side") == "sell" and "divergence" in (div.get("kind") or ""))))
                    or (s.side == "sell" and (st["state"] == "trend_up" or (div.get("side") == "buy" and "divergence" in (div.get("kind") or ""))))
                )
                if contra:
                    contradicting.append(lv); formal = False
            if not has_usable:
                formal = False  # all coarser unknown/forming: cannot link (CR-002)
            if s.kind in ("pan_divergence_bottom", "pan_divergence_top"):
                # CR-028 BT-004 / CR-026: weekly (coarsest, no coarser level)
                # pan-divergence bottom becomes formal ONLY under the
                # explicit opt-in; it has no coarser state to contradict it.
                # Default remains never-formal (spec 10.3 exit/wait).
                if (s.kind == "pan_divergence_bottom" and level == "weekly"
                        and weekly_pan_bottom_as_buy and not contradicting):
                    formal = True
                else:
                    formal = False
            rows.append({"level": level, "kind": s.kind, "side": s.side, "price": s.price,
                         "chart_time": _time_of(a.bars, s.chart_idx), "confirm_time": ct,
                         "formal": formal, "contradicting_levels": contradicting, "coarser_states": states,
                         "evidence": [f"D2状态机联立: formal={formal} contradicting={contradicting}"]})
    rows.sort(key=lambda x: (x["confirm_time"] or "", x["level"]))
    return rows

def build_nesting(per_level):
    """per_level: dict level -> Analysis. Returns list of nesting chains.

    A chain starts at every divergence signal (incl. buy1/sell1) that has
    seg_index set. Each step descends one level while a same-side signal
    exists inside the parent C-segment span.
    """
    chains = []
    for level in LEVELS:
        a = per_level.get(level)
        if a is None:
            continue
        for s in a.signals:
            if s.seg_index is None:
                continue
            if not ("divergence" in s.kind or s.kind in ("buy1", "sell1")):
                continue
            seg = a.segments[s.seg_index] if s.seg_index < len(a.segments) else None
            if seg is None:
                continue
            chain = {"side": s.side, "direction": "up" if s.side == "sell" else "down",
                     "start_level": level, "links": []}
            cur_level, cur_sig, cur_seg = level, s, seg
            while True:
                st, et = _seg_span_times(per_level[cur_level].bars, cur_seg)
                link = {"level": cur_level, "kind": cur_sig.kind, "price": cur_sig.price,
                        "chart_time": _time_of(per_level[cur_level].bars, cur_sig.chart_idx),
                        "confirm_time": _time_of(per_level[cur_level].bars, cur_sig.confirm_idx),
                        "seg_start_time": st, "seg_end_time": et,
                        "seg_direction": cur_seg.direction, "evidence": list(cur_sig.evidence)}
                chain["links"].append(link)
                nxt = finer_level(cur_level)
                if nxt is None or nxt not in per_level:
                    break
                na = per_level[nxt]
                nsig = _find_signal_in_span(na, st, et, s.side)
                if nsig is None or nsig.seg_index is None or nsig.seg_index >= len(na.segments):
                    break
                cur_level, cur_sig, cur_seg = nxt, nsig, na.segments[nsig.seg_index]
            last = chain["links"][-1]
            chain["final_level"] = last["level"]
            chain["final_price"] = last["price"]
            chain["final_time"] = last["chart_time"]
            chain["depth"] = len(chain["links"])
            chains.append(chain)
    chains.sort(key=lambda c: (c["links"][0]["chart_time"] or "", c["start_level"]))
    return chains

def _latest_knowable(level_analysis, level, confirm_time):
    """Latest signal on `level` whose confirm_time <= confirm_time."""
    bars = level_analysis.bars
    best = None
    for s in level_analysis.signals:
        ct = _time_of(bars, s.confirm_idx)
        if ct is not None and ct <= confirm_time:
            if best is None or ct >= _time_of(bars, best.confirm_idx):
                best = s
    return best

def build_linkage(per_level):
    """Level-linkage annotations for every buy/sell signal on every level."""
    out = []
    for level in LEVELS:
        a = per_level.get(level)
        if a is None:
            continue
        coarse = [lv for lv in coarser_levels(level) if lv in per_level]
        for s in a.signals:
            if s.side not in ("buy", "sell"):
                continue
            ct = _time_of(a.bars, s.confirm_idx)
            ev = [f"本级 {level} {s.kind} @{s.price:.2f} 确认于 {ct}"]
            linked = True
            checks = []
            for lv in coarse:
                b = _latest_knowable(per_level[lv], lv, ct) if ct else None
                if b is None:
                    checks.append({"level": lv, "state": "unknown", "signal": None})
                    continue
                bct = _time_of(per_level[lv].bars, b.confirm_idx)
                contra = (s.side == "buy" and b.side == "sell" and "divergence" in b.kind) or \
                         (s.side == "sell" and b.side == "buy" and "divergence" in b.kind)
                checks.append({"level": lv, "state": "contradict" if contra else "agree",
                               "signal": b.kind, "signal_side": b.side, "confirm_time": bct})
                if contra:
                    linked = False
                    ev.append(f"联立冲突: 更大级别 {lv} 已确认 {b.kind}({b.side}, {bct}) 与本信号反向")
            if not coarse:
                ev.append("已是最高级别(周线), 无更大级别可联立")
            elif linked:
                ev.append("联立通过: 更大级别无反向背驰确认 (第43课: 小级别转折须结合大级别位置)")
            out.append({"level": level, "kind": s.kind, "side": s.side, "price": s.price,
                        "chart_time": _time_of(a.bars, s.chart_idx), "confirm_time": ct,
                        "linked": linked, "checks": checks, "evidence": ev})
    out.sort(key=lambda x: (x["confirm_time"] or x["chart_time"] or "", x["level"]))
    return out

def level_posture(analysis):
    """Compact posture summary of one level at the end of its series."""
    last_seg = analysis.segments[-1] if analysis.segments else None
    last_signal = analysis.signals[-1] if analysis.signals else None
    last_trend = analysis.trends[-1] if analysis.trends else None
    return {
        "pens": len(analysis.pens), "segments": len(analysis.segments),
        "centers": len(analysis.centers), "signals": len(analysis.signals),
        "last_segment": ({"direction": last_seg.direction, "confirmed": last_seg.confirmed,
                          "start_time": _time_of(analysis.bars, last_seg.start_chart_idx),
                          "end_time": _time_of(analysis.bars, last_seg.end_chart_idx)} if last_seg else None),
        "last_signal": ({"kind": last_signal.kind, "side": last_signal.side, "price": last_signal.price,
                         "chart_idx": last_signal.chart_idx, "confirm_idx": last_signal.confirm_idx,
                         "chart_time": _time_of(analysis.bars, last_signal.chart_idx),
                         "confirm_time": _time_of(analysis.bars, last_signal.confirm_idx),
                         "bars_since_confirm": (len(analysis.bars) - 1 - last_signal.confirm_idx) if analysis.bars else None} if last_signal else None),
        "last_trend": last_trend,
    }

def analyze_multi(bars_by_level, weekly_pan_bottom_as_buy=False):
    """bars_by_level: dict level -> list[Bar]. Returns dict with per-level
    analyses, nesting chains and linkage annotations."""
    from .engine import analyze
    per_level = {}
    for lv in LEVELS:
        bars = bars_by_level.get(lv)
        if bars:
            per_level[lv] = analyze(bars)
    nesting = build_nesting(per_level)
    linkage = build_linkage(per_level)
    causal_nesting = build_causal_nesting(per_level)
    formal_linkage = build_formal_linkage(per_level, weekly_pan_bottom_as_buy=weekly_pan_bottom_as_buy)
    exec_signals = []
    for c in causal_nesting:
        if c.get("executable"):
            for l in c["links"]:
                pass
            exec_signals.append({"side": c["side"], "kind": c["links"][-1]["kind"],
                                 "start_level": c["start_level"], "final_level": c["final_level"],
                                 "price": c["final_price"], "chart_time": c["final_time"],
                                 "executable_time": c["executable_time"], "depth": c["depth"],
                                 "chain": c})
    exec_signals.sort(key=lambda x: x["executable_time"] or "")
    return {"levels": per_level, "nesting": nesting, "linkage": linkage,
            "causal_nesting": causal_nesting, "formal_linkage": formal_linkage,
            "executable_signals": exec_signals}

def nesting_json(chains):
    return chains

def linkage_json(rows):
    return rows
