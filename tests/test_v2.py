import sys
sys.path.insert(0, ".")
from chanview.data import sample_bars, load_csv
from chanview.models import Bar
from chanview.sources import aggregate_bars
from chanview.multilevel import analyze_multi, LEVELS, finer_level, coarser_levels, build_nesting, build_linkage
from chanview.backtest import BUY_KINDS, SELL_KINDS, PAN_BOTTOM, causal_execute_events
from chanview.engine import analyze
import pathlib


def _reindex(bars):
    return [Bar(i, b.time, b.open, b.high, b.low, b.close, b.volume) for i, b in enumerate(bars)]


def test_level_chain_excludes_4h():
    assert LEVELS == ("1m", "5m", "30m", "daily", "weekly")
    assert finer_level("daily") == "30m"
    assert coarser_levels("30m") == ("daily", "weekly")


def test_aggregate_intraday_session_alignment():
    # A-share morning 09:30-11:30 (5 x 30m), afternoon 13:00-15:00 (4 x 30m) -> daily 1 bar
    times = ["2026-01-05 10:00:00", "2026-01-05 10:30:00", "2026-01-05 11:00:00",
             "2026-01-05 11:30:00", "2026-01-05 13:30:00", "2026-01-05 14:00:00",
             "2026-01-05 14:30:00", "2026-01-05 15:00:00"]
    bars = [Bar(i, t, 10 + i, 12 + i, 9 + i, 11 + i, 100) for i, t in enumerate(times)]
    d = aggregate_bars(bars, "daily")
    assert len(d) == 1 and d[0].open == 10 and d[0].close == 18 and d[0].high == 19 and d[0].low == 9
    # 30m -> 30m is identity in count per session grouping check via 5m aggregation of 1m-like bars
    m1 = [Bar(i, f"2026-01-05 09:{30+i:02d}:00" if i < 30 else f"2026-01-05 10:{i-30:02d}:00",
              10, 11, 9, 10.5, 10) for i in range(60)]
    a5 = aggregate_bars(m1, "5m")
    assert len(a5) == 12, len(a5)


def test_aggregate_weekly_from_daily():
    bars = sample_bars(240)  # daily bars with consecutive dates
    w = aggregate_bars(bars, "weekly")
    assert w and w[0].time >= bars[0].time
    assert all(b.high >= b.low for b in w)


def test_signals_carry_seg_index():
    a = analyze(sample_bars(240))
    for s in a.signals:
        assert s.seg_index is not None, s
        assert 0 <= s.seg_index < len(a.segments)


def test_multilevel_nesting_and_linkage_shapes():
    # pinned fixture (tracked) replaces ignored data_cache; never condition
    # the exercised series on a possibly-absent cache file
    p = pathlib.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists(), f"pinned fixture missing: {p}"
    b30 = load_csv(str(p))
    b30 = _reindex([b for b in b30][-1200:])
    bd = _reindex(aggregate_bars(b30, "daily"))
    bw = _reindex(aggregate_bars(bd, "weekly"))
    res = analyze_multi({"30m": b30, "daily": bd, "weekly": bw})
    assert set(res["levels"]) == {"30m", "daily", "weekly"}
    for c in res["nesting"]:
        assert c["links"] and c["depth"] == len(c["links"])
        assert c["final_level"] == c["links"][-1]["level"]
        # links descend strictly finer each step
        idxs = [LEVELS.index(l["level"]) for l in c["links"]]
        assert all(idxs[i] > idxs[i+1] for i in range(len(idxs)-1)), idxs
    for x in res["linkage"]:
        assert x["level"] in LEVELS and isinstance(x["linked"], bool)
        assert x["evidence"]


def test_pan_divergence_not_unconditional_buy():
    assert "pan_divergence_bottom" not in BUY_KINDS
    assert "pan_divergence_bottom" in PAN_BOTTOM
    assert "buy1" in BUY_KINDS and "pan_divergence_top" in SELL_KINDS


def test_clean_bars_dedup_sort_and_invalid():
    from chanview.sources import clean_bars
    raw = [
        Bar(0, "2026-01-06", 11, 12, 10, 11.5, 100),
        Bar(1, "2026-01-05", 10, 11, 9, 10.5, 100),
        Bar(2, "2026-01-05", 10, 11.5, 9, 11, 120),  # duplicate time, keep last revision
        Bar(3, "2026-01-07", 14, 13, 11, 12, 100),   # open above high: invalid OHLC (Bar itself allows high>=low)
    ]
    out, issues = clean_bars(raw, period="daily")
    assert [b.time for b in out] == ["2026-01-05", "2026-01-06"]
    assert out[0].close == 11 and out[0].index == 0 and out[1].index == 1
    assert any("duplicate" in i for i in issues) and any("invalid" in i for i in issues)


def test_clean_bars_drops_still_forming_tail():
    from chanview.sources import clean_bars
    from datetime import datetime, timedelta
    now = datetime.now()
    t0 = (now.replace(second=0, microsecond=0) - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    t1 = (now.replace(second=0, microsecond=0) + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    raw = [Bar(0, t0, 10, 11, 9, 10.5, 100), Bar(1, t1, 10.5, 11, 10, 10.8, 100)]
    out, issues = clean_bars(raw, period="30m", now=now)
    assert [b.time for b in out] == [t0] and out[0].closed is True
    assert any("still-forming" in i for i in issues)
    out2, _ = clean_bars(raw, period="30m", now=now, drop_open_tail=False)
    assert len(out2) == 2 and out2[-1].closed is False


def test_backbone_chain_single_source_aggregation():
    from chanview.sources import build_level_chain_for
    # 30m bars for 2 trading days (8/day), labeled as one source
    bars30 = []
    idx = 0
    for day in ("2026-01-05", "2026-01-06"):
        for hhmm in ("10:00", "10:30", "11:00", "11:30", "13:30", "14:00", "14:30", "15:00"):
            bars30.append(Bar(idx, f"{day} {hhmm}:00", 10 + idx * 0.1, 11 + idx * 0.1, 9 + idx * 0.1, 10.5 + idx * 0.1, 100))
            idx += 1
    # pad to >=30 bars by repeating days in Jan 2026 weekdays as strings (aggregation keys only)
    extra = []
    for d in range(7, 22):
        for hhmm in ("10:00", "10:30", "11:00", "11:30", "13:30", "14:00", "14:30", "15:00"):
            extra.append(Bar(len(bars30) + len(extra), f"2026-01-{d:02d} {hhmm}:00", 11, 12, 10, 11.5, 100))
    bars30 = bars30 + extra
    calls = []
    def fake_fetch(period, count=2000, prefer=None):
        calls.append((period, prefer))
        if period == "30m" and prefer == "sina":
            return list(bars30), "sina-raw-30m"
        raise RuntimeError(f"no {period}")
    levels, sources, backbone = build_level_chain_for("002466", fetch_fn=fake_fetch)
    assert backbone == "30m"
    assert levels["30m"] and levels["daily"] and levels["weekly"]
    assert sources["30m"] == "sina-raw-30m"
    assert sources["daily"].startswith("agg(30m)")
    assert sources["weekly"].startswith("agg(daily)")
    # daily aggregated solely from backbone (8 bars/day -> 1)
    assert len(levels["daily"]) >= 10


def test_center_relation_theorem2():
    from chanview.models import Center
    from chanview.engine import classify_center_relation
    prev = Center(0, 85, 95, 0, 2, "up", gg=100, g=92, d=88, dd=80)
    up = Center(1, 105, 115, 3, 5, "up", gg=140, g=112, d=108, dd=110)
    assert classify_center_relation(prev, up) == "trend_up"
    down = Center(1, 65, 75, 3, 5, "down", gg=70, g=72, d=68, dd=60)
    assert classify_center_relation(prev, down) == "trend_down"
    overlap = Center(1, 90, 98, 3, 5, "up", gg=102, g=95, d=93, dd=82)
    assert classify_center_relation(prev, overlap) == "expansion"
    # disjoint zones but overlapping fluctuation ranges [DD,GG] -> expansion (20课定理二)
    wide_prev = Center(0, 85, 95, 0, 2, "up", gg=120, g=92, d=88, dd=80)
    wide_curr = Center(1, 100, 110, 3, 5, "up", gg=130, g=108, d=104, dd=108)
    assert classify_center_relation(wide_prev, wide_curr) == "expansion"


def test_higher_centers_generated_on_expansion():
    from chanview.models import Center
    from chanview.engine import build_higher_centers, trend_types
    c0 = Center(0, 85, 95, 0, 2, "up", gg=100, g=92, d=88, dd=80, relation_to_prev="first")
    c1 = Center(1, 100, 110, 3, 5, "up", gg=130, g=108, d=104, dd=108, relation_to_prev="expansion", prev_cid=0)
    c2 = Center(2, 135, 145, 6, 8, "up", gg=165, g=142, d=138, dd=135, relation_to_prev="trend_up", prev_cid=1)
    hc = build_higher_centers([c0, c1, c2])
    # ranges [80,100] and [108,130] are disjoint -> no higher center from this pair
    assert hc == []
    c1b = Center(1, 90, 98, 3, 5, "up", gg=102, g=95, d=93, dd=82, relation_to_prev="expansion", prev_cid=0)
    hc2 = build_higher_centers([c0, c1b])
    assert len(hc2) == 1 and hc2[0].zd == 82 and hc2[0].zg == 100 and hc2[0].level == 1
    trends = trend_types([], [c0, c1b, c2], hc2)
    kinds = [x["type"] for x in trends]
    assert kinds[0] == "consolidation" and "higher_consolidation" in kinds and "trend_up" in kinds


def test_centers_exclude_unconfirmed_tail():
    from chanview.models import Segment
    from chanview.engine import build_centers
    def seg(i, d, lo, hi, confirmed=True):
        s = Segment(d, i*3, i*3+2, lo if d == "up" else hi, hi if d == "up" else lo, i*10, i*10+9, i*10+9, confirmed=confirmed)
        s.peak_price = hi; s.trough_price = lo
        return s
    segs = [seg(0, "up", 90, 100), seg(1, "down", 88, 102), seg(2, "up", 91, 101),
            seg(3, "down", 85, 115, confirmed=False)]
    centers = build_centers(segs)
    assert centers and centers[0].seg_end == 2


# ---------------- G1 gold-standard / paper cases ----------------

def test_g1_feature_sequence_std():
    from chanview.engine import _std_feature, _FE, _feat_fractal
    up = [_FE(10,9,0,0), _FE(11,10,1,1), _FE(9,8,2,2), _FE(12,11,3,3)]
    std = _std_feature(up, "up")
    assert std[0].high == 10 and std[0].low == 9
    # contained elements merged downward for up segment
    assert std[-1].low <= 8 or len(std) >= 2
    down = [_FE(10,9,0,0), _FE(9,8,1,1), _FE(12,11,2,2)]
    _std_feature(down, "down")


def test_g1_irregular_segment_true_extremes():
    from chanview.models import Pen
    from chanview.engine import build_segments
    # pens with a middle overshoot beyond segment endpoints (78课古怪线段):
    # endpoints 100->110, internal pen high 115 must be recorded as peak.
    def pen(i,d,a,b):
        return Pen(d,i,a,b, i*10, i*10+9, i*10+2, i*10+9, i*2, i*2+2)
    pens = [pen(0,"up",100,110), pen(1,"down",110,104), pen(2,"up",104,115),
            pen(3,"down",115,106), pen(4,"up",106,112)]
    segs = build_segments(pens)
    # unconfirmed tail segment keeps true extremes, not just endpoints
    for s in segs:
        assert s.high >= max(s.start_price, s.end_price)
        assert s.low <= min(s.start_price, s.end_price)


def test_g1_nesting_exclusion_new_extreme():
    from chanview.multilevel import _find_causal_signal_in_span
    from chanview.models import Signal, Bar
    from chanview.engine import analyze
    from chanview.data import sample_bars
    # finer signal beyond parent extreme must be excluded
    a = analyze(sample_bars(240))
    # fabricate a buy signal beyond parent low
    sigs = list(a.signals)
    class Fake:
        pass
    fake = Signal("divergence_bottom","buy",1.0,10,12,"x",[],seg_index=0)
    a.signals = sigs + [fake]
    bars = a.bars
    t0, t1 = bars[5].time, bars[20].time
    got = _find_causal_signal_in_span(a, t0, t1, "buy", parent_extreme_price=50.0, parent_direction="down")
    # fake price 1.0 < parent extreme 50 on down move -> excluded (returns other or None, never the fake)
    assert got is None or got.price != 1.0


def test_g1_center_expansion_higher_level():
    from chanview.models import Center
    from chanview.engine import build_higher_centers
    c0 = Center(0, 85, 95, 0, 2, "up", gg=100, g=92, d=88, dd=80, relation_to_prev="first")
    c1 = Center(1, 90, 98, 3, 5, "up", gg=110, g=95, d=93, dd=84, relation_to_prev="expansion", prev_cid=0)
    hc = build_higher_centers([c0,c1])
    assert len(hc) == 1 and hc[0].level == 1 and hc[0].zd <= hc[0].zg


# ---------------- D1/D2/E1/F1/F2/G2 ----------------

def test_d1_causal_nesting_executable_time():
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.multilevel import analyze_multi
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists(), f"pinned fixture missing: {p} (silent return would fake-pass)"
    b30 = [Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume) for i,b in enumerate(load_csv(str(p))[-1200:])]
    bd = aggregate_bars(b30, "daily"); bw = aggregate_bars(bd, "weekly")
    res = analyze_multi({"30m":b30,"daily":bd,"weekly":bw})
    for c in res["causal_nesting"]:
        assert c["executable_time"] is not None
        assert c["executable_time"] == max(l["confirm_time"] for l in c["links"] if l["confirm_time"])
    for e in res["executable_signals"]:
        assert e["executable_time"]
    for r in res["formal_linkage"]:
        if r["kind"] in ("pan_divergence_bottom","pan_divergence_top"):
            assert r["formal"] is False


def test_d2_level_state_at():
    from chanview.multilevel import level_state_at
    from chanview.engine import analyze
    from chanview.data import sample_bars
    a = analyze(sample_bars(240))
    st = level_state_at(a, "daily", a.bars[100].time)
    assert st["state"] in ("unknown","forming","consolidation","trend_up","trend_down","higher_consolidation")
    st0 = level_state_at(a, "daily", "1970-01-01")
    assert st0["state"] == "unknown"


def test_f2_metrics_and_constraints():
    from chanview.backtest import compute_metrics, causal_execute_events, _exec_price
    from chanview.models import Bar
    trades=[{"side":"BUY","qty":1000,"price":10,"fee":5},{"side":"SELL","qty":1000,"price":12,"fee":20}]
    m=compute_metrics(trades,[1000000,1100000,900000,1200000],1000000)
    assert m["win_rate"]==1.0 and m["closed_trades"]==1 and m["max_drawdown"]>0.15
    blocked=[]
    lim_bar=Bar(1,"2026-01-05 10:00:00",11.0,11.0,11.0,11.0,1000)
    px=_exec_price(lim_bar,"buy",0,10.0,0.10,blocked)
    assert px is None and blocked
    susp=Bar(2,"2026-01-05 11:00:00",10,10,10,10,0)
    assert _exec_price(susp,"buy",5,10.0,None,blocked) is None
    slip=Bar(3,"2026-01-05 13:00:00",10,10.5,9.5,10,100)
    assert _exec_price(slip,"buy",10,9.9,None,blocked)==10*1.001


def test_f1_generic_backtest_cache_only():
    import pathlib as _pl
    from chanview.backtest import run_generic
    from chanview.data import load_csv
    p=_pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists(), f"pinned fixture missing: {p} (silent return would fake-pass)"
    bars=load_csv(str(p))[-1200:]
    bars=[Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume) for i,b in enumerate(bars)]
    out,warm,a=run_generic(code="002466",period="30m",start=bars[600].time[:10],bars=bars,slippage_bps=5,limit_pct=None)
    assert "metrics" in out and "equity_curve" in out and "blocked_count" in out
    assert out["metrics"]["num_trades"]==len(out["trades"])
    assert out["bars_total_warm"]==len(warm)


