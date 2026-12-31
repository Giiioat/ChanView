"""CR-000 定点测试：对应 tests/reviews/CR-000-consolidated-review.md。

口径来自用户裁决（2026-12-30，记录于 CR-000-response.md）：
- CR-001 前三笔须正长重叠，相切不算；
- CR-002 全 unknown/forming 时不得 formal，混合状态为中立合同；
- CR-004 Bar 仅保留 high>=low 硬不变量，OHLC 一致性由 clean_bars 集中校验；
- CR-005 高级别中枢为最新已知姿态（确认后生效，被后续已确认走势取代）；
- CR-007 笔 high/low 保持端点口径，包络仅作诊断字段。
"""
import sys
sys.path.insert(0, ".")
from types import SimpleNamespace

from chanview.models import Bar, Pen


def _pen(i, d, a, b):
    return Pen(d, i, a, b, i * 10, i * 10 + 9, i * 10 + 2, i * 10 + 9, i * 2, i * 2 + 2)


# ---------------------------------------------------------------- CR-001
def test_cr001_first_three_overlap_positive_disjoint_tangency():
    from chanview.engine import _first_three_overlap
    # positive overlap: common [100, 105]
    pos = [_pen(0, "up", 100, 110), _pen(1, "down", 110, 95), _pen(2, "up", 95, 105)]
    assert _first_three_overlap(pos, 0) is True
    # disjoint: common [100, 95] empty
    dis = [_pen(0, "up", 100, 110), _pen(1, "down", 110, 90), _pen(2, "up", 90, 95)]
    assert _first_three_overlap(dis, 0) is False
    # tangency only: common [100, 100] - user ruling: does NOT count
    tan = [_pen(0, "up", 100, 110), _pen(1, "down", 110, 90), _pen(2, "up", 90, 100)]
    assert _first_three_overlap(tan, 0) is False
    # too few pens
    assert _first_three_overlap(pos, 1) is False


def test_cr001_disqualified_candidate_emits_no_segment_at_start():
    from chanview.engine import build_segments
    pens = [_pen(0, "up", 100, 110), _pen(1, "down", 110, 90), _pen(2, "up", 90, 95),
            _pen(3, "down", 95, 85), _pen(4, "up", 85, 130), _pen(5, "down", 130, 90),
            _pen(6, "up", 90, 150), _pen(7, "down", 150, 110)]
    segs = build_segments(pens)
    # start=0 trio is disjoint -> disqualified; no segment may start there,
    # even though a later feature fractal exists in the sequence.
    assert all(s.pen_start != 0 for s in segs)
    # every emitted (non-gap) segment must pass the gate at its own start
    from chanview.engine import _first_three_overlap
    for s in segs:
        assert _first_three_overlap(pens, s.pen_start), vars(s)


def test_cr001_real_series_all_segments_pass_gate():
    import pathlib
    from chanview.data import load_csv, sample_bars
    from chanview.engine import analyze, _first_three_overlap
    for bars in (sample_bars(600),):
        a = analyze(bars)
        for s in a.segments:
            assert _first_three_overlap(a.pens, s.pen_start), vars(s)
    # pinned copies under tests/reviews/assets/data survive a clean checkout
    for rel in ("tests/reviews/assets/data/sz002466_30m_sinaraw.csv",
                "data_cache/sz002466_30m_sinaraw.csv"):
        p = pathlib.Path(rel)
        if p.exists():
            a = analyze(load_csv(str(p)))
            for s in a.segments:
                assert _first_three_overlap(a.pens, s.pen_start), vars(s)
            assert a.issues == [], a.issues[:3]
            break


# ---------------------------------------------------------------- CR-002
def _stub_analysis(nbars=10, signals=(), segments=(), centers=(), trends=(), higher=()):
    bars = [SimpleNamespace(time=f"t{i:02d}") for i in range(nbars)]
    return SimpleNamespace(bars=bars, signals=list(signals), segments=list(segments),
                           centers=list(centers), trends=list(trends), higher_centers=list(higher))


def test_cr002_all_forming_coarse_cannot_be_formal():
    from chanview.multilevel import build_formal_linkage
    sig = SimpleNamespace(kind="buy3", side="buy", price=10.0, chart_idx=5, confirm_idx=5)
    fine = _stub_analysis(signals=[sig])
    coarse = _stub_analysis()  # no centers/trends -> forming at query time
    rows = build_formal_linkage({"30m": fine, "daily": coarse})
    assert len(rows) == 1
    assert rows[0]["coarser_states"][0]["state"] == "forming"
    assert rows[0]["formal"] is False


def test_cr002_mixed_confirmed_plus_forming_contract():
    from chanview.multilevel import build_formal_linkage
    sig = SimpleNamespace(kind="buy3", side="buy", price=10.0, chart_idx=5, confirm_idx=5)
    fine = _stub_analysis(signals=[sig])
    seg = SimpleNamespace(confirm_idx=3, start_chart_idx=0, end_chart_idx=5)
    coarse = _stub_analysis(segments=[seg],
                            trends=[{"type": "trend_up", "seg_range": (0, 0)}],
                            higher=[])
    weekly = _stub_analysis()  # forming -> neutral under the mixed contract
    rows = build_formal_linkage({"30m": fine, "daily": coarse, "weekly": weekly})
    assert len(rows) == 1
    states = [s["state"] for s in rows[0]["coarser_states"]]
    assert states == ["trend_up", "forming"], states
    assert rows[0]["formal"] is True


