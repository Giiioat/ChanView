"""Strict-recursion prototype (H2, plan toward theoretical final version).

NOT wired into /api/multi or backtest yet. Purpose: measure how far the
production path (each chart period analysed independently, then linked)
diverges from a genuinely recursive construction:

    bottom-level segments
      -> bottom-level centers / trend units
      -> merge consecutive same-direction trend units into super-segments
      -> next-level centers built FROM those units (build_centers)
      -> repeat up the chain 1m -> 5m -> 30m -> daily -> weekly

Differences vs production (documented simplifications of this prototype):
- bottom level still uses the v1 chart engine (segments via feature
  sequence) -- recursion starts at centers/trends, per spec 5.4 the
  lowest level is a chosen base;
- units are NOT merged across consolidations (expansion pairs stay
  separate constituents); only consecutive pure link units merge.
  A consolidation unit's direction is its net direction (end vs start);
- center *expansion* at each level reuses engine.build_centers +
  classify_center_relation (theorem-2), same as production.
"""
from __future__ import annotations
from dataclasses import dataclass, field

from .engine import analyze, build_centers, build_higher_centers, trend_types
from .models import Center
from .multilevel import LEVELS


@dataclass
class Unit:
    """One trend unit of the level below, or a merged super-segment."""
    direction: str            # "up" | "down" (net direction)
    kind: str                  # link | consolidation | higher_consolidation | segment | tail
    seg_start: int             # first segment index at the bottom level (provenance)
    seg_end: int               # last segment index at the bottom level
    start_time: str
    end_time: str
    start_price: float
    end_price: float
    high: float
    low: float
    confirm_time: str = ""
    confirmed: bool = True
    members: tuple = ()        # indices of units merged into this one

    @property
    def amplitude(self):
        return abs(self.end_price - self.start_price)


@dataclass
class RecursiveLevel:
    name: str
    index: int                 # position in LEVELS
    units: list = field(default_factory=list)
    centers: list = field(default_factory=list)
    higher_centers: list = field(default_factory=list)
    trends: list = field(default_factory=list)


def _partition_trend_units(analysis) -> list[Unit]:
    """Partition the bottom level's segment sequence into trend units:
    connection spans between centers and each center span (expansion
    center pairs merged into one higher_consolidation unit)."""
    segs = analysis.segments
    bars = analysis.bars
    if not segs:
        return []
    def make(i0, i1, kind):
        chunk = segs[i0:i1 + 1]
        if not chunk:
            return None
        s0, s1 = chunk[0], chunk[-1]
        direction = "up" if s1.end_price >= s0.start_price else "down"
        return Unit(direction=direction, kind=kind, seg_start=i0, seg_end=i1,
                    start_time=bars[s0.start_chart_idx].time,
                    end_time=bars[s1.end_chart_idx].time,
                    start_price=s0.start_price, end_price=s1.end_price,
                    high=max(s.high for s in chunk), low=min(s.low for s in chunk),
                    confirm_time=bars[s1.confirm_idx].time if 0 <= s1.confirm_idx < len(bars) else "",
                    confirmed=all(s.confirmed for s in chunk))
    units: list[Unit] = []
    cursor = 0
    for c in analysis.centers:
        if cursor < c.seg_start:
            u = make(cursor, c.seg_start - 1, "link")
            if u:
                units.append(u)
        u = make(c.seg_start, c.seg_end, "consolidation")
        if u:
            units.append(u)
        cursor = c.seg_end + 1
    if cursor < len(segs):
        u = make(cursor, len(segs) - 1, "tail")
        if u:
            units.append(u)
    # drop a still-forming tail unit so nothing downstream confirms early
    while units and not units[-1].confirmed:
        units.pop()
    return units


def _merge_same_direction(units: list[Unit]) -> list[Unit]:
    """Merge consecutive same-direction trend units into super-segments
    (the next level's constituent segments)."""
    out: list[Unit] = []
    for u in units:
        if out and out[-1].direction == u.direction and out[-1].kind == "link" and u.kind == "link":
            p = out[-1]
            out[-1] = Unit(direction=p.direction,
                           kind="segment" if p.kind != u.kind else p.kind,
                           seg_start=p.seg_start, seg_end=u.seg_end,
                           start_time=p.start_time, end_time=u.end_time,
                           start_price=p.start_price, end_price=u.end_price,
                           high=max(p.high, u.high), low=min(p.low, u.low),
                           confirm_time=u.confirm_time, confirmed=u.confirmed,
                           members=(p.members or (p.seg_start,)) + (u.members or (u.seg_start,)))
        else:
            out.append(u)
    return out