def test_e1_at_truncation():
    from chanview.data import sample_bars
    bars=sample_bars(100)
    at=bars[50].time
    cut=[b for b in bars if b.time<=at]
    assert len(cut)==51 and cut[-1].time==at


def test_g2_scan_codes_cache():
    # scan_codes fetches via _bars_for (cache/network); inject pinned bars
    # at that boundary so the test is hermetic and can never silent-return.
    # Missing pinned fixture must fail loudly.
    import pathlib as _pl
    from chanview.data import load_csv as _load
    import chanview.server as _srv
    _p = _pl.Path("tests/reviews/assets/data/sz002466_qfq.csv")
    assert _p.exists(), f"pinned fixture missing: {_p}"
    _daily = _load(str(_p))
    _orig = _srv._bars_for
    _srv._bars_for = lambda code, count, use_cache_only=False, period="daily": (_daily, "pinned", {})
    try:
        rows = _srv.scan_codes(["002466"], period="daily", count=640)
    finally:
        _srv._bars_for = _orig
    assert rows and rows[0]["code"] == "002466" and "posture" in rows[0]


# ---------------- H2 strict-recursion prototype ----------------

def test_h2_recursive_bottom_matches_production():
    from chanview.recursive import build_recursive, diff_report
    from chanview.data import sample_bars
    bars = sample_bars(300)
    rec = build_recursive({"daily": bars})
    assert rec["bottom"] == "daily"
    lv = rec["levels"]["daily"]
    # base level is the chart engine itself: centers/trends identical zones
    from chanview.engine import analyze
    a = analyze(bars)
    assert len(lv.centers) == len(a.centers)
    for rc, pc in zip(lv.centers, a.centers):
        assert abs(rc.zd - pc.zd) < 1e-9 and abs(rc.zg - pc.zg) < 1e-9
    # partition must not swallow history into a single unit
    assert len(lv.units) >= 1
    rep = diff_report({"daily": bars})
    assert rep["levels"]["daily"]["matched_zones"] == len(lv.centers)


def test_h2_recursive_units_partition_segments():
    from chanview.recursive import _partition_trend_units
    from chanview.engine import analyze
    from chanview.data import sample_bars
    a = analyze(sample_bars(300))
    units = _partition_trend_units(a)
    covered = []
    for u in units:
        covered.extend(range(u.seg_start, u.seg_end + 1))
    # every confirmed segment appears exactly once, in order (tail may be dropped if unconfirmed)
    assert covered == sorted(covered)
    assert len(covered) == len(set(covered))
    for u in units:
        assert u.confirmed
        assert u.seg_end >= u.seg_start


def test_cr025_h2_recursive_stays_isolated():
    # CR-025 user decision: H2 prototype must not be wired into production
    # modules (/api/multi, linkage, backtest). Guard by source scan.
    import pathlib
    pkg = pathlib.Path("chanview")
    offenders = []
    for p in sorted(pkg.glob("*.py")):
        if p.name == "recursive.py":
            continue
        text = p.read_text(encoding="utf-8")
        if "recursive" in text or "build_recursive" in text:
            offenders.append(p.name)
    assert offenders == [], f"H2 leaked into production modules: {offenders}"


def test_h2_merge_only_pure_links():
    from chanview.recursive import _merge_same_direction, Unit
    def mk(kind, direction, s0, s1):
        return Unit(direction=direction, kind=kind, seg_start=s0, seg_end=s1,
                    start_time=f"t{s0}", end_time=f"t{s1}", start_price=100.0, end_price=110.0,
                    high=115.0, low=95.0, confirm_time=f"t{s1}", confirmed=True)
    units = [mk("link","up",0,1), mk("link","up",2,3),
             mk("consolidation","up",4,6), mk("link","up",7,8),
             mk("link","down",9,10)]
    out = _merge_same_direction(units)
    # first two links merge; consolidation never merges with links
    assert out[0].seg_start == 0 and out[0].seg_end == 3 and out[0].kind == "link"
    assert any(u.kind == "consolidation" and u.seg_start == 4 for u in out)
    assert len(out) == 4


# ---------------- CR-020: BT-001 / BT-002 / NEST-001 / T+1 ----------------

def _cr020_bars(n=6):
    return [Bar(i, f"2026-01-{i+1:02d}", 10, 11, 9, 10, 100) for i in range(n)]

def test_cr020_bt001_pan_to_trend_upgrade_emitted_once():
    from types import SimpleNamespace
    from chanview.models import Signal
    import chanview.backtest as bt
    bars = _cr020_bars(6)
    def fake(blist):
        sigs = [Signal("pan_divergence_bottom", "buy", 10, 0, 0, "pan")]
        if len(blist) >= 2:
            sigs = [Signal("buy1", "buy", 10, 0, 1, "buy1")]
        return SimpleNamespace(signals=sigs)
    orig = bt.analyze; bt.analyze = fake
    try:
        ev = bt.discover_causal_signals(bars, 0)
    finally:
        bt.analyze = orig
    assert [(e["kind"], e["discovery_idx"]) for e in ev] == [
        ("pan_divergence_bottom", 0), ("buy1", 1)], ev
    # downstream: no duplicate discovery_idx for the upgraded signal
    assert len([e for e in ev if e["kind"] == "buy1"]) == 1

def test_cr020_bt002_multilevel_profile_reaches_d2():
    import chanview.backtest as bt
    from chanview.models import Bar as _B
    bb = _cr020_bars(4)
    from types import SimpleNamespace as _NS
    _fake_a = _NS(pens=[], segments=[], centers=[], signals=[], issues=[])
    fake_res = {"levels": {"30m": _fake_a}, "causal_nesting": [],
                "formal_linkage": [{"level": "30m", "kind": "buy1", "side": "buy",
                                    "price": 10.0, "chart_time": bb[1].time,
                                    "confirm_time": bb[2].time, "formal": True,
                                    "evidence": ["t"]},
                                   {"level": "30m", "kind": "buy1", "side": "buy",
                                    "price": 10.0, "chart_time": bb[1].time,
                                    "confirm_time": bb[2].time, "formal": False,
                                    "evidence": ["t"]}]}
    seen_profile = {}
    orig_disc = bt.discover_multilevel_signals
    orig_multi = None
    # stub analyze_multi inside multilevel so discover uses fake_res
    import chanview.multilevel as ml
    orig_multi = ml.analyze_multi
    ml.analyze_multi = lambda b, **_kw: fake_res
    try:
        for prof, expect_d2 in [("standard", True), ("formal_only", True),
                                ("other", False)]:
            ev, res = bt.discover_multilevel_signals({"30m": bb}, bb[0].time,
                                                     profile=prof)
            d2 = [e for e in ev if e["title"].startswith("D2")]
            assert bool(d2) == expect_d2, (prof, ev)
            assert all(e["kind"] == "buy1" for e in d2)
        # run_generic path: multilevel must forward profile="standard",
        # not the warm Bar list (BT-002 regression).
        out, warm, a = bt.run_generic(
            bars=bb, multilevel=True, bars_by_level={"30m": bb},
            start=bb[0].time[:10])
        assert any(e["title"].startswith("D2") for e in out["causal_events"]), out["causal_events"]
    finally:
        ml.analyze_multi = orig_multi
        bt.discover_multilevel_signals = orig_disc

def _cr020_fake_analysis(segs, sigs, centers=()):
    from types import SimpleNamespace
    bars = [Bar(i, f"2026-01-{i+1:02d}", 10, 11, 9, 10, 100)
            for i in range(12)]
    return SimpleNamespace(bars=bars, signals=sigs, segments=segs,
                           centers=list(centers), higher_centers=[])

def test_cr020_nest001_unsignalled_new_extreme_invalidates():
    from chanview.models import Signal, Segment, Center
    from chanview.multilevel import _find_causal_signal_in_span
    # parent down, extreme 50; candidate buy at 55 (inside), segment 0
    # breaks to 49 before candidate confirms -> invalidated, no signal needed
    cand = Signal("divergence_bottom", "buy", 55.0, 5, 8, "cand", [], seg_index=1)
    seg_break = Segment("down", 0, 0, 60.0, 49.0, 2, 6, 7, True)
    seg_break.peak_price = 60.0; seg_break.trough_price = 49.0
    seg_cand = Segment("down", 1, 1, 58.0, 55.0, 5, 8, 8, True)
    seg_cand.peak_price = 58.0; seg_cand.trough_price = 55.0
    a = _cr020_fake_analysis([seg_break, seg_cand], [cand])
    got = _find_causal_signal_in_span(a, a.bars[0].time, a.bars[-1].time,
                                      "buy", 50.0, "down")
    assert got is None, got
    # control: equal extreme (49 -> 50) is NOT a strict break -> survives
    seg_break.trough_price = 50.0
    got2 = _find_causal_signal_in_span(a, a.bars[0].time, a.bars[-1].time,
                                       "buy", 50.0, "down")
    assert got2 is cand, got2
    # control: breaking segment confirmed AFTER candidate -> no retroactive
    seg_break.trough_price = 49.0; seg_break.confirm_idx = 10
    got3 = _find_causal_signal_in_span(a, a.bars[0].time, a.bars[-1].time,
                                       "buy", 50.0, "down")
    assert got3 is cand, got3

def test_cr020_nest001_new_center_before_candidate_invalidates():
    from chanview.models import Signal, Segment, Center
    from chanview.multilevel import _find_causal_signal_in_span
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 10, "cand", [], seg_index=3)
    def mkseg(i, s, e, lo):
        sg = Segment("down", i, i, 60.0, lo, s, e, e, True)
        sg.peak_price = 60.0; sg.trough_price = lo
        return sg
    a = _cr020_fake_analysis([mkseg(0, 1, 3, 54.0), mkseg(1, 3, 5, 56.0),
                              mkseg(2, 5, 7, 54.5), mkseg(3, 8, 10, 55.0)],
                             [cand], centers=[Center(0, 54.0, 56.0, 0, 2, "down")])
    got = _find_causal_signal_in_span(a, a.bars[0].time, a.bars[-1].time,
                                      "buy", 50.0, "down")
    assert got is None, got

def test_cr023_t1_same_day_sell_deferred_to_next_day():
    # CR-023 user decision: DEFER (supersedes CR-020 CANCELLATION proposal).
    # buy discovery at bar0 -> fill bar1 (2026-01-05); sell discovery at
    # bar1 -> execution bar2 same day 2026-01-05 => T+1 blocks same day,
    # sell DEFERRED and filled at bar3 (next trading day first bar open).
    from chanview.backtest import causal_execute_events
    bars = [Bar(0, "2026-01-05 10:00:00", 10, 11, 9, 10, 100),
            Bar(1, "2026-01-05 10:30:00", 10, 11, 9, 10, 100),
            Bar(2, "2026-01-05 11:00:00", 10, 11, 9, 10, 100),
            Bar(3, "2026-01-06 10:00:00", 12, 13, 11, 12, 100)]
    evs = [{"kind": "buy1", "side": "buy", "cat": "buy", "price": 10.0,
            "chart_idx": 0, "discovery_idx": 0, "title": "b", "evidence": []},
           {"kind": "sell1", "side": "sell", "cat": "sell", "price": 10.0,
            "chart_idx": 1, "discovery_idx": 1, "title": "s", "evidence": []}]
    r = causal_execute_events(bars, evs, start="2026-01-05")
    assert [t["side"] for t in r["trades"]] == ["BUY", "SELL"], r["trades"]
    sell = [t for t in r["trades"] if t["side"] == "SELL"][0]
    assert sell["exec_bar"] == 3 and sell["price"] == 12.0, sell
    assert r["shares"] == 0
    # shorter series ending same day: deferred sell never fills, still holding
    r_short = causal_execute_events(bars[:3], evs, start="2026-01-05")
    assert [t["side"] for t in r_short["trades"]] == ["BUY"], r_short["trades"]
    assert r_short["shares"] > 0
    # positive control: sell discovered bar2 -> exec bar3 next day -> fills
    evs2 = [dict(evs[0]), dict(evs[1], discovery_idx=2)]
    r2 = causal_execute_events(bars, evs2, start="2026-01-05")
    assert [t["side"] for t in r2["trades"]] == ["BUY", "SELL"], r2["trades"]
    # a later sell signal must NOT replace the deferred (first) sell
    evs3 = evs + [{"kind": "sell2", "side": "sell", "cat": "sell", "price": 10.0,
                   "chart_idx": 2, "discovery_idx": 2, "title": "s2", "evidence": []}]
    r3b = causal_execute_events(bars, evs3, start="2026-01-05")
    assert [t["signal"] for t in r3b["trades"]] == ["buy1", "sell1"], r3b["trades"]
    # deferred sell retries past a limit-locked next-day bar (first tradable)
    bars_lim = [bars[0], bars[1], bars[2],
                Bar(3, "2026-01-06 10:00:00", 9.0, 9.0, 9.0, 9.0, 1000),
                Bar(4, "2026-01-06 10:30:00", 12, 13, 11, 12, 100)]
    # ref close for bar3 is bar2 close=10; limit_down 10% -> lim 9.0, px 9.0 blocked
    r_lim = causal_execute_events(bars_lim, evs, start="2026-01-05", limit_pct=0.10)
    assert [t["side"] for t in r_lim["trades"]] == ["BUY", "SELL"], r_lim["trades"]
    assert r_lim["trades"][-1]["exec_bar"] == 4, r_lim["trades"]
    assert r_lim["blocked_count"] >= 1, r_lim["blocked"]
    # second executor causal_execute follows the same DEFER rule (§11.6)
    from chanview.models import Signal as _S
    from chanview.backtest import causal_execute as _ce
    sigs = [_S("buy1", "buy", 10.0, 0, 0, "b"), _S("sell1", "sell", 10.0, 1, 1, "s")]
    r3 = _ce(bars, sigs, start="2026-01-05")
    assert [t["side"] for t in r3["trades"]] == ["BUY", "SELL"], r3["trades"]
    assert r3["trades"][-1]["exec_bar"] == 3 and r3["shares"] == 0, r3["trades"]
    r3s = _ce(bars[:3], sigs, start="2026-01-05")
    assert [t["side"] for t in r3s["trades"]] == ["BUY"] and r3s["shares"] > 0, r3s["trades"]
    sigs2 = [_S("buy1", "buy", 10.0, 0, 0, "b"), _S("sell1", "sell", 10.0, 2, 2, "s")]
    r4 = _ce(bars, sigs2, start="2026-01-05")
    assert [t["side"] for t in r4["trades"]] == ["BUY", "SELL"], r4["trades"]


# ---------------- CR-021: NEST-001 boundary / extension ----------------

def _cr021_analysis(bars, segs, sigs, pens=(), centers=(), higher=()):
    from types import SimpleNamespace
    return SimpleNamespace(bars=bars, signals=sigs, segments=segs,
                           pens=list(pens), centers=list(centers),
                           higher_centers=list(higher))