def test_cr002_all_unknown_or_forming_coarse_cannot_be_formal():
    # CR-002 narrowed contract, mixed unknown+forming variant: a present
    # but trendless coarse level is `forming`, a None level is `unknown`;
    # with no usable coarse state the signal must not be formal.
    from chanview.multilevel import build_formal_linkage
    sig = SimpleNamespace(kind="buy3", side="buy", price=10.0, chart_idx=5, confirm_idx=5)
    fine = _stub_analysis(signals=[sig])
    rows = build_formal_linkage({"30m": fine, "daily": _stub_analysis(), "weekly": None})
    assert len(rows) == 1
    assert [s["state"] for s in rows[0]["coarser_states"]] == ["forming", "unknown"]
    assert rows[0]["formal"] is False


def test_cr002_real_series_no_all_forming_formal():
    import pathlib
    p = pathlib.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    if not p.exists():
        p = pathlib.Path("data_cache/sz002466_30m_sinaraw.csv")
    if not p.exists():
        return
    from chanview.data import load_csv
    from chanview.sources import aggregate_bars
    from chanview.multilevel import analyze_multi
    b30 = load_csv(str(p))
    res = analyze_multi({"30m": b30, "daily": aggregate_bars(b30, "daily"),
                         "weekly": aggregate_bars(aggregate_bars(b30, "daily"), "weekly")})
    for r in res["formal_linkage"]:
        if r["coarser_states"] and all(s["state"] in ("unknown", "forming") for s in r["coarser_states"]):
            assert r["formal"] is False, r


# ---------------------------------------------------------------- CR-004
def test_cr004_bar_hard_invariant_and_cleaning_ownership():
    # hard structural invariant stays at model layer
    try:
        Bar(0, "2026-01-05", 10, 9, 11, 10, 100)
        assert False, "high < low should raise"
    except ValueError:
        pass
    # open outside [low, high] is a carrier-level inconsistency: Bar does not
    # raise (no-op check removed); clean_bars centralizes the drop decision.
    bad = Bar(1, "2026-01-06", 99.0, 11.0, 10.0, 10.5, 100)
    good = Bar(0, "2026-01-05", 10.0, 11.0, 10.0, 10.5, 100)
    from chanview.sources import clean_bars
    out, issues = clean_bars([good, bad], period="daily")
    assert [b.time for b in out] == ["2026-01-05"]
    assert any("invalid" in i for i in issues)
    # boundary values are valid
    Bar(2, "2026-01-07", 10.0, 11.0, 10.0, 11.0, 100)


# ---------------------------------------------------------------- CR-005
def test_cr005_latest_known_posture_lifecycle():
    from chanview.multilevel import level_state_at
    segs = [SimpleNamespace(confirm_idx=10, start_chart_idx=0, end_chart_idx=8),
            SimpleNamespace(confirm_idx=20, start_chart_idx=9, end_chart_idx=18),
            SimpleNamespace(confirm_idx=30, start_chart_idx=19, end_chart_idx=28)]
    a = _stub_analysis(nbars=40, segments=segs,
                       trends=[{"type": "higher_consolidation", "seg_range": (0, 0)},
                               {"type": "trend_up", "seg_range": (1, 1)}],
                       higher=[SimpleNamespace(cid=0, seg_end=0)])
    # before the higher center is confirmed it is not knowable (even though
    # its represented span has begun)
    st = level_state_at(a, "30m", "t05")
    assert st["state"] == "forming" and st["known_higher_center"] is None
    # after confirmation: effective, with provenance
    st = level_state_at(a, "30m", "t15")
    assert st["state"] == "higher_consolidation"
    assert st["state_since_idx"] == 10 and st["known_higher_center"] == 0
    # a later confirmed trend supersedes it (no permanent masking)
    st = level_state_at(a, "30m", "t25")
    assert st["state"] == "trend_up" and st["direction"] == "up"
    assert st["state_since_idx"] == 20
    assert st["known_higher_center"] == 0  # diagnostic provenance retained


