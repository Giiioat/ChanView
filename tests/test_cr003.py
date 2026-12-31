"""CR-003 定点测试：对应 tests/reviews/CR-003-consolidated-re-review.md。

口径（2026-12-30 更新，见 CR-004-response.md；CR-004 原文依据确认 P1）：

- 71课第三笔快捷（Path A/B）仅当转折后第一笔自身破坏旧段阈值时可用；
  路径 B 仅 k == turn_pen+1 可用，否则走 67课特征序列路线；
- MIDDLE_PEN 仅概念合同（首破笔不入旧段特征序列），代码无结构化状态；
- CR-007 溯源：env_*_norm_idxs 保留全部达到包络极值的 norm 下标；
- CR-001 跳过可见性：gate_skipped 诊断 + server payload 暴露。

历史表征（cap 79 vs 99 分叉）已由 CR-004 修复取代：下列断言锁定修复后行为。
"""
import sys
sys.path.insert(0, ".")
from chanview.models import Pen, NormBar, Fractal
from chanview.engine import build_segments, _reverse_confirm, build_pens, analyze
from chanview.data import sample_bars


def pen(i, d, a, b):
    return Pen(d, i, a, b, i * 10, i * 10 + 9, i * 10 + 2, i * 10 + 9, i * 2, i * 2 + 2)


def _divergence_up():
    return [pen(0, "up", 100, 110), pen(1, "down", 110, 95), pen(2, "up", 95, 120),
            pen(3, "down", 120, 110), pen(4, "up", 110, 115), pen(5, "down", 115, 105),
            pen(6, "up", 105, 118), pen(7, "down", 118, 90), pen(8, "up", 90, 96),
            pen(9, "down", 96, 80), pen(10, "up", 80, 140), pen(11, "down", 140, 110)]


def _mirror(seq):
    """Exact price-negated mirror: up<->down, prices negated (order flips back)."""
    return [pen(i, "down" if p.direction == "up" else "up",
                -p.start_price, -p.end_price) for i, p in enumerate(seq)]


def _divergence_down():
    return _mirror(_divergence_up())


def _pathb_up():
    # Feature fractal is avoided before the break (pen7); extreme turn is
    # pen4, first breaking pen k=7. Path A (anchor turn=4) would confirm at
    # pens[7] (79); Path B (anchor k=7, k+2=9) confirms at pens[9] (99) and
    # is evaluated first in build_segments.
    return [pen(0, "up", 100, 110), pen(1, "down", 110, 95), pen(2, "up", 95, 120),
            pen(3, "down", 120, 110), pen(4, "up", 110, 125), pen(5, "down", 125, 115),
            pen(6, "up", 115, 124), pen(7, "down", 124, 90), pen(8, "up", 90, 96),
            pen(9, "down", 96, 80)]


def _coincide_up():
    return [pen(0, "up", 100, 110), pen(1, "down", 110, 95), pen(2, "up", 95, 120),
            pen(3, "down", 120, 90), pen(4, "up", 90, 96), pen(5, "down", 96, 85),
            pen(6, "up", 85, 130), pen(7, "down", 130, 90), pen(8, "up", 90, 140)]


def _coincide_down():
    return [pen(0, "down", 120, 110), pen(1, "up", 110, 125), pen(2, "down", 125, 100),
            pen(3, "up", 100, 130), pen(4, "down", 130, 124), pen(5, "up", 124, 135),
            pen(6, "down", 135, 90), pen(7, "up", 90, 130), pen(8, "down", 130, 80)]


def _feature_up():
    return [pen(0, "up", 100, 115), pen(1, "down", 115, 105), pen(2, "up", 105, 125),
            pen(3, "down", 125, 112), pen(4, "up", 112, 135), pen(5, "down", 135, 118),
            pen(6, "up", 118, 128), pen(7, "down", 128, 122), pen(8, "up", 122, 140),
            pen(9, "down", 140, 125), pen(10, "up", 125, 132), pen(11, "down", 132, 120),
            pen(12, "up", 120, 145)]


def _feature_down():
    return _mirror(_feature_up())