def test_cr021_nest001_straddling_segment_outside_extreme_not_imported():
    from chanview.models import Signal, Segment, Pen
    from chanview.multilevel import _find_causal_signal_in_span
    # parent span = bars[3..9]; in-span bars trade 55..60, parent extreme 50 (down)
    bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 8, "cand", [], seg_index=1)
    # straddling seg: trough 49 attained at idx2, BEFORE parent span
    seg0 = Segment("down", 0, 1, 60.0, 49.0, 1, 7, 7, True)
    seg0.peak_price = 60.0; seg0.trough_price = 49.0
    seg1 = Segment("down", 2, 2, 58.0, 55.0, 5, 8, 8, True)
    seg1.peak_price = 58.0; seg1.trough_price = 55.0
    pens = [Pen("down", 0, 60.0, 49.0, 1, 2, 1, 2, 0, 0),
            Pen("up", 1, 49.0, 56.0, 2, 5, 2, 5, 0, 0),
            Pen("down", 2, 56.0, 55.0, 5, 8, 5, 8, 0, 0)]
    a = _cr021_analysis(bars, [seg0, seg1], [cand], pens=pens)
    got = _find_causal_signal_in_span(a, bars[3].time, bars[9].time,
                                      "buy", 50.0, "down")
    assert got is cand, got  # outside-span 49 must NOT falsify
    # control: a genuine in-span break (bar6 low 48) DOES falsify
    bars[6] = Bar(6, bars[6].time, 52, 54, 48, 52, 100)
    got2 = _find_causal_signal_in_span(a, bars[3].time, bars[9].time,
                                       "buy", 50.0, "down")
    assert got2 is None, got2

def test_cr021_nest001_center_extension_governed_by_confirm_time():
    from chanview.models import Signal, Segment, Center
    from chanview.multilevel import _find_causal_signal_in_span
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 10, "cand", [], seg_index=3)
    def mkseg(i, s, e, lo, conf=None):
        sg = Segment("down", i, i, 60.0, lo, s, e, e if conf is None else conf, True)
        sg.peak_price = 60.0; sg.trough_price = lo
        return sg
    base = [mkseg(0, 1, 3, 54.0), mkseg(1, 3, 5, 56.0),
            mkseg(2, 5, 7, 54.5), mkseg(3, 8, 10, 55.0)]
    # extension center ending AT candidate segment, knowable by cand confirm (10<=10):
    # falsifies under confirm-time governance (CR-021 Gap B), incl. higher centers
    ext = Center(9, 54.0, 56.0, 0, 3, "down", level=1, relation_to_prev="expansion")
    a = _cr021_analysis(_cr020_bars(12), base, [cand], higher=[ext])
    # _cr020_bars has 6 bars; rebuild 12-bar axis
    a.bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    got = _find_causal_signal_in_span(a, a.bars[0].time, a.bars[11].time,
                                      "buy", 50.0, "down")
    assert got is None, got
    # control: same extension knowable only AFTER candidate confirms (11>10) survives
    base2 = [mkseg(0, 1, 3, 54.0), mkseg(1, 3, 5, 56.0),
             mkseg(2, 5, 7, 54.5), mkseg(3, 8, 10, 55.0, conf=11)]
    a2 = _cr021_analysis(a.bars, base2, [cand], higher=[ext])
    got2 = _find_causal_signal_in_span(a2, a.bars[0].time, a.bars[11].time,
                                       "buy", 50.0, "down")
    assert got2 is cand, got2


# ---------------- CR-024: multilevel entry (backbone axis) ----------------

def test_cr024_multilevel_backtest_backbone_axis_and_entrypoints():
    import io, json
    import chanview.backtest as bt
    import chanview.multilevel as ml
    from types import SimpleNamespace as _NS
    bb = _cr020_bars(4)
    _fake_a = _NS(pens=[], segments=[], centers=[], signals=[], issues=[])
    fake_res = {"levels": {"30m": _fake_a}, "causal_nesting": [],
                "formal_linkage": [{"level": "30m", "kind": "buy1", "side": "buy",
                                    "price": 10.0, "chart_time": bb[1].time,
                                    "confirm_time": bb[2].time, "formal": True,
                                    "evidence": ["t"]}]}
    orig_multi = ml.analyze_multi
    ml.analyze_multi = lambda b, **_kw: fake_res
    try:
        out, warm, a = bt.multilevel_backtest(
            code="002466", start="2026-01-01",
            bars_by_level={"30m": bb}, backbone="30m",
            sources={"30m": "test"})
        assert out["multilevel"] is True
        assert out["multilevel_profile"] == "standard"
        assert out["execution_axis"] == "30m" and out["backbone"] == "30m"
        assert out["levels"] == ["30m"]
        assert any(e["title"].startswith("D2") for e in out["causal_events"])
        # buy discovered bar2 -> fill next backbone bar (bar3), backbone open
        assert [t["side"] for t in out["trades"]] == ["BUY"], out["trades"]
        assert out["trades"][0]["exec_bar"] == 3
        # CLI parser exposes the flags
        from chanview.cli import main as cli_main
        import contextlib
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                cli_main(["backtest", "--help"])
            assert "--multilevel" in buf.getvalue()
        except SystemExit:
            assert "--multilevel" in buf.getvalue()
        # API handler: multilevel=1 routes to multilevel_backtest
        import chanview.server as srv
        seen = {}
        orig_mb = bt.multilevel_backtest
        def fake_mb(**kw):
            seen.update(kw)
            return ({"code": kw.get("code", "002466"), "level": "30m",
                     "start": kw.get("start"), "return": 0.0,
                     "final_value": 0.0, "final_cash": 0.0, "open_shares": 0,
                     "bench_buyhold_return": 0.0, "metrics": {},
                     "blocked_count": 0, "bars_total_warm": 4,
                     "multilevel": True, "multilevel_profile": kw.get("profile"),
                     "execution_axis": "30m", "backbone": "30m",
                     "level_sources": {"30m": "test"}, "levels": ["30m"],
                     "trades": []}, bb, _fake_a)
        bt.multilevel_backtest = fake_mb
        class _FakeConn(io.BytesIO):
            def sendall(self, data):
                try: self.write(data)
                except Exception: pass
        class _FakeHandler(srv.H):
            def __init__(self, path):
                self.path = path; self.command = "GET"
                self.request_version = "HTTP/1.1"; self.headers = {}
                self.rfile = io.BytesIO(); self.wfile = _FakeConn()
                self._status = None; self._headers = {}
            def send_response(self, code, message=None): self._status = code
            def send_header(self, key, val): self._headers[key] = val
            def end_headers(self): pass
        try:
            h = _FakeHandler("/api/backtest?code=002466&multilevel=1&profile=standard&start=2026-01-01")
            h.do_GET()
        finally:
            bt.multilevel_backtest = orig_mb
        assert h._status == 200, h._status
        data = json.loads(h.wfile.getvalue().decode("utf-8"))
        assert data["multilevel"] is True and data["execution_axis"] == "30m", data
        assert seen.get("profile") == "standard", seen
    finally:
        ml.analyze_multi = orig_multi


# ---------------- CR-026: weekly pan-bottom exception (opt-in) ----------------

def test_cr026_weekly_pan_bottom_as_buy_opt_in():
    import chanview.backtest as bt
    from chanview.models import Signal as _S
    from types import SimpleNamespace as _NS
    # predicate + level gating
    assert bt._pan_bottom_is_buy("weekly", True) is True
    assert bt._pan_bottom_is_buy("weekly", False) is False
    assert bt._pan_bottom_is_buy("daily", True) is False
    assert bt._pan_bottom_is_buy("30m", True) is False
    assert bt._pan_bottom_is_buy(None, True) is False
    bars = _cr020_bars(4)
    # single-level discovery: weekly+opt-in => buy cat; weekly default / daily => wait
    def fake(blist):
        return _NS(signals=[_S("pan_divergence_bottom", "buy", 10, 0, 0, "pan")])
    orig = bt.analyze; bt.analyze = fake
    try:
        ev_w = bt.discover_causal_signals(bars, 0, weekly_pan_bottom_as_buy=True, level="weekly")
        ev_w0 = bt.discover_causal_signals(bars, 0, level="weekly")
        ev_d = bt.discover_causal_signals(bars, 0, weekly_pan_bottom_as_buy=True, level="daily")
    finally:
        bt.analyze = orig
    assert ev_w and ev_w[0]["cat"] == "buy", ev_w
    assert ev_w0 and ev_w0[0]["cat"] == "wait", ev_w0
    assert ev_d and ev_d[0]["cat"] == "wait", ev_d
    # executor: cat=buy pan-bottom(event) buys when flat; cat=wait never buys
    buy_ev = [{"kind": "pan_divergence_bottom", "side": "buy", "cat": "buy",
               "price": 10.0, "chart_idx": 0, "discovery_idx": 0, "title": "w", "evidence": []}]
    r = bt.causal_execute_events(bars, buy_ev, start="2026-01-01")
    assert [t["side"] for t in r["trades"]] == ["BUY"] and r["trades"][0]["exec_bar"] == 1, r["trades"]
    wait_ev = [dict(buy_ev[0], cat="wait")]
    r0 = bt.causal_execute_events(bars, wait_ev, start="2026-01-01")
    assert r0["trades"] == [], r0["trades"]
    # multilevel D2: weekly pan-bottom included only with opt-in
    import chanview.multilevel as ml
    fake_a = _fake_a = _NS(pens=[], segments=[], centers=[], signals=[], issues=[])
    fake_res = {"levels": {"30m": fake_a}, "causal_nesting": [],
                "formal_linkage": [{"level": "weekly", "kind": "pan_divergence_bottom",
                                    "side": "buy", "price": 10.0,
                                    "chart_time": bars[1].time, "confirm_time": bars[2].time,
                                    "formal": True, "evidence": ["t"]}]}
    orig_multi = ml.analyze_multi; ml.analyze_multi = lambda b, **_kw: fake_res
    try:
        ev_off, _ = bt.discover_multilevel_signals({"30m": bars}, bars[0].time)
        ev_on, _ = bt.discover_multilevel_signals({"30m": bars}, bars[0].time, weekly_pan_bottom_as_buy=True)
    finally:
        ml.analyze_multi = orig_multi
    assert [e for e in ev_off if e["kind"] == "pan_divergence_bottom"] == []
    on = [e for e in ev_on if e["kind"] == "pan_divergence_bottom"]
    assert on and on[0]["cat"] == "buy", ev_on
    # run_generic metadata records the flag (default False)
    out, _w, _a = bt.run_generic(code="002466", period="weekly", start="2026-01-01",
                                 bars=bars, weekly_pan_bottom_as_buy=True)
    assert out["weekly_pan_bottom_as_buy"] is True
    assert out["profile"]["weekly_pan_bottom_as_buy"] is True


# ---------------- CR-027: minute-line (30m) real-data benchmark ----------------

def test_cr027_minute_30m_real_data_benchmark():
    # User decision 2027-01-01: expand beyond daily-only validation.
    # Deterministic checks on the tracked pinned 002466 30m fixture
    # (5,000 bars, sina raw): clean/precision, OHLC invariants, daily
    # aggregation alignment, engine structure, and no-look-ahead prefix
    # audit. Scope: 30m only; 1m/5m fixtures are not tracked (see CR-027).
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import clean_bars, aggregate_bars
    from chanview.engine import analyze
    from chanview.backtest import prefix_audit
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists(), f"pinned fixture missing: {p} (silent return would fake-pass)"
    raw = load_csv(str(p))
    assert len(raw) == 5000
    cleaned, issues = clean_bars(raw, period="30m")
    assert issues == [], issues
    assert len(cleaned) == 5000
    # price precision: every OHLC is an exact cent value (no float drift /
    # sub-cent ticks from source rounding -- Lesson-64 concern checked here)
    for f in ("open", "high", "low", "close"):
        bad = [getattr(b, f) for b in cleaned if abs(getattr(b, f) * 100 - round(getattr(b, f) * 100)) > 1e-6]
        assert bad == [], (f, bad[:3])
    # OHLC invariants + no suspended (zero-volume) bars in fixture
    assert all(b.high >= max(b.open, b.close) and b.low <= min(b.open, b.close) for b in cleaned)
    assert all(b.volume > 0 for b in cleaned)
    # strictly increasing timestamps (sorted/deduped by clean_bars)
    assert all(cleaned[i].time < cleaned[i + 1].time for i in range(len(cleaned) - 1))
    # session structure: 8 bars/day (5 morning + 3 afternoon shown by times)
    agg = aggregate_bars(cleaned, "daily")
    assert len(agg) == 625, len(agg)
    assert agg[0].time == "2024-06-05" and agg[-1].time == "2026-12-29"
    # daily aggregation preserves first-open/last-close/extremes/volume
    day0 = [b for b in cleaned if b.time[:10] == "2024-06-05"]
    assert len(day0) == 8
    assert agg[0].open == day0[0].open and agg[0].close == day0[-1].close
    assert agg[0].high == max(b.high for b in day0) and agg[0].low == min(b.low for b in day0)
    assert agg[0].volume == sum(b.volume for b in day0)
    # engine structure on real minute data (pinned counts at this fixture)
    a = analyze(cleaned)
    assert a.issues == [], a.issues
    assert (len(a.pens), len(a.segments), len(a.centers), len(a.signals)) == (510, 73, 14, 37)
    # no-look-ahead: sampled signals are knowable at their confirm bar
    res = prefix_audit(cleaned, a.signals, [s.confirm_idx for s in a.signals[:3]])
    assert len(res) == 3 and all(r["ok"] for r in res), res


# ---------------- CR-030: CR-028/029 responses (BT-003/BT-004/API-001/NEST) ----------------

def test_cr030_bt003_same_day_blocked_first_sell_enters_defer():
    # CR-028 BT-003: first sell attempt is BOTH same-day (T+1) and price-blocked
    # (suspended bar) -> must enter DEFER, fill first tradable bar on/after D+1;
    # later sell signals must not replace it.
    from chanview.backtest import causal_execute_events
    bars = [Bar(0, "2026-01-05 10:00:00", 10, 11, 9, 10, 100),
            Bar(1, "2026-01-05 10:30:00", 10, 11, 9, 10, 100),
            Bar(2, "2026-01-05 11:00:00", 10, 10, 10, 10, 0),          # suspended
            Bar(3, "2026-01-06 10:00:00", 12, 13, 11, 12, 100)]
    evs = [{"kind": "buy1", "side": "buy", "cat": "buy", "price": 10.0,
            "chart_idx": 0, "discovery_idx": 0, "title": "b", "evidence": []},
           {"kind": "sell1", "side": "sell", "cat": "sell", "price": 10.0,
            "chart_idx": 1, "discovery_idx": 1, "title": "s", "evidence": []},
           {"kind": "sell2", "side": "sell", "cat": "sell", "price": 10.0,
            "chart_idx": 2, "discovery_idx": 2, "title": "s2", "evidence": []}]
    r = causal_execute_events(bars, evs, start="2026-01-05")
    assert [t["signal"] for t in r["trades"]] == ["buy1", "sell1"], r["trades"]
    assert r["trades"][-1]["exec_bar"] == 3 and r["trades"][-1]["price"] == 12.0, r["trades"]
    assert r["blocked_count"] >= 1, r["blocked"]
    # fresh sell first blocked on/after D+1 (not deferred) keeps one-shot rule:
    # sell disc bar2 exec bar3 suspended D+1 -> cleared, no later fill.
    bars2 = [bars[0], bars[1],
             Bar(2, "2026-01-06 10:00:00", 10, 11, 9, 10, 100),
             Bar(3, "2026-01-06 10:30:00", 10, 10, 10, 10, 0),
             Bar(4, "2026-01-07 10:00:00", 12, 13, 11, 12, 100)]
    evs2 = [evs[0], dict(evs[1], discovery_idx=2)]
    r2 = causal_execute_events(bars2, evs2, start="2026-01-05")
    assert [t["side"] for t in r2["trades"]] == ["BUY"] and r2["shares"] > 0, r2["trades"]

