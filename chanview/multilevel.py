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
        "last_signal": ({"kind": last_signal.kind, "side": last_signal.side, "price": last_signal.price} if last_signal else None),
        "last_trend": last_trend,
    }

def analyze_multi(bars_by_level):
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
    return {"levels": per_level, "nesting": nesting, "linkage": linkage}

def nesting_json(chains):
    return chains

def linkage_json(rows):
    return rows