def _ce005_up():
    # CR-005 counterexample (Lessons 65/71): S1 100->110, X1 110->105,
    # S2 105->120, X2 120->115, S3(turn) 115->140, X3 140->105, S4 105->135,
    # X4 135->99. L65: bottoms d=[100,105,115,105], tops g=[110,120,140];
    # X2 bottom 115 > g1=110 not broken; X3 bottom 105 <= g1=110 is the
    # earliest breaker and is the first pen from the turning point;
    # X4 (99) breaks X3's end (105) -> new segment established.
    return [pen(0, "up", 100, 110), pen(1, "down", 110, 105), pen(2, "up", 105, 120),
            pen(3, "down", 120, 115), pen(4, "up", 115, 140), pen(5, "down", 140, 105),
            pen(6, "up", 105, 135), pen(7, "down", 135, 99)]


def _case2_up():
    # 67课情形二：有缺口，须反向候选特征序列分型确认。
    # turn_pen=2 (up 105->130); turn+1 pen3 down 130->118 does NOT break
    # under Lesson 65 (eligible tops excluding most recent: [115]; 118<=115
    # false), so the 71课 shortcut precondition is False; confirmation
    # below must come from the feature-sequence route.
    return [pen(0, "up", 100, 115), pen(1, "down", 115, 105), pen(2, "up", 105, 130),
            pen(3, "down", 130, 118), pen(4, "up", 118, 128), pen(5, "down", 128, 115),
            pen(6, "up", 115, 127), pen(7, "down", 127, 118), pen(8, "up", 118, 128)]


# ---------------------------------------------------------------- CR-003 (post CR-005 L65 fix)
def test_cr003_path_a_anchor_turn_pen_divergence_up():
    seq = _divergence_up()
    # seg_start=None: shortcut disabled -> pure feature route aborts at
    # pen10. With seg_start=0 the first post-turn pen3 breaks under L65
    # (eligible tops excluding most recent [110]; 110<=110) and pen5
    # breaks pen3's end -> shortcut confirms at 5.
    assert _reverse_confirm(seq, 2, "up") == ("abort", 10)
    assert _reverse_confirm(seq, 2, "up", seg_start=0) == ("confirmed", 5)
    segs = build_segments(seq)
    assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 2, "up", True)
    assert segs[0].confirm_idx == seq[5].end_confirm_idx == 59
    assert segs[1].confirmed is False  # new down candidate remains tail


def test_cr003_path_a_anchor_turn_pen_divergence_down_mirror():
    seq = _divergence_down()
    assert _reverse_confirm(seq, 2, "down") == ("abort", 10)
    assert _reverse_confirm(seq, 2, "down", seg_start=0) == ("confirmed", 5)
    segs = build_segments(seq)
    assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 2, "down", True)
    assert segs[0].confirm_idx == 59


def test_cr003_path_b_anchor_first_breaking_pen_diverges():
    # _pathb_up under L65 (replaces the CR-004 threshold reading): tops
    # excluding most recent before pen5 are eligible [110,120]; pen5 end
    # 115 <= 120 breaks and pen5 == turn(4)+1 is the earliest breaker, so
    # the 71课 shortcut is legitimately available: pen7 breaks pen5's end
    # -> confirmed at pen7 (79). No re-anchoring at k=7 occurs.
    for seq, d in ((_pathb_up(), "up"), (_mirror(_pathb_up()), "down")):
        assert _reverse_confirm(seq, 4, d) == ("undecided", None)
        assert _reverse_confirm(seq, 4, d, seg_start=0) == ("confirmed", 7)
        segs = build_segments(seq)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 4, d, True)
        assert segs[0].confirm_idx == seq[7].end_confirm_idx == 79
        assert (segs[1].pen_start, segs[1].pen_end, segs[1].confirmed, segs[1].confirm_idx) == (5, 9, False, 99)


def test_cr003_paths_coincide_when_first_reverse_pen_breaks():
    # First post-turn pen breaks under L65 (eligible tops excluding most
    # recent: [110]; pen3 end 90<=110 up / mirrored bottom test): 71课
    # special case, shortcut allowed with seg_start, disabled without.
    for seq, d in ((_coincide_up(), "up"), (_coincide_down(), "down")):
        assert _reverse_confirm(seq, 2, d) == ("abort", 6)  # seg_start=None: shortcut disabled
        assert _reverse_confirm(seq, 2, d, seg_start=0) == ("confirmed", 5)
        segs = build_segments(seq)
        assert segs[0].pen_end == 2 and segs[0].confirmed is True
        assert segs[0].confirm_idx == seq[5].end_confirm_idx == 59
        assert segs[1].pen_start == 3 and segs[1].pen_end == 5 and segs[1].confirmed is True
        assert segs[1].confirm_idx == seq[8].end_confirm_idx == 89