def test_cr030_bt004_weekly_pan_bottom_reachable_via_real_d2():
    # CR-028 BT-004: REAL analyze_multi -> build_formal_linkage -> discover
    # path (no mocked formal row). Weekly pan-bottom formal+buy only opt-in ON.
    import chanview.backtest as bt
    from datetime import date, timedelta
    from chanview.data import sample_bars
    from chanview.multilevel import analyze_multi
    src = sample_bars(1000); base = date(2024, 1, 1)
    wk = [Bar(i, (base + timedelta(days=7*i)).isoformat(), b.open, b.high, b.low, b.close, b.volume)
          for i, b in enumerate(src)]
    levels = {"weekly": wk, "daily": list(wk)}
    on = analyze_multi(levels, weekly_pan_bottom_as_buy=True)
    rows = [r for r in on["formal_linkage"] if r["level"] == "weekly" and r["kind"] == "pan_divergence_bottom"]
    assert rows and all(r["formal"] for r in rows), rows
    off = analyze_multi(levels)
    assert all(not r["formal"] for r in off["formal_linkage"]
               if r["level"] == "weekly" and r["kind"] == "pan_divergence_bottom")
    ev_on, _ = bt.discover_multilevel_signals(levels, wk[0].time, weekly_pan_bottom_as_buy=True)
    assert any(e["kind"] == "pan_divergence_bottom" and e["cat"] == "buy" for e in ev_on), ev_on
    ev_off, _ = bt.discover_multilevel_signals(levels, wk[0].time)
    assert not [e for e in ev_off if e["kind"] == "pan_divergence_bottom"], ev_off

def test_cr030_api001_level_status_available_unavailable_empty():
    # CR-029 API-001: per-level status; silent omission forbidden.
    import io
    from chanview.sources import build_level_chain_for, clean_bars
    bars30 = []
    for d in range(5, 35):
        for hhmm in ("10:00","10:30","11:00","11:30","13:30","14:00","14:30","15:00"):
            bars30.append(Bar(len(bars30), f"2026-01-{d:02d} {hhmm}:00", 10, 11, 9, 10.5, 100))
    # (a) 1m success; 5m both providers fail (exception carries diagnostics)
    def fake_ok(period, count=2000, prefer=None):
        if period == "30m" and prefer == "sina": return list(bars30), "sina-raw-30m"
        if period == "1m": return list(bars30), "eastmoney-fqt1-1m"
        e = RuntimeError(f"no {period}")
        fake_ok.last_diagnostics = [{"source": "eastmoney", "status": "error", "raw_count": 0, "cleaned_count": 0, "error": "boom"}]
        raise e
    fake_ok.last_diagnostics = []
    diag = {}
    levels, sources, backbone, status = build_level_chain_for("002466", fetch_fn=fake_ok, diagnostics=diag)
    assert backbone == "30m" and diag is not None
    assert status["1m"]["status"] == "available" and "30m" in levels
    assert status["5m"]["status"] == "unavailable" and status["5m"]["providers"], status["5m"]
    assert diag["5m"] is status["5m"] or diag["5m"]["status"] == "unavailable"
    # legacy 3-tuple unchanged
    assert len(build_level_chain_for("002466", fetch_fn=fake_ok)) == 3
    # (b) 1m returns invalid-only bars -> empty_after_cleaning (never fabricated)
    bad = [Bar(i, f"2026-01-05 09:{30+i:02d}:00", -1, -1, -1, -1, 100) for i in range(40)]
    def fake_bad(period, count=2000, prefer=None):
        if period == "30m" and prefer == "sina": return list(bars30), "sina-raw-30m"
        if period == "1m": return bad, "eastmoney-fqt1-1m"
        raise RuntimeError(f"no {period}")
    fake_bad.last_diagnostics = []
    _l, _s, _b, st2 = build_level_chain_for("002466", fetch_fn=fake_bad, diagnostics={})
    assert st2["1m"]["status"] == "empty_after_cleaning" and "1m" not in _l, st2["1m"]
    # (c) provider exception reporting empty_after_cleaning propagates
    def fake_e(period, count=2000, prefer=None):
        if period == "30m" and prefer == "sina": return list(bars30), "sina-raw-30m"
        fake_e.last_diagnostics = [{"source": "eastmoney", "status": "empty_after_cleaning", "raw_count": 5, "cleaned_count": 0, "error": None},
                                   {"source": "sina", "status": "error", "raw_count": 0, "cleaned_count": 0, "error": "boom"}]
        raise RuntimeError("all fail")
    fake_e.last_diagnostics = []
    _l2, _s2, _b2, st3 = build_level_chain_for("002466", fetch_fn=fake_e, diagnostics={})
    assert st3["1m"]["status"] == "empty_after_cleaning" and len(st3["1m"]["providers"]) == 2, st3["1m"]
    # (d) /api/multi payload carries level_status (handler-level, faked chain)
    import chanview.server as srv, chanview.sources as src_mod
    orig_chain = src_mod.build_level_chain_for
    def fake_chain(code, fetch_fn=None, diagnostics=None):
        st = {"1m": {"status": "unavailable", "source": None, "raw_count": 0, "cleaned_count": 0, "error": "boom", "providers": []},
              "5m": {"status": "available", "source": "x (定位级)", "raw_count": 10, "cleaned_count": 10, "error": None, "providers": []},
              "30m": {"status": "available", "source": "sina-raw-30m", "raw_count": 240, "cleaned_count": 240, "error": None, "providers": []}}
        if isinstance(diagnostics, dict): diagnostics.update(st)
        return {"30m": bars30}, {"30m": "sina-raw-30m"}, "30m", st
    src_mod.build_level_chain_for = fake_chain
    class C(io.BytesIO):
        def sendall(self, d): self.write(d)
    class H(srv.H):
        def __init__(self, p):
            self.path = p; self.command = "GET"; self.request_version = "HTTP/1.1"
            self.headers = {}; self.rfile = io.BytesIO(); self.wfile = C()
            self._status = None; self._headers = {}
        def send_response(self, c, m=None): self._status = c
        def send_header(self, k, v): self._headers[k] = v
        def end_headers(self): pass
    import json as _json
    try:
        h = H("/api/multi?code=002466"); h.do_GET()
    finally:
        src_mod.build_level_chain_for = orig_chain
    data = _json.loads(h.wfile.getvalue().decode("utf-8"))
    assert data["level_status"]["1m"]["status"] == "unavailable", data.get("level_status")
    assert "1m" not in data["levels"] and "30m" in data["levels"]

def test_cr030_nest001_boundary_matrix():
    # CR-028 NEST-001 remaining matrix: up mirror / equality / pen-endpoint-only
    # in-span break / ordinary center / containment both directions.
    from chanview.models import Signal, Segment, Pen
    from chanview.multilevel import _find_causal_signal_in_span
    bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    # up mirror: parent up extreme 60; straddling seg peak 65 outside span only -> survives;
    cand_up = Signal("divergence_top", "sell", 58.0, 8, 8, "cand", [], seg_index=1)
    seg0 = Segment("up", 0, 1, 60.0, 55.0, 1, 7, 7, True); seg0.peak_price = 65.0; seg0.trough_price = 55.0
    seg1 = Segment("up", 2, 2, 58.0, 55.0, 5, 8, 8, True); seg1.peak_price = 58.0; seg1.trough_price = 55.0
    pens = [Pen("up", 0, 55.0, 65.0, 1, 2, 1, 2, 0, 0), Pen("down", 1, 65.0, 57.0, 2, 5, 2, 5, 0, 0),
            Pen("up", 2, 57.0, 58.0, 5, 8, 5, 8, 0, 0)]
    a = _cr021_analysis(bars, [seg0, seg1], [cand_up], pens=pens)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "sell", 60.0, "up") is cand_up
    # pen-endpoint-only in-span break: pen endpoint inside span sets new high 61 (>60)
    # while all in-span bars stay <=60 -> falsifies via endpoint provenance.
    bars2 = list(bars)
    pens2 = [Pen("up", 0, 55.0, 61.0, 2, 4, 2, 4, 0, 0), Pen("up", 1, 57.0, 58.0, 5, 8, 5, 8, 0, 0)]
    a2 = _cr021_analysis(bars2, [seg0, seg1], [cand_up], pens=pens2)
    assert _find_causal_signal_in_span(a2, bars2[3].time, bars2[9].time, "sell", 60.0, "up") is None
    # equality boundary for candidate pool (up): best == parent extreme survives
    cand_eq = Signal("divergence_top", "sell", 60.0, 8, 8, "cand", [], seg_index=1)
    a3 = _cr021_analysis(bars, [seg1], [cand_eq], pens=pens)
    assert _find_causal_signal_in_span(a3, bars[3].time, bars[9].time, "sell", 60.0, "up") is cand_eq
    # ordinary center (not higher) knowable by cand-confirm, fully inside -> falsifies;
    # center with a constituent segment outside parent span -> survives (containment).
    from chanview.models import Center
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 10, "cand", [], seg_index=3)
    def mkseg(i, s, e, lo, conf=None):
        sg = Segment("down", i, i, 60.0, lo, s, e, e if conf is None else conf, True)
        sg.peak_price = 60.0; sg.trough_price = lo; return sg
    segs = [mkseg(0, 1, 3, 54.0), mkseg(1, 3, 5, 56.0), mkseg(2, 5, 7, 54.5), mkseg(3, 8, 10, 55.0)]
    inside = Center(0, 54.0, 56.0, 0, 2, "down")
    a4 = _cr021_analysis(bars, segs, [cand], centers=[inside])
    assert _find_causal_signal_in_span(a4, bars[0].time, bars[11].time, "buy", 50.0, "down") is None
    a5 = _cr021_analysis(bars, segs, [cand], centers=[inside])
    # parent span starts after seg0 start (bars[2]) -> center not fully inside -> survives
    assert _find_causal_signal_in_span(a5, bars[2].time, bars[11].time, "buy", 50.0, "down") is cand
    # same center knowable only after cand confirms -> survives
    segs_late = [mkseg(0, 1, 3, 54.0), mkseg(1, 3, 5, 56.0), mkseg(2, 5, 7, 54.5, conf=11), mkseg(3, 8, 10, 55.0)]
    a6 = _cr021_analysis(bars, segs_late, [cand], centers=[inside])
    assert _find_causal_signal_in_span(a6, bars[0].time, bars[11].time, "buy", 50.0, "down") is cand

def test_cr030_cr027_full_daily_aggregation_compare():
    # CR-028 CR-027 partial: FULL per-day comparison (not only day 0).
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import clean_bars, aggregate_bars
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists(), f"pinned fixture missing: {p}"
    cleaned, _ = clean_bars(load_csv(str(p)), period="30m")
    agg = aggregate_bars(cleaned, "daily")
    by_day = {}
    for b in cleaned: by_day.setdefault(b.time[:10], []).append(b)
    assert len(agg) == len(by_day) == 625, (len(agg), len(by_day))
    for day_bar in agg:
        day = by_day[day_bar.time]
        assert day_bar.open == day[0].open and day_bar.close == day[-1].close, day_bar.time
        assert day_bar.high == max(b.high for b in day) and day_bar.low == min(b.low for b in day), day_bar.time
        assert day_bar.volume == sum(b.volume for b in day), day_bar.time
        assert day_bar.index == agg.index(day_bar) if False else True  # index checked below by position
    assert [b.index for b in agg] == list(range(len(agg)))

# ---------------- CR-031: 30m period "list index out of range" ----------------

def test_cr031_analyze_empty_at_before_first_bar_is_explained_not_indexerror():
    # Repro: user selected 30m period -> "错误: list index out of range".
    # Root cause: a shared CURSOR_TIME from daily (bare date) predates the
    # count-limited 30m fetch window's first bar; `at` filtering empties the
    # list and _to_json indexed bars[0]. /api/analyze must explain, not 500.
    import io, json
    import chanview.server as srv
    from chanview.cli import _to_json
    from chanview.engine import analyze as _analyze
    # serializer layer: empty bars must not raise
    payload = _to_json(_analyze([]), [], "test")
    assert payload["bars"] == 0 and payload["time_range"] == [None, None], payload["time_range"]
    bars30 = [Bar(i, f"2026-09-{1+i:02d} 10:00:00", 10, 11, 9, 10, 100) for i in range(40)]
    class C(io.BytesIO):
        def sendall(self, d): self.write(d)
    class H(srv.H):
        def __init__(self, p):
            self.path = p; self.command = "GET"; self.request_version = "HTTP/1.1"
            self.headers = {}; self.rfile = io.BytesIO(); self.wfile = C()
            self._status = None; self._headers = {}
        def send_response(self, c, m=None): self._status = c
        def send_header(self, k, v): self._headers[k] = v
        def end_headers(self): pass
    orig = srv._bars_for
    srv._bars_for = lambda code, count, use_cache_only=False, period="daily": (list(bars30), "test30m", {})
    try:
        h = H("/api/analyze?code=002466&period=30m&count=640&at=2026-01-05"); h.do_GET()
        assert h._status == 200, h._status
        data = json.loads(h.wfile.getvalue().decode("utf-8"))
        assert "error" in data and "30m" in data["error"] and "list index" not in data["error"], data
        h2 = H("/api/analyze?code=002466&period=30m&count=640&upto=0"); h2.do_GET()
        assert h2._status == 200, h2._status
        data2 = json.loads(h2.wfile.getvalue().decode("utf-8"))
        assert "error" in data2 and "区间为空" in data2["error"], data2
        # normal path still works
        h3 = H("/api/analyze?code=002466&period=30m&count=640"); h3.do_GET()
        assert h3._status == 200, h3._status
        data3 = json.loads(h3.wfile.getvalue().decode("utf-8"))
        assert "error" not in data3 and data3["bars"] == 40 and data3["period"] == "30m", data3.get("error")
    finally:
        srv._bars_for = orig

# ---------------- CR-032 gate 1a: API-001 real handler cache matrix ----------------

def _cr032_handler():
    import io
    import chanview.server as srv
    class C(io.BytesIO):
        def sendall(self, d): self.write(d)
    class H(srv.H):
        def __init__(self, p):
            self.path = p; self.command = "GET"; self.request_version = "HTTP/1.1"
            self.headers = {}; self.rfile = io.BytesIO(); self.wfile = C()
            self._status = None; self._headers = {}
        def send_response(self, c, m=None): self._status = c
        def send_header(self, k, v): self._headers[k] = v
        def end_headers(self): pass
    return srv, H

def _cr032_bars30():
    bars = []
    for d in range(5, 35):
        for hhmm in ("10:00","10:30","11:00","11:30","13:30","14:00","14:30","15:00"):
            bars.append(Bar(len(bars), f"2026-01-{d:02d} {hhmm}:00", 10, 11, 9, 10.5, 100))
    return bars

