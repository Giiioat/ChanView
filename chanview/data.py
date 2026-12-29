"""Data loading: CSV text/file -> list[Bar]. No network dependency.
Accepted headers (case-insensitive, aliases): date/time, open, high, low, close, volume."""
import csv, io, math
from .models import Bar

ALIASES={"date":"time","datetime":"time","time":"time","日期":"time","时间":"time",
"open":"open","开盘":"open","high":"high","最高":"high","low":"low","最低":"low",
"close":"close","收盘":"close","volume":"volume","vol":"volume","成交量":"volume"}

def parse_csv_text(text:str)->list[Bar]:
    rows=list(csv.reader(io.StringIO(text.strip())))
    if not rows: raise ValueError("empty CSV")
    hdr=[ALIASES.get(c.strip().lower(),c.strip().lower()) for c in rows[0]]
    if set(["open","high","low","close"]).issubset(set(hdr)):
        idx={n:hdr.index(n) for n in hdr}
        out=[]; data=rows[1:]
    else:  # headerless: time,open,high,low,close[,volume]
        idx={"time":0,"open":1,"high":2,"low":3,"close":4}
        if len(rows[0])>5: idx["volume"]=5
        data=rows
    for r_i,r in enumerate(data):
        if not r or all(not c.strip() for c in r): continue
        def f(name,default=0.0):
            return float(r[idx[name]]) if name in idx and idx[name]<len(r) and r[idx[name]]!="" else default
        t=str(r[idx["time"]]).strip() if "time" in idx and idx["time"]<len(r) else str(r_i)
        o,h,l,c=f("open"),f("high"),f("low"),f("close")
        if not all(math.isfinite(x) for x in (o,h,l,c)): raise ValueError(f"row {r_i}: non-finite OHLC")
        if h<l: raise ValueError(f"row {r_i}: high<low")
        # clamp open/close into [low,high] only if source slightly inconsistent? keep strict check with tolerance
        out.append(Bar(r_i,t,o,h,l,c,f("volume")))
    if len(out)<8: raise ValueError(f"need at least 8 bars, got {len(out)}")
    # reindex contiguously preserving times
    return [Bar(i,b.time,b.open,b.high,b.low,b.close,b.volume) for i,b in enumerate(out)]

def load_csv(path:str)->list[Bar]:
    with open(path,encoding="utf-8-sig",newline="") as fh: return parse_csv_text(fh.read())

def sample_bars(n=240):
    """Deterministic synthetic series: uptrend centers, pullback, 
    weakening push (divergence candidate), reversal. For demo/tests only."""
    import math
    bars=[]; price=100.0
    # piecewise target path via anchors (index, price)
    anchors=[(0,100),(30,112),(45,106),(70,120),(85,114),(110,128),(125,122),(150,132),(165,127),(185,124),(205,133),(220,129),(239,136)]
    def interp(i):
        for (x0,y0),(x1,y1) in zip(anchors,anchors[1:]):
            if x0<=i<=x1:
                t=(i-x0)/max(1,(x1-x0)); return y0+(y1-y0)*t
        return anchors[-1][1]
    from datetime import date,timedelta
    _base=date(2024,1,1)
    for i in range(n):
        mid=interp(i)+2.2*math.sin(i*0.55)+0.9*math.sin(i*1.7)
        o=price; c=mid; h=max(o,c)+0.8+0.3*abs(math.sin(i)); l=min(o,c)-0.8-0.3*abs(math.cos(i))
        _d=_base+timedelta(days=i)
        bars.append(Bar(i,_d.isoformat(),round(o,2),round(h,2),round(l,2),round(c,2),1000+i))
        price=c
    return bars

def sample_csv(n=240)->str:
    b=sample_bars(n)
    lines=["date,open,high,low,close,volume"]+[f"{x.time},{x.open},{x.high},{x.low},{x.close},{x.volume}" for x in b]
    return "\n".join(lines)+"\n"