def test_cr005_counterexample_first_pen_breaks_third_pen_confirms():
    # CR-005 section 5 counterexample, both directions: the first pen
    # from the turning point is the earliest L65 breaker, the third pen
    # breaks its endpoint -> old segment ends, new segment starts at it.
    from chanview.engine import _l65_breaks
    for seq, d in ((_ce005_up(), "up"), (_mirror(_ce005_up()), "down")):
        assert not _l65_breaks(seq, 0, 3, d)   # pen3 is NOT a breaker
        assert _l65_breaks(seq, 0, 5, d)       # pen5 IS the earliest breaker
        assert _reverse_confirm(seq, 4, d, seg_start=0) == ("confirmed", 7)
        segs = build_segments(seq)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed, segs[0].confirm_idx) == (0, 4, d, True, 79)
        assert (segs[1].pen_start, segs[1].pen_end, segs[1].direction, segs[1].confirmed) == (5, 7, "down" if d == "up" else "up", False)


def _para7_base():
    # CR-006 counterexample prefix: P5 (140->105) is the earliest L65
    # breaker and first pen from turning point P4; P7 (135->106) lies
    # entirely inside P5's range [105,140] (Lesson 71 para 7 pending).
    return [pen(0, "up", 100, 110), pen(1, "down", 110, 105), pen(2, "up", 105, 120),
            pen(3, "down", 120, 115), pen(4, "up", 115, 140), pen(5, "down", 140, 105),
            pen(6, "up", 105, 135), pen(7, "down", 135, 106)]


def test_cr006_para7_outcome1_later_breaks_middle_end():
    # Outcome 1: later reverse pen P9 (130->100) first breaks P5's end
    # (105) -> new segment established, old segment ends at turn pen.
    for seq, d in ((_para7_base() + [pen(8, "up", 106, 130), pen(9, "down", 130, 100)], "up"),
                   (_mirror(_para7_base() + [pen(8, "up", 106, 130), pen(9, "down", 130, 100)]), "down")):
        assert _reverse_confirm(seq, 4, d, seg_start=0) == ("confirmed", 9)
        segs = build_segments(seq)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed, segs[0].confirm_idx) == (0, 4, d, True, 99)
        assert (segs[1].pen_start, segs[1].pen_end, segs[1].confirmed) == (5, 9, False)


def test_cr006_para7_outcome2_later_breaks_middle_start():
    # Outcome 2: later same-direction pen P8 (106->145) first breaks P5's
    # start (140) -> old segment continues (P5 retroactively included in
    # the old feature sequence per user ruling (a)); no new segment at P5.
    for seq, d in ((_para7_base() + [pen(8, "up", 106, 145), pen(9, "down", 145, 120), pen(10, "up", 120, 150)], "up"),
                   (_mirror(_para7_base() + [pen(8, "up", 106, 145), pen(9, "down", 145, 120), pen(10, "up", 120, 150)]), "down")):
        assert _reverse_confirm(seq, 4, d, seg_start=0) == ("abort", 8)
        segs = build_segments(seq)
        assert len(segs) == 1
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 10, d, False)


def test_cr006_para7_outcome2_restored_pen_observable_effect():
    # CR-007/CR-006 coverage: prove the retroactively restored middle pen
    # (P5) observably changes the standard feature sequence. With P5, the
    # down elements are P1,P3+P5(merged),P7,P9,P11 and P9 is a top fractal
    # with no gap to its predecessor -> Lesson-67 case 1 ends the old
    # segment at turning pen 8 (confirm_idx 119). Without P5, P3+P7 merge
    # instead and the same fractal would be a gapped case 2. Mirrored too.
    from chanview.engine import _FE, _std_feature, _feat_fractal
    tail = [pen(8, "up", 106, 142), pen(9, "down", 142, 132), pen(10, "up", 132, 137),
            pen(11, "down", 137, 120), pen(12, "up", 120, 130)]
    seq = _para7_base() + tail
    elems = [_FE(seq[i].high, seq[i].low, i, i) for i in (1, 3, 5, 7, 9, 11)]
    std = _std_feature(elems, "up")
    assert [(e.high, e.low, e.first_pen, e.last_pen) for e in std] == [
        (110, 105, 1, 1), (120, 105, 3, 5), (135, 106, 7, 7),
        (142, 132, 9, 9), (137, 120, 11, 11)]
    assert _feat_fractal(std, "up") == 3
    for s, d in ((seq, "up"), (_mirror(seq), "down")):
        assert _reverse_confirm(s, 4, d, seg_start=0) == ("abort", 8)
        segs = build_segments(s)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction,
                segs[0].confirmed, segs[0].confirm_idx) == (0, 8, d, True, 119)
        assert (segs[1].pen_start, segs[1].pen_end, segs[1].confirmed) == (9, 11, False)