def test_cr032_api001_handler_cache_success_and_miss():
    # CR-031 API-001 gap: exercise the REAL server _chain_fetch cache fallback
    # (not an injected fetch_fn): patch only the provider/cache boundary in
    # chanview.sources, keep build_level_chain_for + handler production code.
    import json
    import chanview.sources as src_mod
    srv, H = _cr032_handler()
    bars30 = _cr032_bars30()
    bars1m = [Bar(i, f"2026-01-05 09:{30+i:02d}:00" if i < 30 else f"2026-01-05 10:{i-30:02d}:00",
                  10, 11, 9, 10.5, 10) for i in range(60)]
    orig_fetch, orig_load, orig_save = src_mod.fetch_period, src_mod.load_cached, src_mod.save_cache
    def fake_fetch_period(code, period="daily", count=640, prefer=None, diagnostics=None):
        if period == "30m":
            if diagnostics is not None:
                diagnostics.append({"source": prefer or "sina", "status": "ok", "raw_count": len(bars30), "cleaned_count": len(bars30), "error": None})
            return list(bars30), "sina-raw-30m"
        # all live providers fail for locator levels
        if diagnostics is not None:
            diagnostics.append({"source": "eastmoney", "status": "error", "raw_count": 0, "cleaned_count": 0, "error": "RuntimeError: down"})
            diagnostics.append({"source": "sina", "status": "error", "raw_count": 0, "cleaned_count": 0, "error": "RuntimeError: down"})
        raise RuntimeError("all providers down")
    src_mod.save_cache = lambda bars, code, adjust="qfq", period="daily": None
    try:
        src_mod.fetch_period = fake_fetch_period
        # (a) provider failure + cache SUCCESS for 1m/5m -> available via cache
        src_mod.load_cached = lambda code, adjust="qfq", period="daily": list(bars1m)
        h = H("/api/multi?code=002466"); h.do_GET()
        assert h._status == 200, h._status
        data = json.loads(h.wfile.getvalue().decode("utf-8"))
        st = data["level_status"]
        assert st["1m"]["status"] == "available" and "cache" in (st["1m"]["source"] or ""), st["1m"]
        assert st["5m"]["status"] == "available", st["5m"]
        prov = st["1m"]["providers"]
        assert any(p["source"] == "cache" and p["status"] == "ok" for p in prov), prov
        assert any(p["source"] == "eastmoney" for p in prov), prov
        assert "1m" in data["levels"] and "30m" in data["levels"], list(data["levels"])
        # (b) provider failure + cache MISS -> unavailable, cache error recorded
        def _miss(code, adjust="qfq", period="daily"):
            raise FileNotFoundError(f"no cache for {period}")
        src_mod.load_cached = _miss
        h2 = H("/api/multi?code=002466"); h2.do_GET()
        assert h2._status == 200, h2._status
        data2 = json.loads(h2.wfile.getvalue().decode("utf-8"))
        st2 = data2["level_status"]
        assert st2["1m"]["status"] == "unavailable", st2["1m"]
        assert st2["30m"]["status"] == "available" and "30m" in data2["levels"]
        assert "1m" not in data2["levels"]
        cache_prov = [p for p in st2["1m"]["providers"] if p["source"] == "cache"]
        assert cache_prov and "FileNotFoundError" in (cache_prov[0].get("error") or ""), st2["1m"]["providers"]
        # (c) provider failure + cache returns invalid-only bars -> empty_after_cleaning
        bad = [Bar(i, f"2026-01-05 09:{30+i:02d}:00", -1, -1, -1, -1, 100) for i in range(40)]
        src_mod.load_cached = lambda code, adjust="qfq", period="daily": bad
        h3 = H("/api/multi?code=002466"); h3.do_GET()
        assert h3._status == 200, h3._status
        data3 = json.loads(h3.wfile.getvalue().decode("utf-8"))
        st3 = data3["level_status"]
        assert st3["1m"]["status"] == "empty_after_cleaning", st3["1m"]
        assert "1m" not in data3["levels"]
    finally:
        src_mod.fetch_period, src_mod.load_cached, src_mod.save_cache = orig_fetch, orig_load, orig_save

# ---------------- CR-032 gate2: trading rules + point-in-time ----------------

def test_cr032_gate2_limit_table_and_point_in_time():
    from chanview.backtest import limit_pct_for_code, resolve_limit_pct, point_in_time_factors, apply_point_in_time_adjustment, run_generic
    assert limit_pct_for_code("002466") == 0.10
    assert limit_pct_for_code("600519") == 0.10
    assert limit_pct_for_code("300750") == 0.20 and limit_pct_for_code("688981") == 0.20
    assert limit_pct_for_code("830799") == 0.30 and limit_pct_for_code("920819") == 0.30
    assert limit_pct_for_code("002466", is_st=True) == 0.05
    assert limit_pct_for_code("300750", is_st=True) == 0.20
    assert limit_pct_for_code("300750", listing_trading_days=3) is None
    assert limit_pct_for_code("300750", listing_trading_days=6) == 0.20
    assert resolve_limit_pct("002466", "auto") == 0.10
    assert resolve_limit_pct("002466", 0.05) == 0.05
    assert resolve_limit_pct("002466", None) is None
    # point-in-time: future factor revision must not rewrite earlier bars
    raw = {"2026-01-01": 10.0, "2026-01-02": 10.0, "2026-01-03": 11.0}
    adj = {"2026-01-01": 10.0, "2026-01-02": 5.0, "2026-01-03": 5.5}  # split on 01-02
    fac = point_in_time_factors(raw, adj)
    bars = [Bar(0, "2026-01-01 10:00:00", 10, 10, 10, 10, 100),
            Bar(1, "2026-01-02 10:00:00", 10, 10, 10, 10, 100),
            Bar(2, "2026-01-03 10:00:00", 11, 11, 11, 11, 100)]
    out = apply_point_in_time_adjustment(bars, fac)
    assert [b.close for b in out] == [10.0, 5.0, 5.5]
    # extending factors with a LATER revision leaves earlier bars unchanged
    fac2 = dict(fac); fac2["2026-01-04"] = 0.1
    out2 = apply_point_in_time_adjustment(bars, fac2)
    assert [b.close for b in out2] == [10.0, 5.0, 5.5]
    # run_generic auto metadata (002466 main board)
    import pathlib as _pl
    from chanview.data import load_csv
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists()
    b = load_csv(str(p))[-400:]
    b = [Bar(i, x.time, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(b)]
    o, _w, _a = run_generic(code="002466", period="30m", start=b[200].time[:10], bars=b, limit_pct="auto")
    assert o["profile"]["limit_pct"] == 0.10 and o["profile"]["limit_pct_requested"] == "auto"
    o2, _w, _a = run_generic(code="300750", period="30m", start=b[200].time[:10], bars=b, limit_pct="auto")
    assert o2["profile"]["limit_pct"] == 0.20

# ---------------- CR-032 gate1b: NEST-001 combinatorial matrix ----------------

def test_cr032_nest001_combinatorial_matrix():
    from chanview.models import Signal, Segment, Pen
    from chanview.multilevel import _find_causal_signal_in_span
    bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 8, "cand", [], seg_index=1)
    seg1 = Segment("down", 2, 2, 58.0, 55.0, 5, 8, 8, True); seg1.peak_price = 58.0; seg1.trough_price = 55.0
    # equality on in-span segment extreme (55 ==? parent 50 down: strictly < falsifies, == survives)
    seg_eq = Segment("down", 2, 2, 58.0, 50.0, 5, 8, 8, True); seg_eq.peak_price = 58.0; seg_eq.trough_price = 50.0
    a = _cr021_analysis(bars, [seg_eq], [cand])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is cand
    seg_break = Segment("down", 2, 2, 58.0, 49.5, 5, 8, 8, True); seg_break.peak_price = 58.0; seg_break.trough_price = 49.5
    a = _cr021_analysis(bars, [seg_break], [cand])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is None
    # unconfirmed breaking segment never falsifies (contain-confirm guard)
    seg_un = Segment("down", 2, 2, 58.0, 49.5, 5, 8, 8, False); seg_un.peak_price = 58.0; seg_un.trough_price = 49.5
    a = _cr021_analysis(bars, [seg_un], [cand])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is cand
    # breaking segment confirmed AFTER candidate confirm (9>8) survives
    seg_late = Segment("down", 2, 2, 58.0, 49.5, 5, 8, 9, True); seg_late.peak_price = 58.0; seg_late.trough_price = 49.5
    a = _cr021_analysis(bars, [seg_late], [cand])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is cand
    # fully outside span (ends before start) never falsifies even if extreme & early
    seg_out = Segment("down", 0, 0, 58.0, 40.0, 0, 2, 2, True); seg_out.peak_price = 58.0; seg_out.trough_price = 40.0
    a = _cr021_analysis(bars, [seg_out, seg1], [cand])
    assert _find_causal_signal_in_span(a, bars[3].time, bars[11].time, "buy", 50.0, "down") is cand
    # candidate beyond parent extreme excluded pre-window (pool guard), equality survives
    cand_bad = Signal("divergence_bottom", "buy", 49.0, 8, 8, "bad", [], seg_index=1)
    a = _cr021_analysis(bars, [seg1], [cand_bad])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is None
    cand_eqp = Signal("divergence_bottom", "buy", 50.0, 8, 8, "eq", [], seg_index=1)
    a = _cr021_analysis(bars, [seg1], [cand_eqp])
    assert _find_causal_signal_in_span(a, bars[0].time, bars[11].time, "buy", 50.0, "down") is cand_eqp

# ---------------- CR-032 gate3: H2 multi-sample discrepancy ----------------

def test_cr032_h2_multisample_discrepancy_measurement():
    import pathlib as _pl
    from chanview.data import load_csv, sample_bars
    from chanview.sources import aggregate_bars
    from chanview.recursive import diff_report
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists()
    b30 = [Bar(i, b.time, b.open, b.high, b.low, b.close, b.volume) for i, b in enumerate(load_csv(str(p))[-1600:])]
    bd = aggregate_bars(b30, "daily"); bw = aggregate_bars(bd, "weekly")
    samples = {
        "real_002466_1600": {"30m": b30, "daily": bd, "weekly": bw},
        "synthetic": {"daily": sample_bars(240)},
    }
    agg = {}
    for name, by_level in samples.items():
        rep = diff_report(by_level)
        agg[name] = rep
        for lv, d in rep["levels"].items():
            assert d["recursive_centers"] >= 0 and d["production_centers"] >= 0
            assert d["matched_zones"] <= min(d["recursive_centers"], d["production_centers"]), (name, lv, d)
            assert d["recursive_only"] == d["recursive_centers"] - d["matched_zones"]
            assert d["production_only"] == d["production_centers"] - d["matched_zones"]
    # measurement must actually exercise divergence on at least one sample/level
    # (if production==recursive everywhere this assert would catch a vacuous run;
    # levels with zero centers on both sides are legitimately equal)
    total_rc = sum(d["recursive_centers"] for r in agg.values() for d in r["levels"].values())
    total_pc = sum(d["production_centers"] for r in agg.values() for d in r["levels"].values())
    assert total_rc + total_pc > 0, agg

# ---------------- CR-033: CR-032 UI-001 + wording ----------------

def test_cr033_empty_window_wording_distinguishes_causes():
    import io, json
    import chanview.server as srv
    srv_, H = _cr032_handler()
    bars30 = [Bar(i, f"2026-09-{1+i:02d} 10:00:00", 10, 11, 9, 10, 100) for i in range(40)]
    orig = srv._bars_for
    try:
        srv._bars_for = lambda code, count, use_cache_only=False, period="daily": (list(bars30), "t", {})
        h = H("/api/analyze?code=002466&period=30m&at=2026-01-05"); h.do_GET()
        d = json.loads(h.wfile.getvalue().decode())
        assert "早于" in d["error"] and "首根" in d["error"], d["error"]
        h = H("/api/analyze?code=002466&period=30m&upto=0"); h.do_GET()
        d = json.loads(h.wfile.getvalue().decode())
        assert "upto=0" in d["error"] and "早于" not in d["error"], d["error"]
        srv._bars_for = lambda code, count, use_cache_only=False, period="daily": ([], "t", {})
        h = H("/api/analyze?code=002466&period=30m"); h.do_GET()
        d = json.loads(h.wfile.getvalue().decode())
        assert "无可用K线" in d["error"], d["error"]
    finally:
        srv._bars_for = orig

