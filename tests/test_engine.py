import sys
sys.path.insert(0, ".")
from chanview.data import sample_bars, parse_csv_text
from chanview.engine import analyze, normalize_bars, find_fractals, build_pens, build_segments, build_centers
from chanview.models import Bar

def bars_from(prices):
    out=[]
    for i,(h,l) in enumerate(prices):
        out.append(Bar(i, f"d{i:03d}", (h+l)/2, h, l, (h+l)/2, 100))
    return out

def test_inclusion_up_takes_max_high_higher_low():
    # 向上: 第2根包含于第1? 构造: 下跌后逆包含处理方向校验已知手工例
    bars=bars_from([(10,5),(12,7),(11,8),(13,9),(15,10),(14,11),(16,13)])
    n=normalize_bars(bars)
    for i in range(1,len(n)):
        a,b=n[i-1],n[i]
        contained=(b.high<=a.high and b.low>=a.low) or (a.high<=b.high and a.low>=b.low)
        assert not contained, f"norm {i-1}/{i} still contained"

def test_inclusion_sequence_no_containment_sample():
    a=analyze(sample_bars(240))
    for i in range(1,len(a.norm)):
        x,y=a.norm[i-1],a.norm[i]
        contained=(y.high<=x.high and y.low>=x.low) or (x.high<=y.high and x.low>=y.low)
        assert not contained

def test_fractal_definition_on_flat_sequence():
    # rises 3 bars then falls: middle must be top fractal
    bars=bars_from([(10,8),(11,9),(13,11),(12,10),(11,9),(10,8)])
    n=normalize_bars(bars); fr=find_fractals(n)
    assert any(f.kind=="top" and abs(f.price-13)<1e-9 for f in fr), fr

def test_pens_alternate_and_min_length():
    a=analyze(sample_bars(240))
    assert a.pens
    for i in range(1,len(a.pens)):
        assert a.pens[i].direction!=a.pens[i-1].direction
    for p in a.pens:
        assert p.end_norm_idx-p.start_norm_idx>=2

def test_segments_min_three_pens_and_alternate():
    a=analyze(sample_bars(240))
    assert len(a.segments)>=3
    for s in a.segments:
        assert s.pen_end-s.pen_start+1>=3, vars(s)
        assert s.high>=s.low
    for i in range(1,len(a.segments)):
        assert a.segments[i].direction!=a.segments[i-1].direction
        assert a.segments[i].pen_start==a.segments[i-1].pen_end+1

def test_no_lookahead_prefix_invariance():
    # 已确认线段/中枢在截断后不得改变; 信号confirm_idx不得晚于截断点且位置不变
    full_bars=sample_bars(240)
    full=analyze(full_bars)
    for n in (150, 200):
        part=analyze(full_bars[:n])
        for s in part.segments:
            if not s.confirmed: continue
            match=[f for f in full.segments if f.pen_start==s.pen_start and f.pen_end==s.pen_end and f.direction==s.direction]
            assert match, f"prefix {n} confirmed seg {s.pen_start}-{s.pen_end} changed/disappeared"
    for s in full.signals:
        assert s.confirm_idx>=s.chart_idx
        assert s.confirm_idx < len(full_bars)

def test_centers_have_overlap():
    a=analyze(sample_bars(240))
    for c in a.centers:
        assert c.zd<=c.zg

def test_csv_rejects_bad_rows():
    try:
        parse_csv_text("date,open,high,low,close\n2024-01-01,10,9,11,10\n2024-01-02,10,11,9,10\n2024-01-03,10,11,9,10\n2024-01-04,10,11,9,10\n2024-01-05,10,11,9,10\n2024-01-06,10,11,9,10\n2024-01-07,10,11,9,10\n2024-01-08,10,11,9,10\n")
        assert False, "high<low should raise"
    except ValueError:
        pass

def test_real_002466_pinned_fixture():
    import pathlib
    # CR-017 §3.3: renamed from ..._cache_if_present — this is NOT optional:
    # pinned tracked fixture replaces ignored data_cache; missing must fail
    p=pathlib.Path("tests/reviews/assets/data/sz002466_qfq.csv")
    assert p.exists(), f"pinned fixture missing: {p} (conditional body would fake-pass)"
    from chanview.data import load_csv
    a=analyze(load_csv(str(p)))
    assert len(a.pens)>=10 and len(a.segments)>=3
    assert a.issues==[]
