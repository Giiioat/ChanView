"""
缠中说禅结构引擎 (rules chan108.v2, 见 specs 第10节)

Pipeline: raw bars -> inclusion-normalized bars -> fractals -> pens
          -> segments (feature sequence) -> centers -> trend types
          -> divergence (A+B segments / MACD) -> buy/sell points.

Sources: 《教你炒股票108》 lessons 15-21,24,27,29,37,43,62,63,65,67,71,78.
Confirmed segments/centers are never rewritten by later bars except the
still-forming (unconfirmed) tail, which is flagged `confirmed=False`.
Precision is fixed per-run (no per-bar rounding), per lessons 64/81.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
from .models import Bar, NormBar, Fractal, Pen, Segment, Center, Signal
from .indicators import macd

RULES_VERSION = "chan108.v2"

# ---------------------------------------------------------------- inclusion
def _contains(a: NormBar, b_high: float, b_low: float) -> bool:
    return (b_high <= a.high and b_low >= a.low) or (a.high <= b_high and a.low >= b_low)

def normalize_bars(bars: list[Bar]) -> list[NormBar]:
    """顺序包含处理 (62/65课). 方向由与前一非包含K线相对关系决定."""
    out: list[NormBar] = []
    for bar in bars:
        if not out:
            out.append(NormBar(bar.high, bar.low, bar.index, bar.index, "up"))
            continue
        prev = out[-1]
        if _contains(prev, bar.high, bar.low):
            # direction was stored relative to the bar before prev
            if prev.direction == "up":
                prev.high = max(prev.high, bar.high)
                prev.low = max(prev.low, bar.low)
            else:
                prev.high = min(prev.high, bar.high)
                prev.low = min(prev.low, bar.low)
            prev.end_idx = bar.index
        else:
            direction = "up" if bar.high > prev.high else "down"
            nb = NormBar(bar.high, bar.low, bar.index, bar.index, direction)
            out.append(nb)
            # fix prev direction marker for future contains of prev
            # (already set when prev created; first bar defaults up)
    return out

# ---------------------------------------------------------------- fractals
def find_fractals(norm: list[NormBar]) -> list[Fractal]:
    """顶分型: 中间K线高低点均为三者最高(且严高于左侧邻居);
    底分型反之 (62课). 标准化后无包含关系, 等号极值只能出现在右侧邻居."""
    fr: list[Fractal] = []
    for i in range(1, len(norm) - 1):
        a, b, c = norm[i-1], norm[i], norm[i+1]
        if b.high > a.high and b.low > a.low and b.high >= c.high and b.low >= c.low:
            fr.append(Fractal("top", b.high, i, b.end_idx, c.end_idx))
        elif b.low < a.low and b.high < a.high and b.low <= c.low and b.high <= c.high:
            fr.append(Fractal("bottom", b.low, i, b.end_idx, c.end_idx))
    return fr

# ---------------------------------------------------------------- pens
def build_pens(norm: list[NormBar], fractals: list[Fractal]) -> list[Pen]:
    """相邻顶底成笔, 两顶底间至少一根K线 (62课图3/4/5).
    同向两分型间无异向分型时忽略第一个 (65课第2种情况).
    少量K线间隔的相邻顶底若违反结合律则合并处理."""
    if len(fractals) < 2:
        return []
    # step1: same-kind adjacent with nothing between -> drop the first
    pts: list[Fractal] = []
    for f in fractals:
        if pts and pts[-1].kind == f.kind:
            # first turn was too small to matter -> ignore earlier (65课)
            pts[-1] = f
        else:
            pts.append(f)
    # step2: adjacent opposite fractals must have >=1 norm bar between middles
    # middle of top/bottom is norm_idx; distance must be >=2 (i.e. one bar between)
    changed = True
    while changed:
        changed = False
        for i in range(len(pts) - 1):
            if abs(pts[i+1].norm_idx - pts[i].norm_idx) < 2:
                # violate结合律: drop the weaker (less extreme in its own direction)
                # keep the more extreme of the two points
                a, b = pts[i], pts[i+1]
                if a.kind == "top":
                    drop = i if a.price < b.price else i + 1  # b is bottom, prices incomparable -> drop earlier
                    drop = i
                else:
                    drop = i
                del pts[drop]
                changed = True
                break
        # re-collapse same-kind after deletion
        tmp: list[Fractal] = []
        for f in pts:
            if tmp and tmp[-1].kind == f.kind:
                # keep more extreme
                if (tmp[-1].kind == "top" and f.price > tmp[-1].price) or (tmp[-1].kind == "bottom" and f.price < tmp[-1].price):
                    tmp[-1] = f
            else:
                tmp.append(f)
        pts = tmp
    pens: list[Pen] = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i+1]
        direction = "up" if b.kind == "top" else "down"
        # CR-007 (user ruling 2026-12-30): Pen.high/low remain endpoint-based;
        # record the covered normalized-bar envelope (inclusive of both
        # endpoint norm bars) as diagnostic provenance only.
        covered = norm[a.norm_idx:b.norm_idx+1] if 0 <= a.norm_idx <= b.norm_idx < len(norm) else []
        env_high = max((x.high for x in covered), default=0.0)
        env_low = min((x.low for x in covered), default=0.0)
        hi_idxs = tuple(a.norm_idx + j for j, x in enumerate(covered) if x.high == env_high)
        lo_idxs = tuple(a.norm_idx + j for j, x in enumerate(covered) if x.low == env_low)
        pens.append(Pen(direction, i, a.price, b.price,
                        a.chart_idx, b.chart_idx, a.confirm_idx, b.confirm_idx,
                        a.norm_idx, b.norm_idx, env_high, env_low, hi_idxs, lo_idxs))
    return pens

# ---------------------------------------------------------------- segments
@dataclass
class _FE:
    """feature-sequence element derived from an opposite-direction pen."""
    high: float
    low: float
    first_pen: int   # first pen merged into this std element
    last_pen: int

def _std_feature(elems: list[_FE], seg_dir: str) -> list[_FE]:
    """标准特征序列 (67课): 把元素当K线做非包含处理.
    向上线段的特征元素向下 -> [minG, minD]; 向下线段的特征元素向上 -> [maxG, maxD]."""
    out: list[_FE] = []
    for e in elems:
        if not out:
            out.append(_FE(e.high, e.low, e.first_pen, e.last_pen)); continue
        p = out[-1]
        contained = (e.high <= p.high and e.low >= p.low) or (p.high <= e.high and p.low >= e.low)
        if contained:
            if seg_dir == "up":
                p.high = min(p.high, e.high); p.low = min(p.low, e.low)
            else:
                p.high = max(p.high, e.high); p.low = max(p.low, e.low)
            p.last_pen = e.last_pen
        else:
            out.append(_FE(e.high, e.low, e.first_pen, e.last_pen))
    return out

def _feat_fractal(std: list[_FE], seg_dir: str, start_pos: int = 1):
    """在标准特征序列中找第一个分型(位置>=start_pos).
    向上线段只看顶分型, 向下线段只看底分型 (67课). 返回位置或None."""
    for i in range(max(1, start_pos), len(std) - 1):
        a, b, c = std[i-1], std[i], std[i+1]
        if seg_dir == "up":
            if b.high > a.high and b.high >= c.high and b.low > a.low and b.low >= c.low:
                return i
        else:
            if b.low < a.low and b.low <= c.low and b.high < a.high and b.high <= c.high:
                return i
    return None

def _disjoint(a: _FE, b: _FE) -> bool:
    return b.low > a.high or a.low > b.high

def _l65_breaks(pens, start: int, k: int, d: str) -> bool:
    """Lesson 65 pen-break test (paras 14-15), pen-index mapping (CR-005):
    upward segment sequence d1,g1,d2,g2,... is broken when some opposite
    bottom dj <= gi with j >= i+2. Facing pen k (opposite direction), the
    eligible earlier tops are the end prices of same-direction pens in
    [start, k) EXCLUDING the most recent one (the j>=i+2 offset); the test
    is inclusive (<= / >=). Downward segments are symmetric."""
    if k <= start or pens[k].direction == d:
        return False
    same_ends = [pens[j].end_price for j in range(start, k) if pens[j].direction == d]
    eligible = same_ends[:-1]  # drop most recent same-direction pen
    if not eligible:
        return False
    if d == "up":
        return pens[k].end_price <= max(eligible)
    return pens[k].end_price >= min(eligible)

def _reverse_confirm(pens, turn_pen: int, old_dir: str, seg_start=None):
    """情形二确认 (67课): 自转折点出发的反向候选序列的特征序列出现分型,
    则原线段在该转折点结束. 期间若反方向(=原方向)的笔先创出原线段
    极值之外的新极值, 则原线段延续(中止). 返回 (status, confirm_pen_idx):
    status in {'confirmed','abort','undecided'}.

    seg_start: 旧线段候选在笔序列中的起点下标。71课第三笔快捷仅当
    seg_start 非空、转折后第一笔按 65课判据自身破坏旧段时可用；
    为 None 时禁用快捷（安全默认），仅走特征序列扫描。"""
    rev_dir = "down" if old_dir == "up" else "up"
    extreme = pens[turn_pen].end_price
    # CR-003 (CR-004/CR-005 confirmed P1, Lessons 65/67/71): the third-pen
    # shortcut applies only when the first pen from the turning point is
    # itself the earliest pen breaking the old segment under the Lesson-65
    # definition; otherwise the Lesson-67 feature-sequence route governs.
    if seg_start is not None and turn_pen + 3 < len(pens):
        p1, p3 = pens[turn_pen + 1], pens[turn_pen + 3]
        if p1.direction == rev_dir and p3.direction == rev_dir:
            if _l65_breaks(pens, seg_start, turn_pen + 1, old_dir):
                if (rev_dir == "up" and p3.end_price > p1.end_price) or (rev_dir == "down" and p3.end_price < p1.end_price):
                    return "confirmed", turn_pen + 3
                # Lesson 71 para 7 (CR-006): third pen entirely inside the
                # first (middle) pen's range -> direction/feature sequence
                # undefined until a later pen FIRST breaks the middle pen's
                # end (new segment, outcome 1) or its start (old segment
                # continues, outcome 2). Equality does not count as a break
                # (user ruling: strict, consistent with the para-6 shortcut).
                if p3.low >= p1.low and p3.high <= p1.high:
                    for j in range(turn_pen + 4, len(pens)):
                        q = pens[j]
                        if q.direction == rev_dir:
                            if (rev_dir == "down" and q.end_price < p1.end_price) or \
                               (rev_dir == "up" and q.end_price > p1.end_price):
                                return "confirmed", j
                        else:
                            if (old_dir == "up" and q.end_price > p1.start_price) or \
                               (old_dir == "down" and q.end_price < p1.start_price):
                                return "abort", j
                    return "undecided", None
    elems: list[_FE] = []
    j = turn_pen + 1
    while j < len(pens):
        p = pens[j]
        if p.direction != rev_dir:  # feature element of reverse candidate
            if old_dir == "up" and p.end_price > extreme:
                return "abort", j
            if old_dir == "down" and p.end_price < extreme:
                return "abort", j
            elems.append(_FE(p.high, p.low, j, j))
            std = _std_feature(elems, rev_dir)
            pos = _feat_fractal(std, rev_dir)
            if pos is not None:
                return "confirmed", std[pos + 1].last_pen
        j += 1
    return "undecided", None

def _first_three_overlap(pens, start: int) -> bool:
    """CR-001 (user ruling 2026-12-30): a segment candidate qualifies only
    when its first three pens share a positive-length common interval.
    Tangency (common_low == common_high) does NOT count as overlap.
    Uses endpoint-based Pen intervals (CR-007 ruling)."""
    if start + 2 >= len(pens):
        return False
    trio = pens[start:start+3]
    return max(p.low for p in trio) < min(p.high for p in trio)


def build_segments(pens: list[Pen], skip_log: list = None) -> list[Segment]:
    """线段划分 (chan108.v1: 65 simplified break + 67 feature cases + 71 third-pen rule).
    Scan per candidate segment:
    (1) Pen-break first: an opposite pen breaking the old segment under
        the Lesson-65 definition (_l65_breaks). Candidate turn =
        most extreme old-direction pen so far. Confirmation shortcuts:
        third pen from turn breaks first pen's end (71课) or reverse
        candidate feature fractal (_reverse_confirm). Abort if an
        old-direction pen makes a new extreme beyond the turn.
    (2) Feature-fractal fallback (67课情形一/二, no pen-break):
        std feature fractal -> gap? case1 ends at turn pen;
        case2 needs _reverse_confirm.
    Tail segment: confirmed=False.
    """
    segs: list[Segment] = []
    n = len(pens)
    start = 0
    while start + 2 < n:
        if not _first_three_overlap(pens, start):
            # CR-001 (user ruling 2026-12-30): candidate disqualified - its
            # first three pens share no positive-length common interval
            # (tangency does not count). Pens strictly alternate direction,
            # so the next same-direction candidate starts at start+2
            # (parity-derived advancement, not a blind guess). Skipped pens
            # form no segment; already-emitted prior segments are unaffected
            # (failure here neither terminates nor continues them).
            if skip_log is not None:
                trio = pens[start:start+3]
                skip_log.append({
                    "pen_start": start,
                    "direction": pens[start].direction,
                    "common_low": max(p.low for p in trio),
                    "common_high": min(p.high for p in trio),
                })
            start += 2
            continue
        d = pens[start].direction
        opp = "down" if d == "up" else "up"
        # running extremes within candidate segment
        # (CR-005: the former start-price threshold is retired; pen-break
        # is the Lesson-65 test _l65_breaks over same-direction pens.)
        extreme_pen = start
        extreme_price = pens[start].start_price
        def upd_extreme(j):
            nonlocal extreme_pen, extreme_price
            p = pens[j]
            if p.direction == d:
                if (d == "up" and p.end_price > extreme_price) or (d == "down" and p.end_price < extreme_price):
                    extreme_pen, extreme_price = j, p.end_price
        elems: list[_FE] = []
        search_from = 1
        end_pen = None
        confirm_idx = None
        pending_tail = False
        k = start + 1
        while k < n:
            p = pens[k]
            if p.direction == d:
                upd_extreme(k)
                k += 1
                continue
            # --- (1) pen-break check for opposite pen k (Lesson 65) ---
            suspended = False
            if _l65_breaks(pens, start, k, d) and extreme_pen >= start + 2:
                tp = extreme_pen
                # CR-003/CR-005 (Lessons 65/67/71): the third-pen shortcut
                # requires the earliest breaking pen to be the first pen
                # from the turning point (k == tp+1). That pen sits in the
                # middle zone: it belongs to neither feature sequence and
                # must never be inclusion-merged across the turning-point
                # boundary (Lesson 71 para 12) - hence `suspended` below.
                # k > tp+1: never re-anchor the shortcut; feature route only.
                confirmed_at = None
                if k == tp + 1 and k + 2 < n and pens[k+2].direction == opp:
                    q = pens[k+2]
                    if (opp == "up" and q.end_price > p.end_price) or (opp == "down" and q.end_price < p.end_price):
                        confirmed_at = q.end_confirm_idx
                if confirmed_at is None:
                    status, cp = _reverse_confirm(pens, tp, d, seg_start=start)
                    if status == "confirmed":
                        confirmed_at = pens[cp].end_confirm_idx
                    elif status == "abort":
                        confirmed_at = None
                        # old segment continues; fall through to feature processing
                    else:
                        pending_tail = True
                        break
                if confirmed_at is not None:
                    end_pen = tp
                    confirm_idx = confirmed_at
                    break
                if k == tp + 1:
                    suspended = True
                # aborted pen-break: continue feature processing below for this pen
            if suspended:
                # Lesson 71 middle pen: pending outcome (para 7). While
                # undecided, keep it out of the old feature sequence and
                # do not cross the turning-point boundary (para 12). But
                # _reverse_confirm returned "abort" above only when a
                # later pen first breaks the middle pen's start (para 7
                # outcome 2 / new extreme): the assumed turning point is
                # falsified, the old segment continues, so retroactively
                # include this pen in the old feature sequence (user
                # ruling: option (a)) and test for a fractal now.
                if status == "abort":
                    elems.append(_FE(p.high, p.low, k, k))
                    std = _std_feature(elems, d)
                    pos = _feat_fractal(std, d, search_from)
                    if pos is not None:
                        gap = _disjoint(std[pos-1], std[pos])
                        tp2 = std[pos].first_pen - 1
                        while tp2 > start and pens[tp2].direction != d:
                            tp2 -= 1
                        if pens[tp2].direction == d and tp2 >= start + 2:
                            if not gap:
                                end_pen = tp2
                                confirm_idx = pens[std[pos+1].last_pen].end_confirm_idx
                                break
                            status2, cp2 = _reverse_confirm(pens, tp2, d, seg_start=start)
                            if status2 == "confirmed":
                                end_pen = tp2
                                confirm_idx = pens[cp2].end_confirm_idx
                                break
                            elif status2 == "abort":
                                search_from = pos + 1
                            else:
                                pending_tail = True
                                break
                        else:
                            search_from = pos + 1
                k += 1
                continue
            # --- (2) feature sequence processing ---
            elems.append(_FE(p.high, p.low, k, k))
            std = _std_feature(elems, d)
            pos = _feat_fractal(std, d, search_from)
            if pos is not None:
                gap = _disjoint(std[pos-1], std[pos])
                tp = std[pos].first_pen - 1
                while tp > start and pens[tp].direction != d:
                    tp -= 1
                if pens[tp].direction == d and tp >= start + 2:
                    if not gap:
                        end_pen = tp
                        confirm_idx = pens[std[pos+1].last_pen].end_confirm_idx
                        break
                    status, cp = _reverse_confirm(pens, tp, d, seg_start=start)
                    if status == "confirmed":
                        end_pen = tp
                        confirm_idx = pens[cp].end_confirm_idx
                        break
                    elif status == "abort":
                        search_from = pos + 1
                    else:
                        pending_tail = True
                        break
                else:
                    search_from = pos + 1
            k += 1
        if end_pen is None:
            src_end = extreme_pen if pending_tail else None
            if pending_tail and src_end is not None and src_end - start + 1 >= 3:
                seg = Segment(d, start, src_end, pens[start].start_price, pens[src_end].end_price,
                              pens[start].start_chart_idx, pens[src_end].end_chart_idx,
                              pens[src_end].end_confirm_idx, confirmed=False)
                seg.peak_price = max(x.high for x in pens[start:src_end+1])
                seg.trough_price = min(x.low for x in pens[start:src_end+1])
                segs.append(seg)
                start = src_end + 1
                if start < n:
                    # remaining pens as unconfirmed tail segment(s): handle next loop
                    if start + 2 < n:
                        continue
                break
            e = n - 1
            while e >= start and pens[e].direction != d:
                e -= 1
            if e - start + 1 >= 3:
                seg = Segment(d, start, e, pens[start].start_price, pens[e].end_price,
                              pens[start].start_chart_idx, pens[e].end_chart_idx,
                              pens[e].end_confirm_idx, confirmed=False)
                seg.peak_price = max(x.high for x in pens[start:e+1])
                seg.trough_price = min(x.low for x in pens[start:e+1])
                segs.append(seg)
            break
        seg = Segment(d, start, end_pen, pens[start].start_price, pens[end_pen].end_price,
                      pens[start].start_chart_idx, pens[end_pen].end_chart_idx,
                      confirm_idx, confirmed=True)
        seg.peak_price = max(x.high for x in pens[start:end_pen+1])
        seg.trough_price = min(x.low for x in pens[start:end_pen+1])
        segs.append(seg)
        start = end_pen + 1
    return segs

# ---------------------------------------------------------------- centers
def build_centers(segs: list[Segment]) -> list[Center]:
    """中枢: 连续三段线段的公共重叠区 [max lows, min highs] (17/18课).
    延伸: 后续线段与中枢区间重叠(或离开后回归)则并入同一中枢;
    当后续连续三段形成与当前中枢区间不相交的公共重叠时, 当前中枢结束,
    新中枢自该三段起形成 (20课: 更大级别/新同级中枢产生条件).
    以线段为次级部件的本图级别中枢, chan108.v1."""
    centers: list[Center] = []
    n = len(segs)
    # Spec 5.1: the three constituent sub-trends must be completed;
    # the still-forming tail segment (confirmed=False) cannot form/extend a center.
    while n > 0 and not segs[n-1].confirmed:
        n -= 1
    cid = 0
    i = 0
    while i + 2 < n:
        a, b, c = segs[i], segs[i+1], segs[i+2]
        zd = max(a.low, b.low, c.low); zg = min(a.high, b.high, c.high)
        if zd > zg:
            i += 1; continue
        zdir = a.direction
        ctr = Center(cid, zd, zg, i, i + 2, zdir)
        def _accum(s):
            if s.direction == zdir:
                ctr.gg = max(ctr.gg, s.high); ctr.g = min(ctr.g, s.high) if ctr.g else s.high
                ctr.d = max(ctr.d, s.low); ctr.dd = min(ctr.dd, s.low) if ctr.dd else s.low
        for s in segs[i:i+3]: _accum(s)
        if not ctr.gg:
            zs=[s for s in segs[i:i+3] if s.direction==zdir]
            ctr.gg=max(s.high for s in zs); ctr.g=min(s.high for s in zs); ctr.d=max(s.low for s in zs); ctr.dd=min(s.low for s in zs)
        j = i + 3
        while j < n:
            s = segs[j]
            overlaps = s.low <= zg and s.high >= zd
            if not overlaps and j + 2 < n:
                x, y, z = segs[j], segs[j+1], segs[j+2]
                zd2 = max(x.low, y.low, z.low); zg2 = min(x.high, y.high, z.high)
                if zd2 <= zg2 and (zg2 < zd or zd2 > zg):
                    break  # 新中枢(不相交)形成, 当前中枢结束
            ctr.seg_end = j
            _accum(s)
            j += 1
        centers.append(ctr); cid += 1
        i = ctr.seg_end + 1
    for k, c in enumerate(centers):
        if k == 0:
            c.relation_to_prev = "first"
        else:
            c.prev_cid = centers[k-1].cid
            c.relation_to_prev = classify_center_relation(centers[k-1], c)
    return centers

def classify_center_relation(prev: Center, curr: Center) -> str:
    """中枢中心定理二 (20课): 比较相邻同级别中枢的 GG/DD/ZG/ZD.
    后 GG < 前 DD -> 下跌趋势; 后 DD > 前 GG -> 上涨趋势;
    中枢区间不重叠但波动区间 [DD,GG] 重叠 -> 级别扩展(更高级别中枢);
    中枢区间直接重叠同样按扩展处理."""
    if curr.gg and prev.dd and curr.gg < prev.dd:
        return "trend_down"
    if curr.dd and prev.gg and curr.dd > prev.gg:
        return "trend_up"
    zones_overlap = curr.zd <= prev.zg and curr.zg >= prev.zd
    ranges_overlap = max(prev.dd, curr.dd) <= min(prev.gg, curr.gg)
    if zones_overlap or ranges_overlap:
        return "expansion"
    # disjoint zones and disjoint ranges but neither strict condition above
    # (degenerate/missing gg/dd) -> fall back to zone direction
    return "trend_up" if curr.zd > prev.zg else "trend_down"

def build_higher_centers(centers: list[Center]) -> list[Center]:
    """级别扩展 (20课): 连续两个同级别中枢波动区间重叠时, 生成一个高一级中枢.
    高级别中枢区间 = 两中枢波动区间 [DD,GG] 的重叠部分, 时间跨度覆盖两中枢."""
    out: list[Center] = []
    for prev, curr in zip(centers, centers[1:]):
        if curr.relation_to_prev != "expansion":
            continue
        zd = max(prev.dd, curr.dd); zg = min(prev.gg, curr.gg)
        if zd > zg:
            continue
        hc = Center(len(out), zd, zg, prev.seg_start, curr.seg_end, curr.form_direction,
                    gg=max(prev.gg, curr.gg), g=min(prev.g or prev.zg, curr.g or curr.zg),
                    d=max(prev.d or prev.zd, curr.d or curr.zd), dd=min(prev.dd, curr.dd),
                    level=1, relation_to_prev="expansion", prev_cid=curr.cid)
        out.append(hc)
    return out

# ---------------------------------------------------------------- trends
def trend_types(segs: list[Segment], centers: list[Center], higher_centers: list[Center] = None) -> list[dict]:
    """走势类型 (17/18/20课, B2 严格化): 按中枢序列与中心定理二分类划分.
    - 单个中枢 = 盘整 (consolidation);
    - 相邻中枢 trend_up/trend_down = 趋势 (连接段单独成项, 其后中枢再成盘整项);
    - 相邻中枢 expansion = 高一级盘整 (higher_consolidation), 两中枢被高级别中枢吸收,
      不再各自输出盘整项."""
    out: list[dict] = []
    if not centers:
        return out
    higher_centers = higher_centers or []
    pending_trend = None
    for idx, c in enumerate(centers):
        if idx == 0:
            out.append({"type": "consolidation", "center": c.cid,
                        "seg_range": (c.seg_start, c.seg_end), "level": c.level})
            continue
        prev = centers[idx-1]
        rel = c.relation_to_prev or classify_center_relation(prev, c)
        if rel in ("trend_up", "trend_down"):
            direction = "up" if rel == "trend_up" else "down"
            out.append({"type": "trend_" + direction, "centers": [prev.cid, c.cid],
                        "relation": rel,
                        "seg_range": (prev.seg_end + 1, c.seg_start)})
            out.append({"type": "consolidation", "center": c.cid,
                        "seg_range": (c.seg_start, c.seg_end), "level": c.level})
        elif rel == "expansion":
            hc_idx = next((h_i for h_i, h in enumerate(higher_centers)
                           if h.seg_start == prev.seg_start and h.seg_end == c.seg_end), None)
            out.append({"type": "higher_consolidation", "centers": [prev.cid, c.cid],
                        "higher_center": hc_idx, "relation": rel,
                        "seg_range": (prev.seg_start, c.seg_end), "level": 1})
        else:
            out.append({"type": "consolidation", "center": c.cid,
                        "seg_range": (c.seg_start, c.seg_end), "level": c.level,
                        "note": f"未知关系 {rel}"})
    return out

# ---------------------------------------------------------------- validation
def validate(bars, norm, fractals, pens, segs):
    issues = []
    for k in range(1, len(norm)):
        if _contains(norm[k-1], norm[k].high, norm[k].low):
            issues.append(f"normalized bars {k-1}/{k} still contain each other")
    for p in pens:
        if p.end_norm_idx - p.start_norm_idx < 2:
            issues.append(f"pen too short at chart {p.start_chart_idx}")
    for s in segs:
        if s.direction not in ("up", "down"):
            issues.append("bad segment direction")
        if not s.gap and s.pen_end - s.pen_start + 1 < 3:
            issues.append(f"segment with <3 pens at {s.start_chart_idx}")
        if not s.gap and not _first_three_overlap(pens, s.pen_start):
            issues.append(f"segment first three pens lack positive overlap at {s.start_chart_idx}")
        # endpoint inversion = irregular segment (78课), not an error: high/low use true extremes
    return issues

# ---------------------------------------------------------------- top level
@dataclass
class Analysis:
    bars: list
    norm: list
    fractals: list
    pens: list
    segments: list
    centers: list
    trends: list
    signals: list
    issues: list
    higher_centers: list = field(default_factory=list)
    rules: str = RULES_VERSION
    # CR-001 visibility (CR-003-response P1-3): candidates skipped by the
    # first-three-overlap gate, as dicts with pen_start/direction/common
    # interval. Empty when no candidate was disqualified.
    gate_skipped: list = field(default_factory=list)

def analyze(bars: list[Bar]) -> Analysis:
    norm = normalize_bars(bars)
    fr = find_fractals(norm)
    pens = build_pens(norm, fr)
    gate_skipped: list = []
    segs = build_segments(pens, skip_log=gate_skipped)
    centers = build_centers(segs)
    higher_centers = build_higher_centers(centers)
    trends = trend_types(segs, centers, higher_centers)
    from .signals import build_signals
    signals = build_signals(bars, norm, pens, segs, centers)
    issues = validate(bars, norm, fr, pens, segs)
    return Analysis(bars, norm, fr, pens, segs, centers, trends, signals, issues,
                    higher_centers, gate_skipped=gate_skipped)