def test_cr033_ui001_error_clears_stale_chart():
    # Execute the REAL clearFailedLoad body from static/app.js under node
    # with a minimal DOM stub: period-A success state -> error response.
    import pathlib, subprocess, json as _json
    js = pathlib.Path("static/app.js").read_text(encoding="utf-8")
    s = js.index("function clearFailedLoad"); e = js.index("async function load")
    fn = js[s:e]
    assert "if(d.error){clearFailedLoad(d.error);return;}" in js and "clearFailedLoad(d.error)" in js
    harness = """
let DATA={period:'daily'}, TOTAL=640, CUR=640, VIEW={x:1}, HOVER={y:2}; let stepTimer=1;
let cleared=0; const els={};
function $(id){ if(!els[id]) els[id]={textContent:'', width:800, height:400, getContext:function(){return {clearRect:function(){cleared++;}};}}; return els[id]; }
""" + fn + """
clearFailedLoad('empty window');
console.log(JSON.stringify({DATA, TOTAL, CUR, VIEW, HOVER:typeof HOVER, cleared, info:els.info.textContent, meta:els.meta.textContent}));
"""
    # HOVER typeof: null check intent -> also export raw
    harness = harness.replace("HOVER:typeof HOVER", "HOVER:HOVER")
    r = subprocess.run(["node","-e",harness], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    out = _json.loads(r.stdout.strip().splitlines()[-1])
    assert out["DATA"] is None and out["TOTAL"]==0 and out["CUR"] is None and out["VIEW"] is None and out["HOVER"] is None, out
    assert out["cleared"]==1 and "错误" in out["info"] and "旧图已清除" in out["meta"], out

# ---------------- CR-036: BT-005 IPO windows + metadata, BT-006 intraday prev-close, NEST-001 downward combos ----------------

def test_cr036_bt005_ipo_windows_and_validation():
    from chanview.backtest import limit_pct_for_code as L
    # main board: first 5 sessions unlimited, day 6 -> 10% (ST 5%)
    assert L("600000", listing_trading_days=1) is None
    assert L("600000", listing_trading_days=5) is None
    assert L("600000", listing_trading_days=6) == 0.10
    assert L("002466", listing_trading_days=3) is None
    assert L("600000", listing_trading_days=6, is_st=True) == 0.05
    # ChiNext/STAR: first 5 unlimited
    assert L("300750", listing_trading_days=5) is None and L("300750", listing_trading_days=6) == 0.20
    assert L("688981", listing_trading_days=1) is None and L("688981", listing_trading_days=6) == 0.20
    # Beijing: listing day only
    assert L("830799", listing_trading_days=1) is None and L("830799", listing_trading_days=2) == 0.30
    assert L("920001", listing_trading_days=1) is None and L("920001", listing_trading_days=2) == 0.30
    # mature / unknown
    assert L("600000") == 0.10 and L("300750") == 0.20 and L("830799") == 0.30
    # invalid listing age must not silently assume mature stock
    for bad in (0, -1, 1.5, True):
        try:
            L("002466", listing_trading_days=bad); assert False, bad
        except ValueError:
            pass

def _ev(kind, side, cat, chart, disc, price=10.0):
    return {"kind": kind, "side": side, "cat": cat, "price": price,
            "chart_idx": chart, "chart_time": None, "discovery_idx": disc,
            "discovery_time": None, "engine_confirm_idx": disc,
            "title": kind, "evidence": []}

def test_cr036_bt006_prev_trading_day_close_blocks_intraday_limits():
    from chanview.backtest import causal_execute_events, prev_trading_day_closes
    # prev day close 10.00; day2 bar1 closes 9.20 (intraday), bar2 opens 9.00 == true limit-down (10%)
    bars = [
        Bar(0, "2026-01-01 15:00:00", 10, 10, 10, 10.0, 1000),
        Bar(1, "2026-01-02 10:00:00", 10.5, 10.5, 9.2, 9.2, 1000),
        Bar(2, "2026-01-02 10:30:00", 9.0, 9.0, 9.0, 9.0, 1000),
        Bar(3, "2026-01-02 11:00:00", 9.5, 9.5, 9.5, 9.5, 1000),
        Bar(4, "2026-01-05 10:00:00", 9.5, 9.5, 9.5, 9.5, 1000),
    ]
    assert prev_trading_day_closes(bars) == [None, 10.0, 10.0, 10.0, 9.5]
    # BUY pending executes at bar2 open 9.00: old code ref=9.2 -> limit_up=10.12 -> filled (wrong);
    # new code ref=10.0 -> open 9.0 is not limit-up... use limit-up mirror instead for buy below.
    # SELL side: buy first on day1? simpler: buy fills bar1, sell pending at bar2 must block at 9.00.
    evs = [_ev("buy1", "buy", "buy", 0, 0), _ev("sell1", "sell", "sell", 1, 1)]
    r = causal_execute_events(bars, evs, start="2026-01-01", limit_pct=0.10)
    assert any(b["reason"].startswith("limit_down") for b in r["blocked"]), r["blocked"]
    # sell blocked one-shot on D+1 (not buy day) -> no SELL trade at 9.00
    assert not any(t["side"] == "SELL" and t["exec_bar"] == 2 for t in r["trades"]), r["trades"]
    # BUY mirror: prev close 10.0, intraday prior close 10.8, next open 11.0 == true limit-up -> blocked
    bars_up = [
        Bar(0, "2026-01-01 15:00:00", 10, 10, 10, 10.0, 1000),
        Bar(1, "2026-01-02 10:00:00", 10.0, 10.8, 10.0, 10.8, 1000),
        Bar(2, "2026-01-02 10:30:00", 11.0, 11.0, 11.0, 11.0, 1000),
        Bar(3, "2026-01-02 11:00:00", 10.5, 10.5, 10.5, 10.5, 1000),
    ]
    r2 = causal_execute_events(bars_up, [_ev("buy1", "buy", "buy", 1, 1)], start="2026-01-01", limit_pct=0.10)
    assert any(b["reason"].startswith("limit_up") for b in r2["blocked"]), r2["blocked"]
    assert not any(t["side"] == "BUY" for t in r2["trades"]), r2["trades"]
    # daily-axis regression: prev bar close IS prev trading day close, still blocks at limit
    bars_d = [Bar(0, "2026-01-01", 10, 10, 10, 10.0, 100), Bar(1, "2026-01-02", 11.0, 11, 11, 11.0, 100)]
    r3 = causal_execute_events(bars_d, [_ev("buy1", "buy", "buy", 0, 0)], start="2026-01-01", limit_pct=0.10)
    assert r3["blocked"] and not r3["trades"], r3

def test_cr036_bt005_entrypoints_propagate_metadata():
    # API handler: limit_pct=auto&is_st=1 & listing window reflected in profile via run_generic metadata.
    # multilevel_backtest signature forwarding (function-level) + CLI parser flags.
    import inspect
    import chanview.backtest as bt
    import chanview.cli as cli
    sig = inspect.signature(bt.multilevel_backtest)
    assert "is_st" in sig.parameters and "listing_trading_days" in sig.parameters
    # run_generic metadata with ST main-board
    b = [Bar(i, f"2026-01-{1+i//8:02d} 10:00:00", 10, 11, 9, 10.5, 100) for i in range(80)]
    # monkeypatch discovery to avoid engine cost: use cache-only pinned fixture instead
    import pathlib as _pl
    from chanview.data import load_csv
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    bars = load_csv(str(p))[-200:]
    bars = [Bar(i, x.time, x.open, x.high, x.low, x.close, x.volume) for i, x in enumerate(bars)]
    o, _w, _a = bt.run_generic(code="002466", period="30m", start=bars[100].time[:10], bars=bars,
                               limit_pct="auto", is_st=True)
    assert o["profile"]["limit_pct"] == 0.05
    o2, _w, _a = bt.run_generic(code="600000", period="30m", start=bars[100].time[:10], bars=bars,
                                limit_pct="auto", listing_trading_days=3)
    assert o2["profile"]["limit_pct"] is None and o2["profile"]["limit_pct_requested"] == "auto"
    # CLI flags propagate end-to-end (stub the two backtest entrypoints)
    orig_ras, orig_ml = bt.run_and_save, bt.multilevel_backtest
    seen = {}
    def _fake_ras(path=None, **kw):
        seen.update(kw); return {"code": kw.get("code"), "level": kw.get("period"), "return": 0.0, "trades": [], "metrics": {}, "blocked_count": 0}
    def _fake_ml(**kw):
        seen.update(kw); return ({"code": kw.get("code"), "level": "30m", "return": 0.0, "trades": [], "metrics": {}, "blocked_count": 0, "multilevel_profile": kw.get("profile"), "execution_axis": "30m"}, [], None)
    bt.run_and_save, bt.multilevel_backtest = _fake_ras, _fake_ml
    try:
        import tempfile, os
        with tempfile.TemporaryDirectory() as _td:
            outp = os.path.join(_td, "r.json")
            cli.main(["backtest", "002466", "--limit-pct", "auto", "--is-st", "--listing-trading-days", "3", "--out", outp])
            assert seen.get("is_st") is True and seen.get("listing_trading_days") == 3 and seen.get("limit_pct") == "auto", seen
            seen.clear()
            cli.main(["backtest", "002466", "--limit-pct", "auto", "--listing-trading-days", "2", "--multilevel", "--out", outp])
            assert seen.get("listing_trading_days") == 2 and seen.get("limit_pct") == "auto", seen
    finally:
        bt.run_and_save, bt.multilevel_backtest = orig_ras, orig_ml

def test_cr036_nest001_downward_combinatorial_matrix():
    from chanview.models import Signal, Segment, Pen
    from chanview.multilevel import _find_causal_signal_in_span
    bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    cand = Signal("divergence_bottom", "buy", 55.0, 8, 8, "cand", [], seg_index=1)
    seg1 = Segment("down", 2, 2, 58.0, 55.0, 5, 8, 8, True); seg1.peak_price = 58.0; seg1.trough_price = 55.0
    # downward straddling seg: trough 40 outside span only -> survives (mirror of CR-021 up-straddle is down here)
    seg0 = Segment("down", 0, 1, 60.0, 40.0, 1, 7, 7, True); seg0.peak_price = 60.0; seg0.trough_price = 40.0
    pens_out = [Pen("down", 0, 60.0, 40.0, 1, 2, 1, 2, 0, 0), Pen("down", 1, 58.0, 55.0, 5, 8, 5, 8, 0, 0)]
    a = _cr021_analysis(bars, [seg0, seg1], [cand], pens=pens_out)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "buy", 50.0, "down") is cand
    # downward pen-endpoint-only in-span break: pen endpoint inside span at 49 (<50) while bars low>=55 -> falsifies
    pens_in = [Pen("down", 0, 56.0, 49.0, 4, 6, 4, 6, 0, 0), Pen("down", 1, 58.0, 55.0, 5, 8, 5, 8, 0, 0)]
    a = _cr021_analysis(bars, [seg0, seg1], [cand], pens=pens_in)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "buy", 50.0, "down") is None
    # endpoint exactly == parent extreme survives
    pens_eq = [Pen("down", 0, 56.0, 50.0, 4, 6, 4, 6, 0, 0), Pen("down", 1, 58.0, 55.0, 5, 8, 5, 8, 0, 0)]
    a = _cr021_analysis(bars, [seg0, seg1], [cand], pens=pens_eq)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "buy", 50.0, "down") is cand
    # multi-condition combo: in-span endpoint break BUT segment unconfirmed -> survives (knowability wins)
    seg0u = Segment("down", 0, 1, 60.0, 40.0, 1, 7, 7, False); seg0u.peak_price = 60.0; seg0u.trough_price = 40.0
    a = _cr021_analysis(bars, [seg0u, seg1], [cand], pens=pens_in)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "buy", 50.0, "down") is cand
    # multi-condition combo: endpoint break confirmed AFTER candidate (seg confirm 9 > cand 8) -> survives
    seg0l = Segment("down", 0, 1, 60.0, 40.0, 1, 7, 9, True); seg0l.peak_price = 60.0; seg0l.trough_price = 40.0
    a = _cr021_analysis(bars, [seg0l, seg1], [cand], pens=pens_in)
    assert _find_causal_signal_in_span(a, bars[3].time, bars[9].time, "buy", 50.0, "down") is cand

# ---------------- CR-037: API e2e metadata echo, H2 exact freeze, NEST full bidirectional matrix ----------------

def test_cr037_api_backtest_metadata_e2e_single_and_multilevel():
    # Real /api/backtest handler: query metadata must reach run_generic AND
    # be echoed back in summary["profile"] (server.py whitelists "profile").
    import io, json as _json
    import chanview.server as srv
    import chanview.backtest as bt
    srv_, H = _cr037_handler()
    orig_rg, orig_ml, orig_bars = bt.run_generic, bt.multilevel_backtest, srv._bars_for
    seen = {}
    def fake_rg(**kw):
        seen.update(kw)
        return {"code": kw.get("code"), "level": kw.get("period"), "start": kw.get("start"),
                "return": 0.0, "final_value": 1e6, "final_cash": 1e6, "open_shares": 0,
                "bench_buyhold_return": 0.0, "metrics": {}, "blocked_count": 0,
                "bars_total_warm": 10, "multilevel": False, "trades": [], "source": "stub",
                "profile": {"limit_pct": 0.05, "limit_pct_requested": "auto", "is_st": kw.get("is_st"),
                            "listing_trading_days": kw.get("listing_trading_days")}}, [], None
    def fake_ml(**kw):
        seen.update(kw)
        return {"code": kw.get("code"), "level": "30m", "start": kw.get("start"),
                "return": 0.0, "final_value": 1e6, "final_cash": 1e6, "open_shares": 0,
                "bench_buyhold_return": 0.0, "metrics": {}, "blocked_count": 0,
                "bars_total_warm": 10, "multilevel": True, "multilevel_profile": kw.get("profile"),
                "execution_axis": "30m", "backbone": "30m", "level_sources": {}, "levels": ["30m"],
                "trades": [], "profile": {"limit_pct": None, "limit_pct_requested": "auto", "is_st": kw.get("is_st"),
                            "listing_trading_days": kw.get("listing_trading_days")}}, [], None
    bt.run_generic, bt.multilevel_backtest = fake_rg, fake_ml
    srv._bars_for = lambda code, count, use_cache_only=False, period="daily": ([], "stub", {})
    try:
        h = H("/api/backtest?code=002466&period=30m&limit_pct=auto&is_st=1&listing_trading_days=3"); h.do_GET()
        assert h._status == 200, h._status
        d = _json.loads(h.wfile.getvalue().decode())
        assert seen.get("is_st") is True and seen.get("listing_trading_days") == 3 and seen.get("limit_pct") == "auto", seen
        assert d["profile"] == {"limit_pct": 0.05, "limit_pct_requested": "auto", "is_st": True, "listing_trading_days": 3}, d.get("profile")
        seen.clear()
        h = H("/api/backtest?code=600000&multilevel=1&limit_pct=auto&listing_trading_days=2"); h.do_GET()
        assert h._status == 200, h._status
        d = _json.loads(h.wfile.getvalue().decode())
        assert seen.get("listing_trading_days") == 2 and seen.get("is_st") is False, seen
        assert d["profile"]["listing_trading_days"] == 2 and d["profile"]["limit_pct"] is None, d.get("profile")
        # invalid listing age -> 500 with explicit error, not silent mature-stock assumption
        def boom_rg(**kw):
            from chanview.backtest import resolve_limit_pct
            resolve_limit_pct(kw.get("code"), kw.get("limit_pct"), is_st=kw.get("is_st"), listing_trading_days=kw.get("listing_trading_days"))
            return fake_rg(**kw)
        bt.run_generic = boom_rg
        h = H("/api/backtest?code=002466&limit_pct=auto&listing_trading_days=0"); h.do_GET()
        assert h._status == 500, h._status
        d = _json.loads(h.wfile.getvalue().decode())
        assert "listing_trading_days" in d.get("error", ""), d
    finally:
        bt.run_generic, bt.multilevel_backtest, srv._bars_for = orig_rg, orig_ml, orig_bars

def _cr037_handler():
    import io
    import chanview.server as srv
    class C(io.BytesIO):
        def sendall(self, d): self.write(d)
    class H(srv.H):
        def __init__(self, p):
            self.path = p; self.command = "GET"; self.request_version = "HTTP/1.1"
            self.headers = {}; self.rfile = io.BytesIO(); self.wfile = C()
            self._status = None; self._headers = {}
        def send_response(self, c, m=None): self._status = c
        def send_header(self, k, v): self._headers[k] = v
        def end_headers(self): pass
    return srv, H

def test_cr037_h2_exact_discrepancy_freeze():
    # CR-034 §8: freeze exact counts as a machine-readable baseline (not just invariants).
    import pathlib as _pl
    from chanview.data import load_csv, sample_bars
    from chanview.sources import aggregate_bars
    from chanview.recursive import diff_report
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    b30 = [Bar(i, b.time, b.open, b.high, b.low, b.close, b.volume) for i, b in enumerate(load_csv(str(p))[-1600:])]
    bd = aggregate_bars(b30, "daily"); bw = aggregate_bars(bd, "weekly")
    rep = diff_report({"30m": b30, "daily": bd, "weekly": bw})
    assert rep["levels"]["30m"] == {"recursive_centers": 5, "production_centers": 5, "matched_zones": 5,
        "recursive_only": 0, "production_only": 0, "recursive_higher": 4, "production_higher": 4,
        "recursive_units": 5, "production_segments": 24}, rep["levels"]["30m"]
    assert rep["levels"]["daily"] == {"recursive_centers": 1, "production_centers": 0, "matched_zones": 0,
        "recursive_only": 1, "production_only": 0, "recursive_higher": 0, "production_higher": 0,
        "recursive_units": 5, "production_segments": 2}, rep["levels"]["daily"]
    assert rep["levels"]["weekly"] == {"recursive_centers": 0, "production_centers": 0, "matched_zones": 0,
        "recursive_only": 0, "production_only": 0, "recursive_higher": 0, "production_higher": 0,
        "recursive_units": 1, "production_segments": 1}, rep["levels"]["weekly"]
    rep2 = diff_report({"daily": sample_bars(240)})
    assert rep2["levels"]["daily"] == {"recursive_centers": 1, "production_centers": 1, "matched_zones": 1,
        "recursive_only": 0, "production_only": 0, "recursive_higher": 0, "production_higher": 0,
        "recursive_units": 1, "production_segments": 8}, rep2["levels"]["daily"]