def test_cr004_clean_bars_dedup_sort_and_row_drops():
    # Deterministic cleaning ownership beyond the basic invalid-OHLC case:
    # sorting, duplicate-timestamp keep-last, non-finite / non-positive /
    # close-outside-range drops, and still-forming tail removal.
    from chanview.sources import clean_bars
    rows = [
        Bar(0, "2026-01-07", 10.0, 11.0, 9.0, 10.5, 100),
        Bar(1, "2026-01-05", 10.0, 11.0, 9.0, 10.5, 100),   # earlier revision
        Bar(2, "2026-01-06", 10.0, 11.0, 9.0, 10.5, 100),
        Bar(3, "2026-01-05", 20.0, 21.0, 19.0, 20.5, 200),  # keep-last revision
        Bar(4, "2026-01-08", float("inf"), 11.0, 9.0, 10.5, 100),  # non-finite
        Bar(5, "2026-01-09", 10.0, 11.0, 0.0, 10.5, 100),   # non-positive low
        Bar(6, "2026-01-12", 10.0, 11.0, 9.0, 12.0, 100),   # close above high
        Bar(7, "2099-01-05", 10.0, 11.0, 9.0, 10.5, 100),   # still-forming tail
    ]
    out, issues = clean_bars(rows, period="daily")
    assert [(b.index, b.time, b.open) for b in out] == [
        (0, "2026-01-05", 20.0), (1, "2026-01-06", 10.0), (2, "2026-01-07", 10.0)]
    assert any("duplicate" in i for i in issues)
    assert sum("dropped non-finite" in i for i in issues) == 1
    assert sum("dropped invalid" in i for i in issues) == 2
    assert any("still-forming tail" in i for i in issues)


def test_cr005_real_pinned_series_latest_known_posture():
    # Real-data counterpart to the synthetic lifecycle test: on the pinned
    # 002466 30m series the first higher_consolidation becomes knowable
    # exactly at its confirm_idx (494), is superseded by the next higher
    # consolidation at 782, and is not knowable before confirmation.
    import pathlib
    from chanview.data import load_csv
    from chanview.engine import analyze
    from chanview.multilevel import level_state_at
    p = pathlib.Path("tests/reviews/assets/data/sz002466_30m_sinaraw.csv")
    if not p.exists():
        return
    a = analyze(load_csv(str(p)))
    assert a.trends[0]["type"] == "consolidation"
    assert a.trends[1]["type"] == "higher_consolidation" and a.trends[1].get("higher_center") == 0
    ci1 = a.segments[a.trends[1]["seg_range"][1]].confirm_idx
    ci2 = a.segments[a.trends[2]["seg_range"][1]].confirm_idx
    assert (ci1, ci2) == (494, 782), (ci1, ci2)
    st = level_state_at(a, "30m", a.bars[ci1 - 1].time)
    assert st["state"] == "consolidation" and st["known_higher_center"] is None
    st = level_state_at(a, "30m", a.bars[ci1].time)
    assert st["state"] == "higher_consolidation"
    assert st["state_since_idx"] == ci1 and st["known_higher_center"] == 0
    st = level_state_at(a, "30m", a.bars[ci2].time)
    assert st["state"] == "higher_consolidation"
    assert st["state_since_idx"] == ci2 and st["known_higher_center"] == 1


def test_cr001_gate_skipped_skip_log_and_json_payload():
    # Runtime end-to-end visibility: build_segments records the skipped
    # candidate, and the shared server/CLI payload exposes count + detail.
    import json
    from chanview.cli import _to_json
    from chanview.data import sample_bars
    from chanview.engine import analyze, build_segments
    pens = [_pen(0, "up", 100, 110), _pen(1, "down", 110, 90), _pen(2, "up", 90, 95),
            _pen(3, "down", 95, 85), _pen(4, "up", 85, 130), _pen(5, "down", 130, 90),
            _pen(6, "up", 90, 150), _pen(7, "down", 150, 110)]
    log = []
    build_segments(pens, skip_log=log)
    assert log == [{"pen_start": 0, "direction": "up", "common_low": 100, "common_high": 95}]
    bars = sample_bars(20)
    a = analyze(bars)
    a.gate_skipped = log
    payload = _to_json(a, bars, "test")
    assert payload["counts"]["gate_skipped"] == 1
    assert payload["gate_skipped"] == [
        {"pen_start": 0, "direction": "up", "common_low": 100, "common_high": 95}]
    json.dumps(payload)  # must be JSON-serializable for /api/analyze


# ---------------------------------------------------------------- CR-007
def test_cr007_pen_endpoint_unchanged_envelope_diagnostic():
    import pathlib
    from chanview.data import load_csv
    from chanview.engine import analyze
    p = pathlib.Path("tests/reviews/assets/data/sz002466_qfq.csv")
    if not p.exists():
        p = pathlib.Path("data_cache/sz002466_qfq.csv")
    if not p.exists():
        return
    a = analyze(load_csv(str(p)))
    pen = a.pens[24]
    # endpoint definition unchanged (Lesson 65/67)
    assert pen.direction == "down"
    assert pen.high == 30.85 and pen.low == 27.20
    # envelope diagnostic: interior norm-bar low 25.57 exceeds endpoint low
    assert pen.envelope_low == 25.57 and pen.envelope_high == 30.85
    assert pen.has_inside_extreme is True
    # every pen: envelope must contain the endpoint interval
    for q in a.pens:
        assert q.envelope_low <= q.low and q.envelope_high >= q.high
    # synthetic pens default envelope == endpoint interval
    s = _pen(0, "up", 100, 110)
    assert s.envelope_high == s.high and s.envelope_low == s.low
    assert s.has_inside_extreme is False