def _para7_divergent_seq():
    # 19-pen outcome-2 sequence where omitting the restored middle pen P5
    # changes the FINAL segment output (verified negative control): with
    # restoration the old segment ends at pen 8 (confirmed at 139, then a
    # confirmed down segment 9..15); without it the old segment runs to
    # pen 18 unconfirmed. Found by search; truncated to the shortest
    # prefix (19 pens) that already diverges.
    return _para7_base() + [pen(8, "up", 106, 147), pen(9, "down", 147, 142),
            pen(10, "up", 142, 147), pen(11, "down", 147, 130),
            pen(12, "up", 130, 141), pen(13, "down", 141, 122),
            pen(14, "up", 122, 137), pen(15, "down", 137, 121),
            pen(16, "up", 121, 131), pen(17, "down", 131, 128),
            pen(18, "up", 128, 148)]


def test_cr006_para7_outcome2_production_path_spy_and_negative_control():
    # CR-010/CR-011 closure: observe the PRODUCTION build_segments path
    # (spy on _std_feature) proving the restored P5 enters its elems and
    # merges with P3, then prove restoration is necessary by an omission
    # negative control whose final segment output genuinely differs.
    import chanview.engine as eng
    orig = eng._std_feature
    seq = _para7_divergent_seq()
    expected_normal = {
        "up": [(0, 8, "up", True, 139), (9, 15, "down", True, 189), (16, 18, "up", False, 189)],
        "down": [(0, 8, "down", True, 139), (9, 15, "up", True, 189), (16, 18, "down", False, 189)],
    }
    expected_omit = {
        "up": [(0, 18, "up", False, 189)],
        "down": [(0, 18, "down", False, 189)],
    }
    def summarize(segs):
        return [(s.pen_start, s.pen_end, s.direction, s.confirmed, s.confirm_idx) for s in segs]
    for s, d in ((seq, "up"), (_mirror(seq), "down")):
        calls = []
        def spy(elems, seg_dir):
            snap = [(e.high, e.low, e.first_pen, e.last_pen) for e in elems]
            out = orig(elems, seg_dir)
            calls.append((seg_dir, snap, [(e.high, e.low, e.first_pen, e.last_pen) for e in out]))
            return out
        eng._std_feature = spy
        try:
            segs = build_segments(s)
        finally:
            eng._std_feature = orig
        # production-path observation: some call received P5 (first_pen 5)
        # in elems for this segment direction and merged it into the
        # element spanning first_pen 3..last_pen 5.
        assert any(seg_dir == d and any(fp == 5 for (_, _, fp, _) in snap)
                   and (3, 5) in [(fp, lp) for (_, _, fp, lp) in out]
                   for seg_dir, snap, out in calls), calls
        assert summarize(segs) == expected_normal[d]
        # negative control: filtering P5 out of every production
        # _std_feature input must change the final output.
        def omit5(elems, seg_dir):
            return orig([e for e in elems if e.first_pen != 5], seg_dir)
        eng._std_feature = omit5
        try:
            segs_omit = build_segments(s)
        finally:
            eng._std_feature = orig
        assert summarize(segs_omit) == expected_omit[d]
        assert summarize(segs_omit) != summarize(segs)


def test_cr006_para7_equality_is_not_a_break():
    # User ruling: strict break only. Later pen ending exactly at P5's
    # end (105) or start (140) does not resolve the para-7 pending state.
    # CR-007: mirrored (downward) direction asserted as well.
    for tail in ([pen(8, "up", 106, 130), pen(9, "down", 130, 105)],
                 [pen(8, "up", 106, 140), pen(9, "down", 140, 120)]):
        for seq, d in ((_para7_base() + tail, "up"),
                       (_mirror(_para7_base() + tail), "down")):
            assert _reverse_confirm(seq, 4, d, seg_start=0) == ("undecided", None)
            segs = build_segments(seq)
            assert segs[0].confirmed is False and segs[0].pen_end == 4