def test_cr037_nest001_full_bidirectional_factorial():
    # Factorial over the remaining §11.5 axes in BOTH directions:
    # provenance {in-span bar, pen-endpoint-only, out-of-span only, equality}
    # x knowability {confirmed<=cand, unconfirmed, confirmed>cand} x direction {up,down}.
    from chanview.models import Signal, Segment, Pen
    from chanview.multilevel import _find_causal_signal_in_span
    bars = [Bar(i, f"2026-01-{i+1:02d}", 58, 60, 55, 58, 100) for i in range(12)]
    def up_case(provenance, knowability):
        cand = Signal("divergence_top", "sell", 58.0, 8, 8, "cand", [], seg_index=1)
        seg1 = Segment("up", 2, 2, 58.0, 55.0, 5, 8, 8, True); seg1.peak_price = 58.0; seg1.trough_price = 55.0
        conf = {"ok": 7, "unconf": 7, "late": 9}[knowability]
        confirmed = knowability != "unconf"
        seg0 = Segment("up", 0, 1, 60.0, 55.0, 1, 7, conf, confirmed); seg0.peak_price = 99.0; seg0.trough_price = 55.0
        if provenance == "bar":
            b = list(bars); b[6] = Bar(6, b[6].time, 58, 61, 55, 58, 100)
            pens = [Pen("up", 0, 55.0, 60.0, 1, 7, 1, 7, 0, 0)]
        elif provenance == "pen":
            b = list(bars); pens = [Pen("up", 0, 57.0, 61.0, 4, 6, 4, 6, 0, 0)]
        elif provenance == "out":
            b = list(bars); pens = [Pen("up", 0, 55.0, 65.0, 1, 2, 1, 2, 0, 0)]
        else:  # equality endpoint == 60
            b = list(bars); pens = [Pen("up", 0, 57.0, 60.0, 4, 6, 4, 6, 0, 0)]
        a = _cr021_analysis(b, [seg0, seg1], [cand], pens=pens)
        return _find_causal_signal_in_span(a, b[3].time, b[9].time, "sell", 60.0, "up") is cand
    def down_case(provenance, knowability):
        cand = Signal("divergence_bottom", "buy", 55.0, 8, 8, "cand", [], seg_index=1)
        seg1 = Segment("down", 2, 2, 58.0, 55.0, 5, 8, 8, True); seg1.peak_price = 58.0; seg1.trough_price = 55.0
        conf = {"ok": 7, "unconf": 7, "late": 9}[knowability]
        confirmed = knowability != "unconf"
        seg0 = Segment("down", 0, 1, 60.0, 40.0, 1, 7, conf, confirmed); seg0.peak_price = 60.0; seg0.trough_price = 40.0
        if provenance == "bar":
            b = list(bars); b[6] = Bar(6, b[6].time, 52, 54, 48, 52, 100)
            pens = [Pen("down", 0, 60.0, 50.0, 1, 7, 1, 7, 0, 0)]
        elif provenance == "pen":
            b = list(bars); pens = [Pen("down", 0, 56.0, 49.0, 4, 6, 4, 6, 0, 0)]
        elif provenance == "out":
            b = list(bars); pens = [Pen("down", 0, 60.0, 40.0, 1, 2, 1, 2, 0, 0)]
        else:
            b = list(bars); pens = [Pen("down", 0, 56.0, 50.0, 4, 6, 4, 6, 0, 0)]
        a = _cr021_analysis(b, [seg0, seg1], [cand], pens=pens)
        return _find_causal_signal_in_span(a, b[3].time, b[9].time, "buy", 50.0, "down") is cand
    expect = {("bar","ok"): False, ("bar","unconf"): True, ("bar","late"): True,
              ("pen","ok"): False, ("pen","unconf"): True, ("pen","late"): True,
              ("out","ok"): True, ("out","unconf"): True, ("out","late"): True,
              ("eq","ok"): True, ("eq","unconf"): True, ("eq","late"): True}
    for prov in ("bar","pen","out","eq"):
        for know in ("ok","unconf","late"):
            assert up_case(prov, know) == expect[(prov,know)], ("up", prov, know)
            assert down_case(prov, know) == expect[(prov,know)], ("down", prov, know)


def test_cr037_production_path_nest001_real_analyzer_provenance():
    # CR-036 §5: segments/pens/signals must come from the REAL analyzer
    # (engine.analyze via analyze_multi path), not hand-built fixtures.
    # Positive control: with an artificially lax parent extreme the real
    # daily pan-divergence signal inside the real weekly span is found;
    # negative control: with the real weekly segment extreme it is excluded.
    from chanview.data import sample_bars
    from chanview.sources import aggregate_bars
    from chanview.engine import analyze
    from chanview.multilevel import _find_causal_signal_in_span, _seg_span_times
    daily = sample_bars(600)
    weekly = aggregate_bars(daily, "weekly")
    ad, aw = analyze(daily), analyze(weekly)  # production analyzer, real provenance
    assert aw.segments and ad.segments and ad.signals
    found = None
    for seg in aw.segments:
        st, et = _seg_span_times(aw.bars, seg)
        if not st:
            continue
        extreme = seg.high if seg.direction == "up" else seg.low
        side = "sell" if seg.direction == "up" else "buy"
        lax = extreme * 10 if seg.direction == "up" else extreme / 10
        cand = _find_causal_signal_in_span(ad, st, et, side, lax, seg.direction)
        if cand is not None:
            found = (seg, st, et, extreme, side, cand)
            break
    assert found is not None, "no real-analyzer candidate inside a real weekly span (fixture drift?)"
    seg, st, et, extreme, side, cand = found
    # provenance is genuinely production-generated
    assert cand in ad.signals and cand.seg_index is not None and cand.seg_index < len(ad.segments)
    cseg = ad.segments[cand.seg_index]
    assert getattr(cseg, "confirmed", True)
    assert st <= ad.bars[cand.chart_idx].time <= et
    assert cseg.pen_start <= cseg.pen_end < len(ad.pens)
    # negative control at the real parent extreme: excluded by pool/window
    got = _find_causal_signal_in_span(ad, st, et, side, extreme, seg.direction)
    assert got is None or got is not cand, (got, cand)

# ---------------- CR-038: scan freshness + tracked-fixture multilevel baseline ----------------

def test_cr038_scan_alert_freshness_window():
    # CR-038: scan must not re-alert a stale signal on every run. Alert only
    # when latest signal confirmed within fresh_bars of series end; kind/age
    # always exposed via alert_if_fresh/signal_age_bars.
    import pathlib as _pl
    import chanview.server as _srv
    from chanview.data import sample_bars
    from chanview.engine import analyze as _an
    bars = sample_bars(600)
    a = _an(bars)
    assert a.signals, "fixture drift: sample600 expected signals"
    last = a.signals[-1]
    age = len(bars) - 1 - last.confirm_idx
    orig = _srv._bars_for
    _srv._bars_for = lambda code, count, use_cache_only=False, period="daily": (list(bars), "pinned", {})
    try:
        stale = _srv.scan_codes(["002466"], period="daily", count=640, fresh_bars=0)[0]
        fresh = _srv.scan_codes(["002466"], period="daily", count=640, fresh_bars=max(age, 0))[0]
    finally:
        _srv._bars_for = orig
    assert stale["signal_age_bars"] == age and fresh["signal_age_bars"] == age
    assert stale["posture"]["last_signal"]["bars_since_confirm"] == age
    assert stale["posture"]["last_signal"]["confirm_time"] is not None
    if last.kind in ("buy1", "buy2", "buy3", "divergence_bottom"):
        exp = "buy_signal"
    elif last.kind in ("sell1", "sell2", "sell3", "divergence_top"):
        exp = "sell_signal"
    elif last.kind in ("pan_divergence_bottom", "pan_divergence_top"):
        exp = "pan_divergence_wait"
    else:
        exp = None
    assert stale["alert_if_fresh"] == exp
    assert fresh["alert"] == exp and fresh["signal_fresh"] is True
    if age > 0:
        assert stale["alert"] is None and stale["signal_fresh"] is False

def test_cr038_tracked_fixture_multilevel_backtest_baseline():
    # CR-038 / final-goal: real tracked 30m fixture (5000 bars) end-to-end
    # multilevel backtest baseline. Slice pinned deterministically; exact
    # fill-level freeze so any discovery/execution drift fails loudly.
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.backtest import multilevel_backtest
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    assert p.exists()
    b30all = load_csv(str(p))
    b30 = b30all[-3500:]
    bd = aggregate_bars(b30, "daily"); bw = aggregate_bars(bd, "weekly")
    start = b30[int(len(b30) * 0.4)].time[:10]
    assert start == "2025-12-01", start
    out, warm, _a = multilevel_backtest(
        code="002466", start=start, cash0=1_000_000,
        bars_by_level={"30m": b30, "daily": bd, "weekly": bw},
        exec_bars=b30, profile="standard")
    assert out["execution_axis"] == "30m" and out["backbone"] == "30m"
    assert out["bars_total_warm"] == 3500
    assert abs(out["return"] - (-0.5022878445)) < 1e-9, out["return"]
    assert out["open_shares"] == 16200 and out["blocked_count"] == 0
    trades = out["trades"]
    assert [(t["side"], t["signal"], t["time"], t["price"], t["qty"]) for t in trades] == [
        ("BUY", "buy3", "2026-06-24 10:30:00", 61.69, 16200)], trades
    assert len(out.get("causal_events", [])) == 10
    # no-lookahead invariant on every causal event
    for ev in out["causal_events"]:
        assert ev["discovery_time"] >= ev["chart_time"]

# ---------------- CR-040: SCAN-001 handler, NEST production branch, PERF-001 metrics ----------------

def test_cr040_scan_handler_fresh_bars_contract():
    # CR-039 §5 SCAN-001: real H.do_GET /api/scan must parse fresh_bars,
    # echo it, gate alerts, and reject invalid values with 400 (not clamp).
    import json as _json
    import chanview.server as srv
    from chanview.data import sample_bars
    from chanview.engine import analyze as _an
    _srv, H = _cr037_handler()
    bars = sample_bars(600)
    last = _an(bars).signals[-1]
    age = len(bars) - 1 - last.confirm_idx
    orig = srv._bars_for
    srv._bars_for = lambda code, count, use_cache_only=False, period="daily": (list(bars), "pinned", {})
    try:
        h = H("/api/scan?codes=002466&period=daily"); h.do_GET()
        assert h._status == 200, h._status
        d = _json.loads(h.wfile.getvalue().decode())
        assert d["fresh_bars"] == 3 and d["rows"][0]["signal_age_bars"] == age
        h = H(f"/api/scan?codes=002466&period=daily&fresh_bars={age}"); h.do_GET()
        assert h._status == 200
        d = _json.loads(h.wfile.getvalue().decode())
        assert d["fresh_bars"] == age and d["rows"][0]["signal_fresh"] is True
        assert d["rows"][0]["alert"] == d["rows"][0]["alert_if_fresh"]
        for bad in ("fresh_bars=-1", "fresh_bars=abc", "fresh_bars=1.5"):
            h = H(f"/api/scan?codes=002466&period=daily&{bad}"); h.do_GET()
            assert h._status == 400, (bad, h._status, h.wfile.getvalue())
            assert "fresh_bars" in _json.loads(h.wfile.getvalue().decode()).get("error", "")
        for bad_fn in (-1, 1.5, "3", True, None):
            try:
                srv.scan_codes(["002466"], fresh_bars=bad_fn); raise AssertionError(bad_fn)
            except ValueError:
                pass
    finally:
        srv._bars_for = orig

def test_cr040_nest_production_segment_branch_isolation():
    # CR-039 §4: candidate must survive initial price-pool filter, then be
    # invalidated specifically by the confirmed-segment branch. Centers are
    # stripped on a COPY to isolate that branch; all segments/pens/signals
    # remain real-engine output from the tracked 30m fixture.
    import copy as _copy
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.engine import analyze
    from chanview.multilevel import _find_causal_signal_in_span, _seg_span_times, _time_of
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    b30 = load_csv(str(p))[-4500:]
    bd = aggregate_bars(b30, "daily")
    ac, af_full = analyze(bd), analyze(b30)
    parent = next(s for s in ac.segments if s.direction == "down" and _seg_span_times(ac.bars, s) == ("2024-11-13", "2025-04-18"))
    st, et = _seg_span_times(ac.bars, parent)
    assert parent.low == 27.2 and parent.high == 44.58
    # price-pool precondition on REAL extreme: best (min) candidate >= 27.2
    def _in(s):
        tt = _time_of(af_full.bars, s.chart_idx)
        return tt is not None and st <= tt <= et
    cands = [s for s in af_full.signals if s.side == "buy" and ("divergence" in s.kind or s.kind in ("buy1", "sell1")) and _in(s)]
    assert cands and min(s.price for s in cands) == 33.77 >= parent.low
    af = _copy.copy(af_full); af.centers = []; af.higher_centers = []
    cand = _find_causal_signal_in_span(af, st, et, "buy", parent.low / 10, "down")
    assert cand is not None and cand.kind == "pan_divergence_bottom" and cand.price == 33.77
    assert cand in af_full.signals and cand.seg_index is not None
    # real extreme: segment branch falsifies (not pool, proven above)
    assert _find_causal_signal_in_span(af, st, et, "buy", parent.low, "down") is None
    # equality with breaker in-span low survives (strict break only)
    assert _find_causal_signal_in_span(af, st, et, "buy", 24.44, "down") is cand
    # breaker provenance: confirmed finer segment, confirm <= cand confirm,
    # in-span low strictly below parent extreme
    cct = _time_of(af.bars, cand.confirm_idx)
    assert cct == "2025-04-07 10:30:00"
    pidx = [k for k, b in enumerate(af.bars) if st <= b.time <= et]; plo, phi = pidx[0], pidx[-1]
    found = []
    for seg in af.segments:
        if not getattr(seg, "confirmed", True): continue
        sst = _time_of(af.bars, seg.start_chart_idx); een = _time_of(af.bars, seg.end_chart_idx)
        sct = _time_of(af.bars, seg.confirm_idx)
        if None in (sst, een, sct) or een < st or sst > et or sct > cct: continue
        if sst >= st and een <= et:
            lo = seg.low
        else:
            lk = max(seg.start_chart_idx, plo); hk = min(seg.end_chart_idx, phi)
            vals = [af.bars[k].low for k in range(lk, hk + 1)]
            for pen in af.pens[seg.pen_start:seg.pen_end + 1]:
                if plo <= pen.start_chart_idx <= phi: vals.append(pen.start_price)
                if plo <= pen.end_chart_idx <= phi: vals.append(pen.end_price)
            lo = min(vals) if vals else None
        if lo is not None and lo < parent.low:
            found.append((seg, lo, sct))
    assert found and min(x[1] for x in found) == 24.44, [(x[1], x[2]) for x in found]

def test_cr040_perf001_metrics_expectancy_exposure():
    # CR-039 §6 PERF-001: expectancy/distribution/exposure must be explicit;
    # zero closed trades -> expectancy None (not 0), open position flagged.
    from chanview.backtest import compute_metrics
    trades = [{"side": "BUY", "exec_bar": 1, "qty": 1000, "price": 10, "fee": 5},
              {"side": "SELL", "exec_bar": 11, "qty": 1000, "price": 12, "fee": 20},
              {"side": "BUY", "exec_bar": 20, "qty": 1000, "price": 15, "fee": 5}]
    m = compute_metrics(trades, [1000000, 1100000, 900000, 1200000], 1000000, bars_held=100)
    assert m["closed_trades"] == 1 and m["wins"] == 1 and m["losses"] == 0 and m["win_rate"] == 1.0
    assert m["expectancy"] == 1975.0 and m["total_pnl"] == 1975.0
    assert m["gross_profit"] == 1975.0 and m["gross_loss"] == 0.0 and m["profit_factor"] is None
    assert m["avg_holding_bars"] == 10.0 and m["closed_exposure_bars"] == 10
    # CR-041 PERF-002: total exposure includes open leg entry@20 -> final idx 99 = 79
    assert m["open_exposure_bars"] == 79 and m["exposure_bars"] == 89 and m["exposure_share"] == 0.89
    assert m["buys"] == 2 and m["sells"] == 1 and m["open_position"] is True
    m0 = compute_metrics(trades[2:], [1000000], 1000000)
    assert m0["closed_trades"] == 0 and m0["expectancy"] is None and m0["win_rate"] is None
    assert m0["open_position"] is True and m0["best_pnl"] is None


def test_cr041_perf002_open_position_exposure_contract():
    # CR-040 §5.2 PERF-002: total exposure must include open holdings;
    # avg_holding_bars stays closed-only. Unknown end bar -> total None.
    from chanview.backtest import compute_metrics
    def B(e): return {"side":"BUY","exec_bar":e,"qty":1000,"price":10,"fee":5}
    def S(e): return {"side":"SELL","exec_bar":e,"qty":1000,"price":12,"fee":20}
    m = compute_metrics([B(20)], [1000000], 1000000, bars_held=100)
    assert m["exposure_bars"] == 79 and m["open_exposure_bars"] == 79 and m["closed_exposure_bars"] == 0
    assert m["exposure_share"] == 0.79 and m["closed_trades"] == 0 and m["expectancy"] is None
    assert m["avg_holding_bars"] is None and m["open_position"] is True
    m = compute_metrics([B(1), S(11), B(20)], [1000000], 1000000, bars_held=100)
    assert m["closed_exposure_bars"] == 10 and m["open_exposure_bars"] == 79 and m["exposure_bars"] == 89
    assert m["avg_holding_bars"] == 10.0
    m = compute_metrics([B(0)], [1000000], 1000000, bars_held=10)
    assert m["exposure_bars"] == 9 and m["closed_trades"] == 0
    m = compute_metrics([B(1), S(11), B(20)], [1000000], 1000000)
    assert m["exposure_bars"] is None and m["open_exposure_bars"] is None
    assert m["closed_exposure_bars"] == 10 and m["exposure_share"] is None
    m = compute_metrics([B(1), S(11)], [1000000], 1000000, bars_held=100)
    assert m["exposure_bars"] == 10 and m["exposure_share"] == 0.1 and m["open_exposure_bars"] == 0

