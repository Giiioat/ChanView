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
    p = pathlib.Path("data_cache/sz002466_30m_sinaraw.csv")
    if p.exists():
        b30 = load_csv(str(p))
    else:
        b30 = sample_bars(600)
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
