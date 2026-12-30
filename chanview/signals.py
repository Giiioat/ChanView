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
    # CR-006/CR-004 P2 pending-downstream exclusion: the still-forming
    # tail segment (confirmed=False) must not generate any signal
    # (its end/extremes are not yet knowable). Centers already exclude
    # it (engine.build_centers); apply the same truncation here.
    # Earlier segment indices are unaffected by dropping the tail.
    segs = list(segs)
    while segs and not segs[-1].confirmed:
        segs.pop()
    if len(segs)<3:
        # still allow buy3 checks below
        pass
    closes=[b.close for b in bars]
    _,_,hist = macd(closes)
    center_of_seg={}
    center_obj_of_seg={}
    for c in centers:
        for si in range(c.seg_start,c.seg_end+1):
            center_of_seg[si]=c.cid; center_obj_of_seg[si]=c
    def center_before(seg_idx):
        # last center ending at or before seg_idx (its leverage center for a leaving segment)
        cand=[c for c in centers if c.seg_end<=seg_idx]
        return cand[-1] if cand else None
    def third_class_inside_or_at(c_idx):
        # returns (ok, confirm_idx, center) if segment c_idx contains a third-class
        # point wrt the center it leaves: leaving seg L, pullback seg L+1 not re-entering.
        bc=center_before(c_idx)
        if bc is None: return (False,None,None)
        leave=bc.seg_end+1
        if leave+1>c_idx or leave+1>=len(segs): return (False,None,bc)
        pull=segs[leave+1]; lev=segs[leave]
        if lev.direction=="up" and pull.direction=="down" and pull.low>=bc.zg:
            return (True,pull.confirm_idx,bc)
        if lev.direction=="down" and pull.direction=="up" and pull.high<=bc.zd:
            return (True,pull.confirm_idx,bc)
        return (False,None,bc)
    for i in range(2,len(segs)):
        A,B,C = segs[i-2],segs[i-1],segs[i]
        if not (A.direction==C.direction and B.direction!=A.direction): continue
        ev=[]
        # trend precondition: >=2 distinct centers in A..C or B inside a center span
        cids={center_of_seg.get(A.pen_start),center_of_seg.get(i-1),center_of_seg.get(i)}
        cids.discard(None)
        a_center=center_obj_of_seg.get(i-2) or center_before(i-2)
        b_center=center_obj_of_seg.get(i-1) or center_before(i-1)
        same_level_centers = (a_center is not None and b_center is not None
                              and a_center.cid!=b_center.cid and a_center.level==b_center.level)
        third_ok, third_confirm, third_center = third_class_inside_or_at(i)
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
            if len(cids)>=2 and same_level_centers and third_ok:
                kind = "divergence_top" if A.direction=="up" else "divergence_bottom"
                side = "sell" if A.direction=="up" else "buy"
                bkind = "sell1" if side=="sell" else "buy1"
                verdict="面积与平均力度同向衰减(标准背驰)" if avg_weaker else "面积衰减但平均力度未衰减(置信度降低,须次级别确认)"
                ev=[f"MACD面积(主判据): A={areaA:.1f} > C={areaC:.1f} (C<A)",
                    f"力度裁决: {verdict}; 平均力度 A={avgA:.3f} C={avgC:.3f}",
                    f"段幅度(参照): A={A.amplitude:.2f} C={C.amplitude:.2f} {'C<A' if amp_weaker else 'C>=A'}",
                    f"C段创新{'高' if A.direction=='up' else '低'} {C.end_price:.2f} (A端 {A.end_price:.2f})",
                    f"涉及中枢 {sorted(cids)} (>=2, 趋势背驰前提《37课》)",
                    f"结构前提: A中枢#{a_center.cid if a_center else '?'} 与 B中枢#{b_center.cid if b_center else '?'} 同级别={same_level_centers}; C含对B的第三类点={third_ok}"]
                sig_confirm = third_confirm if (third_ok and third_confirm and third_confirm>C.confirm_idx) else C.confirm_idx
                sigs.append(Signal(kind,side,C.end_price,C.end_chart_idx,sig_confirm,
                                   f"{'顶' if side=='sell' else '底'}背驰",ev,seg_index=i))
                sigs.append(Signal(bkind,side,C.end_price,C.end_chart_idx,sig_confirm,
                                   f"{'第一类卖点' if side=='sell' else '第一类买点'} (趋势背驰)",ev,seg_index=i))
            else:
                ev=[f"MACD面积(主判据): A={areaA:.1f} > C={areaC:.1f} (C<A)",
                    f"平均力度(辅): A={avgA:.3f} C={avgC:.3f} {'C<A' if avg_weaker else 'C>=A'}",
                    f"段幅度(参照): A={A.amplitude:.2f} C={C.amplitude:.2f} {'C<A' if amp_weaker else 'C>=A'}",
                    f"C段同向但结构前提不全(中枢>=2/同级别/含第三类点 不全满足) → 盘整背驰, 非趋势背驰(第27/37课)"]
                sigs.append(Signal("pan_divergence_top" if A.direction=="up" else "pan_divergence_bottom",
                                   "sell" if A.direction=="up" else "buy",
                                   C.end_price,C.end_chart_idx,C.confirm_idx,"盘整背驰",ev,seg_index=i))
    # buy2/sell2 + buy3/sell3
    firsts=[s for s in sigs if s.kind in ("buy1","sell1")]
    for f in firsts:
        # find segment ending at f.chart_idx
        idx=next((i for i,s in enumerate(segs) if s.end_chart_idx==f.chart_idx and s.direction==("down" if f.side=="buy" else "up")),None)
        if idx is None: continue
        # C3: each secondary pullback after the first buy/sell, while the
        # intervening thrust makes a new extreme and the pullback holds the
        # first-point extreme, is another second-class point; stop when broken.
        j=idx+2
        while j < len(segs):
            pull=segs[j]
            if f.side=="buy" and pull.direction=="down":
                if pull.end_price < f.price: break
                sigs.append(Signal("buy2","buy",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第二类买卖点 (首买后次级回调不破首买低点)",
                    [f"源于第一类买点 @{f.price:.2f} (bar {f.chart_idx})",f"回调段{j} 低点 {pull.end_price:.2f} >= 首买价"],seg_index=j))
            elif f.side=="sell" and pull.direction=="up":
                if pull.end_price > f.price: break
                sigs.append(Signal("sell2","sell",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第二类买卖点 (首卖后次级回抽不破首卖高点)",
                    [f"源于第一类卖点 @{f.price:.2f} (bar {f.chart_idx})",f"回抽段{j} 高点 {pull.end_price:.2f} <= 首卖价"],seg_index=j))
            else:
                break
            j+=2  # skip intervening thrust segment
    for c in centers:
        # first segment after center leaving it; C3: subsequent pullbacks that
        # still do not re-enter [ZD,ZG] are further third-class points, until
        # a pullback re-enters (then the pattern ends for this center).
        leave_idx=c.seg_end+1
        if leave_idx+1>=len(segs): continue
        leave=segs[leave_idx]
        if leave.direction=="up" and (leave.low>=c.zg or (segs[leave_idx].start_price>=c.zd and leave.high>c.zg)):
            j=leave_idx+1
            while j < len(segs) and segs[j].direction=="down" and segs[j].low>=c.zg:
                pull=segs[j]
                sigs.append(Signal("buy3","buy",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第三类买点 (离开中枢回抽不破ZG)",
                    [f"中枢#{c.cid} [{c.zd:.2f},{c.zg:.2f}]",f"回抽段{j} 低点 {pull.low:.2f} >= ZG {c.zg:.2f}"],seg_index=j))
                j+=2
        elif leave.direction=="down" and leave.high<c.zd:
            j=leave_idx+1
            while j < len(segs) and segs[j].direction=="up" and segs[j].high<=c.zd:
                pull=segs[j]
                sigs.append(Signal("sell3","sell",pull.end_price,pull.end_chart_idx,pull.confirm_idx,
                    "第三类卖点 (离开中枢回抽不破ZD)",
                    [f"中枢#{c.cid} [{c.zd:.2f},{c.zg:.2f}]",f"回抽段{j} 高点 {pull.high:.2f} <= ZD {c.zd:.2f}"],seg_index=j))
                j+=2
    sigs.sort(key=lambda s:(s.chart_idx,s.kind))
    return sigs