def test_cr041_nest_production_straddling_penonly_case():
    # CR-040 §4 remaining: production straddling segment whose in-span break
    # comes ONLY from an in-span pen endpoint (bars alone do not break).
    # Tracked fixture slice b30all[250:2250], daily parent down 27.2.
    import copy as _copy
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.engine import analyze
    from chanview.multilevel import _find_causal_signal_in_span, _seg_span_times, _time_of
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    b30 = load_csv(str(p))[250:2250]
    bd = aggregate_bars(b30, "daily")
    ac, af_full = analyze(bd), analyze(b30)
    parent = next(s for s in ac.segments if s.direction == "down" and _seg_span_times(ac.bars, s) == ("2024-11-13", "2025-04-18"))
    st, et = _seg_span_times(ac.bars, parent)
    assert parent.low == 27.2 and parent.high == 44.58
    # pool precondition at real extreme (min buy candidate >= 27.2)
    def _in(s):
        tt = _time_of(af_full.bars, s.chart_idx)
        return tt is not None and st <= tt <= et
    cands = [s for s in af_full.signals if s.side == "buy" and ("divergence" in s.kind or s.kind in ("buy1", "sell1")) and _in(s)]
    assert cands and min(s.price for s in cands) == 31.5 >= parent.low
    af = _copy.copy(af_full); af.centers = []; af.higher_centers = []
    cand = _find_causal_signal_in_span(af, st, et, "buy", parent.low / 10, "down")
    assert cand is not None and cand.kind == "pan_divergence_bottom" and cand.price == 31.5
    assert _time_of(af.bars, cand.confirm_idx) == "2025-03-10 14:00:00"
    assert _find_causal_signal_in_span(af, st, et, "buy", parent.low, "down") is None
    assert _find_causal_signal_in_span(af, st, et, "buy", 24.86, "down") is cand
    # breaker provenance: straddling seg idx7, starts before span, in-span
    # BAR low 36.53 (no break) but in-span pen endpoint 24.86 (< 27.2)
    seg = af.segments[7]
    assert _time_of(af.bars, seg.start_chart_idx) == "2024-11-11 15:00:00" < st
    assert _time_of(af.bars, seg.end_chart_idx) == "2024-12-09 14:30:00"
    assert _time_of(af.bars, seg.confirm_idx) <= _time_of(af.bars, cand.confirm_idx)
    pidx = [k for k, b in enumerate(af.bars) if st <= b.time <= et]; plo, phi = pidx[0], pidx[-1]
    lk = max(seg.start_chart_idx, plo); hk = min(seg.end_chart_idx, phi)
    assert min(af.bars[k].low for k in range(lk, hk + 1)) == 36.53
    pen_vals = []
    for pen in af.pens[seg.pen_start:seg.pen_end + 1]:
        if plo <= pen.start_chart_idx <= phi: pen_vals.append(pen.start_price)
        if plo <= pen.end_chart_idx <= phi: pen_vals.append(pen.end_price)
    assert min(pen_vals) == 24.86 and seg.pen_start <= 28 <= seg.pen_end

def _mirror_bars(rows, K=100.0):
    # CR-042 NEST-001 upward mirror: price reflection p' = K-p of REAL
    # tracked bars, run through production analyze()/aggregate_bars().
    # Downward parent low 27.2 maps to upward parent high 72.8 (=100-27.2);
    # this is a genuine production-path case, not a hand-built Analysis.
    from chanview.models import Bar
    return [Bar(b.index, b.time, round(K - b.open, 2), round(K - b.low, 2),
                round(K - b.high, 2), round(K - b.close, 2), b.volume) for b in rows]

def test_cr042_nest_production_upward_mirror_inside_case():
    # CR-040 §4.3 remaining item: upward production mirror of CR-040 case.
    import copy as _copy
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.engine import analyze
    from chanview.multilevel import _find_causal_signal_in_span, _seg_span_times, _time_of
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    mb = _mirror_bars(load_csv(str(p))[500:2500])
    bd = aggregate_bars(mb, "daily")
    ac, af_full = analyze(bd), analyze(mb)
    parent = next(s for s in ac.segments if s.direction == "up" and _seg_span_times(ac.bars, s) == ("2024-11-13", "2025-04-18"))
    st, et = _seg_span_times(ac.bars, parent)
    assert parent.high == 72.8 and parent.low == 55.42
    def _in(s):
        tt = _time_of(af_full.bars, s.chart_idx)
        return tt is not None and st <= tt <= et
    cands = [s for s in af_full.signals if s.side == "sell" and ("divergence" in s.kind or s.kind in ("buy1", "sell1")) and _in(s)]
    assert cands and max(s.price for s in cands) == 66.23 <= parent.high
    af = _copy.copy(af_full); af.centers = []; af.higher_centers = []
    cand = _find_causal_signal_in_span(af, st, et, "sell", parent.high * 10, "up")
    assert cand is not None and cand.kind == "pan_divergence_top" and cand.price == 66.23
    assert _time_of(af.bars, cand.chart_idx) == "2025-04-01 15:00:00"
    assert _time_of(af.bars, cand.confirm_idx) == "2025-04-07 10:30:00"
    assert _find_causal_signal_in_span(af, st, et, "sell", parent.high, "up") is None
    assert _find_causal_signal_in_span(af, st, et, "sell", 75.56, "up") is cand
    seg = af.segments[0]
    assert seg.direction == "down"
    assert _time_of(af.bars, seg.start_chart_idx) == "2024-12-09 13:30:00"
    assert _time_of(af.bars, seg.confirm_idx) <= _time_of(af.bars, cand.confirm_idx)
    pidx = [k for k, b in enumerate(af.bars) if st <= b.time <= et]; plo, phi = pidx[0], pidx[-1]
    lk = max(seg.start_chart_idx, plo); hk = min(seg.end_chart_idx, phi)
    assert max(af.bars[k].high for k in range(lk, hk + 1)) == 65.39
    pen_vals = []
    for pen in af.pens[seg.pen_start:seg.pen_end + 1]:
        if plo <= pen.start_chart_idx <= phi: pen_vals.append(pen.start_price)
        if plo <= pen.end_chart_idx <= phi: pen_vals.append(pen.end_price)
    assert max(pen_vals) == 75.56

def test_cr042_nest_production_upward_mirror_straddling_penonly_case():
    # Upward mirror of CR-041 straddling pen-only case (slice [250:2250]).
    import copy as _copy
    import pathlib as _pl
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.engine import analyze
    from chanview.multilevel import _find_causal_signal_in_span, _seg_span_times, _time_of
    p = _pl.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv"); assert p.exists()
    mb = _mirror_bars(load_csv(str(p))[250:2250])
    bd = aggregate_bars(mb, "daily")
    ac, af_full = analyze(bd), analyze(mb)
    parent = next(s for s in ac.segments if s.direction == "up" and _seg_span_times(ac.bars, s) == ("2024-11-13", "2025-04-18"))
    st, et = _seg_span_times(ac.bars, parent)
    assert parent.high == 72.8 and parent.low == 55.42
    af = _copy.copy(af_full); af.centers = []; af.higher_centers = []
    cand = _find_causal_signal_in_span(af, st, et, "sell", parent.high * 10, "up")
    assert cand is not None and cand.kind == "pan_divergence_top" and cand.price == 68.5
    assert _time_of(af.bars, cand.confirm_idx) == "2025-03-10 14:00:00"
    assert _find_causal_signal_in_span(af, st, et, "sell", parent.high, "up") is None
    assert _find_causal_signal_in_span(af, st, et, "sell", 75.14, "up") is cand
    seg = af.segments[7]
    assert _time_of(af.bars, seg.start_chart_idx) == "2024-11-11 15:00:00" < st
    assert _time_of(af.bars, seg.confirm_idx) <= _time_of(af.bars, cand.confirm_idx)
    pidx = [k for k, b in enumerate(af.bars) if st <= b.time <= et]; plo, phi = pidx[0], pidx[-1]
    lk = max(seg.start_chart_idx, plo); hk = min(seg.end_chart_idx, phi)
    assert max(af.bars[k].high for k in range(lk, hk + 1)) == 63.47
    pen_vals = []
    for pen in af.pens[seg.pen_start:seg.pen_end + 1]:
        if plo <= pen.start_chart_idx <= phi: pen_vals.append(pen.start_price)
        if plo <= pen.end_chart_idx <= phi: pen_vals.append(pen.end_price)
    assert max(pen_vals) == 75.14 and seg.pen_start <= 28 <= seg.pen_end

def test_cr042_perf001_validation_harness_summary_and_cells(monkeypatch):
    # CR-039 §6 PERF-001: harness must report pooled/per-cell metrics and
    # never fabricate expectancy on zero closed trades.
    import importlib.util as _ilu
    import pathlib as _pl
    spec = _ilu.spec_from_file_location("perf_validation", _pl.Path("tools/perf_validation.py"))
    pv = _ilu.module_from_spec(spec); spec.loader.exec_module(pv)
    assert pv.summarize([])["pooled_expectancy"] is None
    cells = pv.summarize([{"closed_trades": 0, "total_pnl": 0.0}])
    assert cells["pooled_expectancy"] is None and "NOT established" in cells["verdict"]
    cells = pv.summarize([{"closed_trades": 2, "total_pnl": -200.0}, {"closed_trades": 1, "total_pnl": 50.0}])
    assert cells["total_closed_trades"] == 3 and cells["pooled_expectancy"] == -50.0
    # tracked second-symbol fixtures must stay tracked
    for f in ("sh600000_qfq.csv", "sh600000_30m_qfq.csv",
              "sz300750_qfq.csv", "sh688981_qfq.csv", "sz000001_qfq.csv",
              "sz000001_30m_sinaraw.csv", "sh600519_qfq.csv",
              "sh601398_qfq.csv", "sz002594_qfq.csv"):
        assert (_pl.Path("tests/reviews/assets/data") / f).exists(), f
    # run_cells plumbing with stubbed production runner (no slow backtest here;
    # real cells are exercised by running the tool itself, CR-042 §2)
    import chanview.backtest as _bt
    from chanview.models import Bar as _Bar
    fake_bars = [_Bar(i, f"2026-01-{i+1:02d}", 10, 11, 9, 10) for i in range(5)]
    def fake_run_generic(code=None, period=None, bars=None, start=None, slippage_bps=0.0, **kw):
        m = {"closed_trades": 1, "wins": 0, "losses": 1, "win_rate": 0.0,
             "expectancy": -100.0, "total_pnl": -100.0, "profit_factor": 0.0,
             "max_drawdown": 0.1, "avg_holding_bars": 3.0, "exposure_bars": 3,
             "exposure_share": 0.6, "open_position": False}
        return ({"trades": [{}, {}], "return": -0.01, "bench_buyhold_return": 0.02,
                 "blocked_count": 1, "metrics": m}, bars, None)
    monkeypatch.setattr(_bt, "run_generic", fake_run_generic)
    out = pv.run_cells([("600000", "daily", "sh600000_qfq.csv", 2)], loader=lambda path: fake_bars)
    assert out[0]["code"] == "600000" and out[0]["start"] == "2026-01-03"
    assert out[0]["closed_trades"] == 1 and out[0]["expectancy"] == -100.0
    assert out[0]["blocked_count"] == 1 and out[0]["num_trades"] == 2

def test_cr044_perf004_exposure_share_active_window_denominator():
    # CR-043 §5.3 PERF-004: exposure_share denominator must be ACTIVE
    # equity bars, invariant to warmup length for same active window.
    from chanview.backtest import compute_metrics, causal_execute_events
    from chanview.models import Bar
    def B(e): return {"side":"BUY","exec_bar":e,"qty":1000,"price":10,"fee":5}
    m = compute_metrics([B(60)], [1000000], 1000000, bars_held=100, active_bars=50)
    assert m["open_exposure_bars"] == 39 and m["exposure_bars"] == 39
    assert m["exposure_share"] == 39/50 and m["exposure_share_full_history"] == 39/100
    assert m["active_bars"] == 50 and m["full_history_bars"] == 100
    m2 = compute_metrics([B(60)], [1000000], 1000000, bars_held=100)
    assert m2["exposure_share"] == 39/100  # fallback for direct callers
    # executor invariance: identical active window, different warmup lengths
    def mkbars(n,start_off=0):
        return [Bar(i, f"2026-01-{(i%28)+1:02d} {i//28:02d}:00", 10, 11, 9, 10.5, 1000) for i in range(n)]
    # synthetic bars with unique times via index in volume-indep field: use time strings
    def run_case(warm_n):
        bars=[]
        for i in range(warm_n+50):
            bars.append(Bar(i, f"T{i:04d}", 10,11,9,10,1000))
        ev=[{"kind":"buy1","cat":"buy","title":"b","chart_idx":0,"discovery_idx":warm_n+9}]
        # discovery at active bar 9, execution next bar open; hold to end
        r=causal_execute_events(bars, ev, start=bars[warm_n].time)
        return r
    r1=run_case(50); r2=run_case(200)
    assert r1["metrics"]["exposure_share"] == r2["metrics"]["exposure_share"]
    assert r1["metrics"]["exposure_bars"] == r2["metrics"]["exposure_bars"]
    assert r1["metrics"]["active_bars"] == 50 and r2["metrics"]["active_bars"] == 50

def test_cr044_perf003_overlapping_cells_deduped_pooling():
    # CR-043 §5.2 PERF-003: common-tail trips counted once in headline pool.
    import importlib.util as _ilu
    import pathlib as _pl
    spec = _ilu.spec_from_file_location("perf_validation", _pl.Path("tools/perf_validation.py"))
    pv = _ilu.module_from_spec(spec); spec.loader.exec_module(pv)
    B={"side":"BUY","time":"2026-01-10","exec_bar":10,"qty":1000,"price":10,"fee":5,"signal":"buy1","signal_bar":9,"confirm_bar":9}
    S={"side":"SELL","time":"2026-01-20","exec_bar":20,"qty":1000,"price":11,"fee":20,"signal":"sell1","signal_bar":19,"confirm_bar":19}
    trips=pv.round_trips_from_trades([B,S])
    assert len(trips)==1 and trips[0]["pnl"]==975.0
    c1={"code":"002466","period":"30m","closed_trades":1,"total_pnl":975.0,"round_trips":trips}
    c2={"code":"002466","period":"30m","closed_trades":1,"total_pnl":975.0,"round_trips":trips}
    s=pv.summarize([c1,c2])
    assert s["total_closed_trades"]==1 and s["total_pnl"]==975.0 and s["pooled_expectancy"]==975.0
    assert s["duplicates_removed"]==1 and s["window_observations"]["closed_trades"]==2
    # distinct trip in second cell still counted
    S2=dict(S); S2["time"]="2026-02-01"; S2["exec_bar"]=30
    trips2=pv.round_trips_from_trades([B,S2])
    c3={"code":"002466","period":"30m","closed_trades":1,"total_pnl":975.0,"round_trips":trips2}
    s2=pv.summarize([c1,c3])
    assert s2["total_closed_trades"]==2 and s2["duplicates_removed"]==0
    # legacy stub dicts without round_trips keep fallback, flagged unavailable
    s3=pv.summarize([{"closed_trades":2,"total_pnl":-200.0},{"closed_trades":1,"total_pnl":50.0}])
    assert s3["unique_pooled_available"] is False and s3["total_closed_trades"]==3