def test_cr005_equality_break_and_middle_pen_suspension():
    # Equality: pen5 end == eligible top g1 (110<=110) counts as broken.
    from chanview.engine import _l65_breaks
    seq = _ce005_up()
    seq[5] = pen(5, "down", 140, 110)
    assert _l65_breaks(seq, 0, 5, "up") is True
    # Para-7 pending variant: third pen stays inside the middle pen's
    # range (106 > 105): no shortcut confirmation; old segment stays
    # pending and the middle pen is suspended (not merged into the old
    # feature sequence) - observable as both output segments unconfirmed.
    pend = _ce005_up()
    pend[7] = pen(7, "down", 135, 106)
    assert _reverse_confirm(pend, 4, "up", seg_start=0) == ("undecided", None)
    segs = build_segments(pend)
    assert [(s.pen_start, s.pen_end, s.confirmed) for s in segs] == [(0, 4, False), (5, 7, False)]


# ---------------------------------------------------------------- CR-006 transition separation (characterization)
def test_cr006_break_occurrence_not_old_termination_pending():
    # Break pen exists (pen3 passes threshold) but no confirmation follows:
    # old segment is emitted only as unconfirmed tail.
    seq = [pen(0, "up", 100, 110), pen(1, "down", 110, 95), pen(2, "up", 95, 120),
           pen(3, "down", 120, 90), pen(4, "up", 90, 92)]
    segs = build_segments(seq)
    assert len(segs) == 1 and segs[0].pen_end == 2 and segs[0].confirmed is False


def test_cr006_abort_old_segment_continues():
    seq = [pen(0, "up", 100, 110), pen(1, "down", 110, 95), pen(2, "up", 95, 120),
           pen(3, "down", 120, 90), pen(4, "up", 90, 130), pen(5, "down", 130, 110),
           pen(6, "up", 110, 145), pen(7, "down", 145, 120)]
    assert _reverse_confirm(seq, 2, "up") == ("abort", 4)
    segs = build_segments(seq)
    assert len(segs) == 1 and segs[0].pen_end == 6 and segs[0].confirmed is False


def test_cr006_feature_fractal_case1_both_directions():
    # No-gap feature fractal terminates old segment (case1, observed gap=False).
    for seq, d in ((_feature_up(), "up"), (_feature_down(), "down")):
        segs = build_segments(seq)
        assert segs[0].confirmed is True and segs[0].pen_end == 8, [(s.pen_end, s.confirmed) for s in segs]
        assert segs[0].direction == d
        assert segs[0].confirm_idx == seq[11].end_confirm_idx


def test_cr006_feature_fractal_case2_both_directions():
    # CR-004 P2: 67课情形二（有缺口）须反向特征分型确认。
    # _case2_up turn_pen=2; first post-turn pen3 does NOT break under L65,
    # so confirmation cannot come from the 71课 shortcut (disabled without
    # seg_start and precondition False with one) - pure feature route.
    for seq, d in ((_case2_up(), "up"), (_mirror(_case2_up()), "down")):
        assert _reverse_confirm(seq, 2, d) == ("confirmed", 8)
        assert _reverse_confirm(seq, 2, d, seg_start=0) == ("confirmed", 8)
        segs = build_segments(seq)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 2, d, True)
        assert segs[0].confirm_idx == seq[8].end_confirm_idx == 89
        assert (segs[1].pen_start, segs[1].pen_end, segs[1].confirmed) == (3, 5, True)


def test_cr006_pending_tail_excluded_from_signals():
    # CR-004 P2 downstream audit: centers already exclude the unconfirmed
    # tail (engine) and recursive drops unconfirmed tail units; signals
    # must likewise emit nothing for an all-unconfirmed segment list,
    # and no signal may point at an unconfirmed segment on real data.
    from chanview.models import Bar
    from chanview.signals import build_signals
    from chanview.engine import build_centers
    seq = _ce005_up()
    seq[7] = pen(7, "down", 135, 106)  # para-7 pending variant: all unconfirmed
    segs = build_segments(seq)
    assert segs and all(not s.confirmed for s in segs)
    bars = [Bar(i, f"t{i}", 100, 101, 99, 100) for i in range(120)]
    assert build_signals(bars, [], seq, segs, []) == []
    assert build_centers(segs) == []
    a = analyze(sample_bars(600))
    if a.segments and not a.segments[-1].confirmed:
        assert all(s.seg_index is None or a.segments[s.seg_index].confirmed for s in a.signals)


