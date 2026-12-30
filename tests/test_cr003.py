"""CR-003 定点/表征测试：对应 tests/reviews/CR-003-consolidated-re-review.md。

口径来自用户裁决（2026-12-30，记录于 CR-003-response.md）：
- CR-003 两条第三笔路径先表征（Path A 锚 turn_pen，Path B 锚首破笔 k），
  本轮只锁现状、不改锚点，待 71 课原文核读后另行裁决；
- MIDDLE_PEN 仅概念合同（首破笔不入旧段特征序列），代码无结构化状态；
- CR-007 溯源：env_*_norm_idxs 保留全部达到包络极值的 norm 下标；
- CR-001 跳过可见性：gate_skipped 诊断。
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


# ---------------------------------------------------------------- CR-003 characterization
def test_cr003_path_a_anchor_turn_pen_divergence_up():
    seq = _divergence_up()
    # Path A anchored at turn_pen=2 confirms via pen5 (59), before break pen7.
    assert _reverse_confirm(seq, 2, "up") == ("confirmed", 5)
    segs = build_segments(seq)
    # Characterization (verified by tracing _std_feature arrival order): in
    # this sequence a no-gap feature fractal (pos=1 at pen5) terminates the
    # old segment BEFORE pen7 breaks, so both paths report confirm 59 here.
    # The clean PathA-vs-PathB divergence is locked in test_cr003_path_b_*.
    assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 2, "up", True)
    assert segs[0].confirm_idx == seq[5].end_confirm_idx == 59
    assert segs[1].confirmed is False  # new down candidate remains tail


def test_cr003_path_a_anchor_turn_pen_divergence_down_mirror():
    seq = _divergence_down()
    assert _reverse_confirm(seq, 2, "down") == ("confirmed", 5)
    segs = build_segments(seq)
    assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 2, "down", True)
    assert segs[0].confirm_idx == 59


def test_cr003_path_b_anchor_first_breaking_pen_diverges():
    # Clean divergence: feature fractal avoided until break pen7.
    # Path A anchor turn=4 -> pens[7] (79); Path B anchor k=7 -> pens[9] (99),
    # evaluated first, so build_segments uses 99.
    for seq, d in ((_pathb_up(), "up"), (_mirror(_pathb_up()), "down")):
        assert _reverse_confirm(seq, 4, d) == ("confirmed", 7)
        segs = build_segments(seq)
        assert (segs[0].pen_start, segs[0].pen_end, segs[0].direction, segs[0].confirmed) == (0, 4, d, True)
        assert segs[0].confirm_idx == seq[9].end_confirm_idx == 99
        assert seq[7].end_confirm_idx == 79  # Path A would-be confirm time


def test_cr003_paths_coincide_when_first_reverse_pen_breaks():
    for seq, d in ((_coincide_up(), "up"), (_coincide_down(), "down")):
        assert _reverse_confirm(seq, 2, d) == ("confirmed", 5)
        segs = build_segments(seq)
        assert segs[0].pen_end == 2 and segs[0].confirmed is True
        assert segs[0].confirm_idx == seq[5].end_confirm_idx
        assert segs[1].pen_start == 3 and segs[1].pen_end == 5 and segs[1].confirmed is True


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
    # interior high exceeding endpoint, repeated
    norm2 = [NormBar(11, 9, 0, 0), NormBar(13.5, 12, 1, 1), NormBar(13.5, 12.5, 2, 2),
             NormBar(15, 14, 3, 3)]
    fr2 = [Fractal("bottom", 9, 0, 0, 0), Fractal("top", 15, 3, 3, 3)]
    # note: norm bars 1..2 highs (13.5) below endpoint top (15): envelope==endpoints
    p2 = build_pens(norm2, fr2)[0]
    assert p2.env_high_norm_idxs == (3,) and p2.has_inside_extreme is False