def _centers_from_units(units: list[Unit]) -> list[Center]:
    """Centers whose constituents are whole lower-level trend units.
    Reuses build_centers (duck-typed segments); seg indices on returned
    centers index into `units`."""
    if len(units) < 3:
        return []
    return build_centers(units)


def build_recursive(bars_by_level: dict) -> dict:
    """bars_by_level: dict level -> list[Bar]. Uses the finest available
    level as recursion base; each higher level is built only from the
    level below (never from its own aggregated chart)."""
    present = [lv for lv in LEVELS if bars_by_level.get(lv)]
    if not present:
        return {"levels": {}, "bottom": None}
    bottom = present[0]
    a0 = analyze(bars_by_level[bottom])
    units0 = _partition_trend_units(a0)
    levels: dict[str, RecursiveLevel] = {}
    # bottom level: centers are the chart engine's own (base definition)
    levels[bottom] = RecursiveLevel(
        name=bottom, index=LEVELS.index(bottom), units=units0,
        centers=list(a0.centers), higher_centers=list(getattr(a0, "higher_centers", [])),
        trends=list(a0.trends))
    prev_units = units0
    for lv in LEVELS[LEVELS.index(bottom) + 1:]:
        supers = _merge_same_direction(prev_units)
        centers = _centers_from_units(supers)
        higher = build_higher_centers(centers)
        trends = trend_types(supers, centers, higher)
        levels[lv] = RecursiveLevel(name=lv, index=LEVELS.index(lv), units=supers,
                                    centers=centers, higher_centers=higher, trends=trends)
        prev_units = _partition_from_centers(supers, centers)
        if not prev_units:
            break
    return {"levels": levels, "bottom": bottom}


def _partition_from_centers(units: list[Unit], centers: list[Center]) -> list[Unit]:
    """Re-partition a level's units by its own centers (same rule as the
    bottom level) so recursion can continue upward. Center seg indices
    index into `units`."""
    spans: list[list] = []  # [i0, i1, kind] in unit-index space
    cursor = 0
    for c in centers:
        if cursor < c.seg_start:
            spans.append([cursor, c.seg_start - 1, "link"])
        spans.append([c.seg_start, c.seg_end, "consolidation"])
        cursor = c.seg_end + 1
    if cursor < len(units):
        spans.append([cursor, len(units) - 1, "tail"])
    out: list[Unit] = []
    for i0, i1, kind in spans:
        chunk = units[i0:i1 + 1]
        if not chunk:
            continue
        s0, s1 = chunk[0], chunk[-1]
        out.append(Unit(direction="up" if s1.end_price >= s0.start_price else "down",
                        kind=kind, seg_start=s0.seg_start, seg_end=s1.seg_end,
                        start_time=s0.start_time, end_time=s1.end_time,
                        start_price=s0.start_price, end_price=s1.end_price,
                        high=max(u.high for u in chunk), low=min(u.low for u in chunk),
                        confirm_time=s1.confirm_time,
                        confirmed=all(u.confirmed for u in chunk),
                        members=tuple(range(i0, i1 + 1))))
    while out and not out[-1].confirmed:
        out.pop()
    return out


def _zone_overlap(a, b) -> bool:
    return max(a.zd, b.zd) <= min(a.zg, b.zg)


def diff_report(bars_by_level: dict) -> dict:
    """Compare recursive centers vs production per-chart centers, per level."""
    from .multilevel import analyze_multi
    rec = build_recursive(bars_by_level)
    prod = analyze_multi(bars_by_level)
    report = {"bottom": rec["bottom"], "levels": {}}
    for lv in LEVELS:
        rl = rec["levels"].get(lv)
        pa = prod["levels"].get(lv)
        if rl is None and pa is None:
            continue
        rc = list(rl.centers) if rl else []
        pc = list(pa.centers) if pa else []
        matched = 0
        used = set()
        for c in rc:
            for j, p in enumerate(pc):
                if j in used:
                    continue
                if _zone_overlap(c, p):
                    matched += 1
                    used.add(j)
                    break
        report["levels"][lv] = {
            "recursive_centers": len(rc),
            "production_centers": len(pc),
            "matched_zones": matched,
            "recursive_only": len(rc) - matched,
            "production_only": len(pc) - matched,
            "recursive_higher": len(rl.higher_centers) if rl else 0,
            "production_higher": len(getattr(pa, "higher_centers", [])) if pa else 0,
            "recursive_units": len(rl.units) if rl else 0,
            "production_segments": len(pa.segments) if pa else 0,
        }
    return report
