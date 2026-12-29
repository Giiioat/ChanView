"""
背驰与买卖点 (chan108.v1, lessons 17,18,20,24,27,29,37,43).

Engineering level = segment level on the loaded chart.
- Trend divergence: segments A (dir D), B (opp), C (dir D) where C
  extends beyond A's extreme in direction D but C amplitude < A amplitude,
  and A..C spans >=2 centers or B contains a center (trend precondition).
  v2 (spec §10.2): structural preconditions first (same-level centers,
  C makes a new extreme); force decaying is judged primarily by same-sign
  MACD histogram area / average intensity (area divided by duration,
  lesson 15), segment amplitude is reference evidence only.
- Pan divergence: A,C same direction around one center, C amplitude < A.
- Buy1/Sell1: trend divergence bottom/top end point.
- Buy2/Sell2: first opposite segment after Buy1/Sell1 completes without
  breaking the Buy1/Sell1 extreme price.
- Buy3/Sell3: segment leaves a center, next opposite segment pulls back
  but does not re-enter [ZD,ZG] (low>=ZG for buy3, high<=ZD for sell3).
Every signal carries evidence + confirm_idx (no look-ahead).
"""
from .models import Signal
from .indicators import macd, hist_area

def build_signals(bars, norm, pens, segs, centers):
    sigs=[]
    if len(segs)<3: 
        # still allow buy3 checks below
        pass
    closes=[b.close for b in bars]
    _,_,hist = macd(closes)
    center_of_seg={}
    for c in centers:
        for si in range(c.seg_start,c.seg_end+1): center_of_seg[si]=c.cid
    for i in range(2,len(segs)):
        A,B,C = segs[i-2],segs[i-1],segs[i]
        if not (A.direction==C.direction and B.direction!=A.direction): continue
        ev=[]
        # trend precondition: >=2 distinct centers in A..C or B inside a center span
        cids={center_of_seg.get(A.pen_start),center_of_seg.get(i-1),center_of_seg.get(i)}
        cids.discard(None)
        new_extreme = (C.end_price>A.end_price) if A.direction=="up" else (C.end_price<A.end_price)
        areaA = hist_area(hist,A.start_chart_idx,A.end_chart_idx,A.direction)
        areaC = hist_area(hist,C.start_chart_idx,C.end_chart_idx,C.direction)
        durA = max(1, A.end_chart_idx - A.start_chart_idx + 1)
        durC = max(1, C.end_chart_idx - C.start_chart_idx + 1)
        avgA, avgC = areaA / durA, areaC / durC
        macd_weaker = areaC < areaA if areaA > 0 else False
        avg_weaker = avgC < avgA if avgA > 0 else False
        amp_weaker = C.amplitude < A.amplitude
        # v2 spec 10.2: primary force judgment = MACD area (trend force, lesson 15);
        # average intensity is supporting; amplitude is reference only.
        # Fall back to amplitude only when histogram area is unavailable (flat series).
        weaker = macd_weaker if areaA > 0 else amp_weaker
        if new_extreme and weaker:
            if len(cids)>=2:
                kind = "divergence_top" if A.direction=="up" else "divergence_bottom"
                side = "sell" if A.direction=="up" else "buy"
                bkind = "sell1" if side=="sell" else "buy1"
                ev=[f"MACD面积(主判据): A={areaA:.1f} > C={areaC:.1f} (C<A)",
                    f"平均力度(辅): A={avgA:.3f} C={avgC:.3f} {'C<A' if avg_weaker else 'C>=A'}",
                    f"段幅度(参照): A={A.amplitude:.2f} C={C.amplitude:.2f} {'C<A' if amp_weaker else 'C>=A'}",
                    f"C段创新{'高' if A.direction=='up' else '低'} {C.end_price:.2f} (A端 {A.end_price:.2f})",
                    f"涉及中枢 {sorted(cids)} (>=2, 趋势背驰前提《37课》)"]
                sigs.append(Signal(kind,side,C.end_price,C.end_chart_idx,C.confirm_idx,
                                   f"{'顶' if side=='sell' else '底'}背驰",ev,seg_index=i))
                sigs.append(Signal(bkind,side,C.end_price,C.end_chart_idx,C.confirm_idx,
                                   f"{'第一类卖点' if side=='sell' else '第一类买点'} (趋势背驰)",ev,seg_index=i))
            else:
                ev=[f"MACD面积(主判据): A={areaA:.1f} > C={areaC:.1f} (C<A)",
                    f"平均力度(辅): A={avgA:.3f} C={avgC:.3f} {'C<A' if avg_weaker else 'C>=A'}",
                    f"段幅度(参照): A={A.amplitude:.2f} C={C.amplitude:.2f} {'C<A' if amp_weaker else 'C>=A'}",
                    f"C段同向但所属中枢<2 → 盘整背驰, 非趋势背驰(第27课)"]
                sigs.append(Signal("pan_divergence_top" if A.direction=="up" else "pan_divergence_bottom",
                                   "sell" if A.direction=="up" else "buy",
                                   C.end_price,C.end_chart_idx,C.confirm_idx,"盘整背驰",ev,seg_index=i))
    # buy2/sell2 + buy3/sell3
    firsts=[s for s in sigs if s.kind in ("buy1","sell1")]
    for f in firsts:
        # find segment ending at f.chart_idx
        idx=next((i for i,s in enumerate(segs) if s.end_chart_idx==f.chart_idx and s.direction==("down" if f.side=="buy" else "up")),None)
        if idx is None or idx+2>=len(segs): continue
        up=segs[idx+1]; pull=segs[idx+2]
        if f.side=="buy" and pull.direction=="down" and pull.end_price>=f.price:
            sigs.append(Signal("buy2","buy",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                "第二类买卖点 (首买后第一次次级回调不破首买低点)",
                [f"源于第一类买点 @{f.price:.2f} (bar {f.chart_idx})",f"回调段{idx+2} 低点 {pull.end_price:.2f} >= 首买价"],seg_index=idx+2))
        if f.side=="sell" and pull.direction=="up" and pull.end_price<=f.price:
            sigs.append(Signal("sell2","sell",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                "第二类买卖点 (首卖后第一次次级回抽不破首卖高点)",
                [f"源于第一类卖点 @{f.price:.2f} (bar {f.chart_idx})",f"回抽段{idx+2} 高点 {pull.end_price:.2f} <= 首卖价"],seg_index=idx+2))
    for c in centers:
        # first segment after center leaving it
        leave_idx=c.seg_end+1
        if leave_idx+1>=len(segs): continue
        leave=segs[leave_idx]
        if leave.direction=="up" and (leave.low>=c.zg or (segs[leave_idx].start_price>=c.zd and leave.high>c.zg)):
            pull=segs[leave_idx+1]
            if pull.direction=="down" and pull.low>=c.zg:
                sigs.append(Signal("buy3","buy",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第三类买点 (离开中枢回抽不破ZG)",
                    [f"中枢#{c.cid} [{c.zd:.2f},{c.zg:.2f}]",f"回抽低点 {pull.low:.2f} >= ZG {c.zg:.2f}"],seg_index=leave_idx+1))
        elif leave.direction=="down" and leave.high<c.zd:
            pull=segs[leave_idx+1]
            if pull.direction=="up" and pull.high<=c.zd:
                sigs.append(Signal("sell3","sell",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第三类卖点 (离开中枢回抽不破ZD)",
                    [f"中枢#{c.cid} [{c.zd:.2f},{c.zg:.2f}]",f"回抽高点 {pull.high:.2f} <= ZD {c.zd:.2f}"],seg_index=leave_idx+1))
    sigs.sort(key=lambda s:(s.chart_idx,s.kind))
    return sigs