def test_cr006_middle_pen_not_in_old_feature_sequence():
    # Concept-only ruling: no MIDDLE_PEN state in code; characterization is
    # that the first breaking pen (pen3 in coincide case) belongs to neither
    # the old segment (ends pen2) nor old feature elements. It starts the new
    # segment's pen range (3..5) - Path B counting tension recorded in spec §5.
    seq = _coincide_up()
    segs = build_segments(seq)
    assert segs[0].pen_end == 2
    assert segs[1].pen_start == 3


# ---------------------------------------------------------------- CR-001 visibility
def test_cr001_gate_skipped_visibility():
    seq = [pen(0, "up", 10, 20), pen(1, "down", 20, 8), pen(2, "up", 8, 9), pen(3, "down", 9, 7)]
    log = []
    segs = build_segments(seq, skip_log=log)
    assert segs == []
    assert len(log) == 1 and log[0]["pen_start"] == 0
    assert log[0]["common_low"] == 10 and log[0]["common_high"] == 9
    # real series: skipped candidates visible (may be empty), never crash
    a = analyze(sample_bars(600))
    assert isinstance(a.gate_skipped, list)
    for item in a.gate_skipped:
        assert item["common_low"] >= item["common_high"]


# ---------------------------------------------------------------- CR-007 provenance
def test_cr007_build_pens_synthetic_envelope_repeated_extremes():
    norm = [NormBar(30.85, 30.33, 0, 0), NormBar(28, 27, 1, 1),
            NormBar(27.25, 25.57, 2, 2), NormBar(26, 25.57, 3, 3),
            NormBar(27.64, 27.20, 4, 4)]
    fr = [Fractal("top", 30.85, 0, 0, 0), Fractal("bottom", 27.20, 4, 4, 4)]
    pens = build_pens(norm, fr)
    assert len(pens) == 1
    p = pens[0]
    assert p.direction == "down" and p.high == 30.85 and p.low == 27.20  # endpoint unchanged
    assert p.envelope_low == 25.57 and p.envelope_high == 30.85
    assert p.env_low_norm_idxs == (2, 3)  # BOTH repeated extremes preserved
    assert p.env_high_norm_idxs == (0,)
    assert p.has_inside_extreme is True
    # interior high NOT exceeding endpoint: envelope == endpoints
    norm2 = [NormBar(11, 9, 0, 0), NormBar(13.5, 12, 1, 1), NormBar(13.5, 12.5, 2, 2),
             NormBar(15, 14, 3, 3)]
    fr2 = [Fractal("bottom", 9, 0, 0, 0), Fractal("top", 15, 3, 3, 3)]
    p2 = build_pens(norm2, fr2)[0]
    assert p2.env_high_norm_idxs == (3,) and p2.has_inside_extreme is False
    # CR-004 P2: interior high EXCEEDING both endpoint prices, repeated twice
    # (endpoints 9 -> 15, interior bars high 16.0 twice) and interior low
    # below both endpoints, repeated twice. Endpoint interval must stay
    # [9,15] while envelope provenance keeps ALL attaining indices.
    norm3 = [NormBar(11, 9, 0, 0), NormBar(16.0, 12, 1, 1), NormBar(16.0, 7.5, 2, 2),
             NormBar(14, 7.5, 3, 3), NormBar(15, 14, 4, 4)]
    fr3 = [Fractal("bottom", 9, 0, 0, 0), Fractal("top", 15, 4, 4, 4)]
    p3 = build_pens(norm3, fr3)[0]
    assert p3.direction == "up" and p3.high == 15 and p3.low == 9  # endpoint unchanged
    assert p3.envelope_high == 16.0 and p3.envelope_low == 7.5
    assert p3.env_high_norm_idxs == (1, 2)  # both repeated interior highs
    assert p3.env_low_norm_idxs == (2, 3)   # both repeated interior lows
    assert p3.has_inside_extreme is True
