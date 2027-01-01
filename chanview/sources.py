"""真实行情数据源(仅标准库, 无需Key): 腾讯kline / 东方财富push2his / 新浪。
规范化复用 giao.stock_info.normalize_code(若存在), 否则内置推断。
复权口径显式标注: tencent qfq=前复权, eastmoney fqt=1前复权, sina 不复权(仅备用)。
结果缓存为CSV(data_cache/), 断网时可离线复现。"""
from __future__ import annotations
import json, re, time, urllib.request, urllib.error
from pathlib import Path
from dataclasses import replace as _replace
from datetime import datetime, timedelta
from .models import Bar

UA=("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
CACHE=Path("data_cache")

try:
    from giao.stock_info import normalize_code as _nc
    def normalize_code(code):
        d,m,s=_nc(code); return d,m.lower(),s
except Exception:
    def normalize_code(code):
        raw=code.strip()
        m=re.match(r"^(sh|sz|bj)[.\-_]?(\d{6})$",raw,re.I)
        if m: market,digits=m.group(1).lower(),m.group(2)
        else:
            m=re.match(r"^(\d{6})[.\-_]?(sh|sz|bj)$",raw,re.I)
            if m: digits,market=m.group(1),m.group(2).lower()
            elif re.match(r"^\d{6}$",raw): digits=raw; market=None
            else: raise ValueError(f"无法识别代码 {code!r}")
        if market is None:
            market="sh" if digits[0] in "69" else ("bj" if digits[0] in "48" else "sz")
        return digits,market,f"{market}{digits}"

class SourceError(Exception): pass

def _get(url, timeout=10, retries=2):
    last=None
    for a in range(1,retries+1):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA,"Referer":"https://gu.qq.com/"})
            with urllib.request.urlopen(req,timeout=timeout) as r:
                return r.read().decode("utf-8",errors="replace")
        except Exception as e:
            last=e
            if a<retries: time.sleep(0.6*a)
    raise SourceError(f"{url[:80]}... 失败: {type(last).__name__}: {last}")

def _bars(rows):
    out=[]
    for r in rows:  # date,open,close,high,low[,volume]  (tencent order)
        out.append((str(r[0]),float(r[1]),float(r[3]),float(r[4]),float(r[2]),
                    float(r[5]) if len(r)>5 else 0.0))
    bars=[Bar(i,d,o,h,l,c,v) for i,(d,o,h,l,c,v) in enumerate(out)]
    return bars

def fetch_tencent(code,count=640,adjust="qfq",period="daily"):
    digits,market,sym=normalize_code(code)
    word={"daily":"day","weekly":"week"}.get(period)
    if word is None: raise SourceError(f"腾讯不支持周期 {period}")
    url=(f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
         f"?param={sym},{word},,,{count},{adjust}")
    data=json.loads(_get(url))
    node=data.get("data",{}).get(sym,{})
    rows=node.get(f"{adjust}{word}") or node.get(word) or []
    if not rows: raise SourceError("腾讯返回空K线")
    return _bars(rows), f"tencent-{adjust}-{period}"

EM_KLT={"1m":1,"5m":5,"15m":15,"30m":30,"60m":60,"daily":101,"weekly":102}
SINA_SCALE={"1m":1,"5m":5,"15m":15,"30m":30,"60m":60,"daily":240}
PERIODS=("1m","5m","30m","daily","weekly")

def fetch_eastmoney(code,count=640,adjust=1,period="daily"):
    digits,market,sym=normalize_code(code)
    secid=f"{1 if market=='sh' else 0}.{digits}"
    url=("https://push2his.eastmoney.com/api/qt/stock/kline/get"
         f"?secid={secid}&fields1=f1,f2,f3,f4,f5,f6"
         "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
         f"&klt={EM_KLT[period]}&fqt={adjust}&beg=0&end=20500101&lmt={count}")
    data=json.loads(_get(url))
    kl=(data.get("data") or {}).get("klines") or []
    if not kl: raise SourceError("东财返回空K线")
    rows=[]
    for s in kl:
        p=s.split(",")  # date,open,close,high,low,vol,...
        rows.append([p[0],p[1],p[2],p[3],p[4],p[5]])
    return _bars(rows), f"eastmoney-fqt{adjust}-{period}"

def fetch_sina(code,count=640,period="daily"):
    if period not in SINA_SCALE: raise SourceError(f"新浪不支持周期 {period}")
    digits,market,sym=normalize_code(code)
    url=("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
         f"CN_MarketData.getKLineData?symbol={sym}&scale={SINA_SCALE[period]}&ma=no&datalen={count}")
    data=json.loads(_get(url))
    if not data: raise SourceError("新浪返回空K线")
    rows=[[d["day"],d["open"],d["close"],d["high"],d["low"],d.get("volume",0)] for d in data]
    return _bars(rows), f"sina-raw-{period}"

SOURCES=[("tencent",fetch_tencent),("eastmoney",fetch_eastmoney),("sina",fetch_sina)]

def fetch_daily(code,count=640,prefer=None):
    order=SOURCES if not prefer else [s for s in SOURCES if s[0]==prefer]+[s for s in SOURCES if s[0]!=prefer]
    errs=[]
    for name,fn in order:
        try:
            bars,src=fn(code,count=count)
            if bars: return bars,src
        except Exception as e:
            errs.append(f"{name}: {e}")
    raise SourceError("全部数据源失败: "+" | ".join(errs))

def fetch_period(code,period="daily",count=640,prefer=None,diagnostics=None):
    """CR-029 API-001: if ``diagnostics`` is a list, append one dict per
    attempted provider {source,status,raw_count,cleaned_count,error} so the
    API can explain a missing level instead of silently omitting it."""
    if period in ("daily","weekly"):
        order=[("tencent",lambda c,count=640: fetch_tencent(c,count=count,period=period)),
               ("eastmoney",lambda c,count=640: fetch_eastmoney(c,count=count,period=period))]
        if period=="daily": order.append(("sina",lambda c,count=640: fetch_sina(c,count=count,period=period)))
    else:
        order=[("eastmoney",lambda c,count=640: fetch_eastmoney(c,count=count,period=period)),
               ("sina",lambda c,count=640: fetch_sina(c,count=count,period=period))]
    if prefer: order.sort(key=lambda x: 0 if x[0]==prefer else 1)
    errs=[]
    for name,fn in order:
        att={"source":name,"status":"error","raw_count":0,"cleaned_count":0,"error":None}
        try:
            bars,src=fn(code,count=count)
            att["raw_count"]=len(bars) if bars else 0
            if bars:
                bars,_issues=clean_bars(bars,period=period)
                att["cleaned_count"]=len(bars)
                if bars:
                    att["status"]="ok"; att["provider_src"]=src
                    if diagnostics is not None: diagnostics.append(att)
                    return bars,src
                att["status"]="empty_after_cleaning"
                errs.append(f"{name}: empty_after_cleaning (raw={att['raw_count']})")
            else:
                att["status"]="empty"; errs.append(f"{name}: empty")
        except Exception as e:
            att["error"]=f"{type(e).__name__}: {e}"
            errs.append(f"{name}: {e}")
        if diagnostics is not None: diagnostics.append(att)
    raise SourceError(f"周期 {period} 全部数据源失败: "+" | ".join(errs))

def cache_path(code,adjust="qfq",period="daily"):
    digits,market,sym=normalize_code(code)
    CACHE.mkdir(exist_ok=True)
    if period=="daily": return CACHE/f"{sym}_{adjust}.csv"
    return CACHE/f"{sym}_{period}_{adjust}.csv"

def save_cache(bars,code,adjust="qfq",period="daily"):
    p=cache_path(code,adjust,period)
    lines=["date,open,high,low,close,volume"]+[f"{b.time},{b.open},{b.high},{b.low},{b.close},{b.volume}" for b in bars]
    p.write_text("\n".join(lines)+"\n",encoding="utf-8")
    return p

def load_cached(code,adjust="qfq",period="daily"):
    from .data import load_csv
    return load_csv(str(cache_path(code,adjust,period)))

def _parse_time(text):
    # returns (date_str, minutes_of_day or None)
    s=str(text)
    date=s[:10]
    hhmm=s[11:16] if len(s)>=16 else ""
    mins=None
    if len(hhmm)==5 and hhmm[2]==":":
        try: mins=int(hhmm[:2])*60+int(hhmm[3:5])
        except ValueError: mins=None
    return date, mins

def aggregate_bars(bars, period):
    """由细周期K线聚合粗周期 (交易时段对齐, 跳过午休).
    支持: 5m/30m (由分钟线), daily (由分钟线按日), weekly (由日线按ISO周).
    输出时间: 子周期取组内最后一根时间; daily 取日期; weekly 取组内最后日期."""
    if not bars: return []
    groups=[]; index={}
    def key_for(b):
        date,mins=_parse_time(b.time)
        if period=="weekly":
            from datetime import date as _d
            y=date[:4]
            try:
                iso=_d(int(date[:4]),int(date[5:7]),int(date[8:10])).isocalendar()
                return (iso[0],iso[1])
            except Exception:
                return (date,)
        if period=="daily": return (date,)
        if period in ("5m","30m"):
            step=5 if period=="5m" else 30
            if mins is None: return (date,0,0)
            if mins < 11*60+30: sess,base=0,9*60+30
            else: sess,base=1,13*60
            return (date,sess,(mins-base)//step)
        raise ValueError(f"不支持聚合到周期 {period}")
    for b in bars:
        k=key_for(b)
        if k not in index:
            index[k]=len(groups); groups.append([])
        groups[index[k]].append(b)
    out=[]
    for g in groups:
        t=g[0].time[:10] if period=="daily" else g[-1].time
        out.append(Bar(len(out),t,g[0].open,max(x.high for x in g),min(x.low for x in g),g[-1].close,sum(x.volume for x in g),all(x.closed for x in g)))
    return out


def _parse_bar_moment(text, period=None):
    """Bar end moment. Intraday timestamps are already the bar end;
    date-only daily ends 15:00 that day; weekly ends Friday 15:00."""
    s = str(text)
    try:
        if len(s) >= 16 and s[10] == " ":
            fmt = "%Y-%m-%d %H:%M:%S" if len(s) >= 19 else "%Y-%m-%d %H:%M"
            return datetime.strptime(s[:19] if len(s) >= 19 else s, fmt)
        d = datetime.strptime(s[:10], "%Y-%m-%d").date()
    except Exception:
        return None
    if period == "weekly":
        d = d + timedelta(days=(4 - d.weekday()))
    return datetime(d.year, d.month, d.day, 15, 0)

def bar_is_closed(bar, period=None, now=None):
    end = _parse_bar_moment(bar.time, period)
    if end is None:
        return True
    return end <= (now or datetime.now())

def mark_closed(bars, period=None, now=None):
    return [_replace(b, closed=bar_is_closed(b, period, now)) for b in bars]

def clean_bars(bars, period=None, now=None, drop_open_tail=True):
    """Spec 11.4/11.3: sort by time, dedup by timestamp (keep last revision),
    drop non-finite / non-positive / inconsistent OHLC rows, reindex.
    Marks still-forming tail bars closed=False and (by default) drops the
    contiguous unclosed tail so it never confirms structure.
    Returns (bars, issues list)."""
    import math as _math
    issues = []
    by_time = {}
    order = []
    for b in bars:
        if b.time not in by_time:
            order.append(b.time)
        by_time[b.time] = b
    if len(by_time) < len(bars):
        issues.append(f"duplicate timestamps removed: {len(bars)-len(by_time)}")
    cleaned = []
    for ts in sorted(by_time):
        b = by_time[ts]
        vals = (b.open, b.high, b.low, b.close)
        if not all(_math.isfinite(v) for v in vals):
            issues.append(f"dropped non-finite bar {ts}")
            continue
        if min(vals) <= 0 or b.high < b.low or b.high < max(b.open, b.close) or b.low > min(b.open, b.close):
            issues.append(f"dropped invalid OHLC bar {ts}: {vals}")
            continue
        cleaned.append(b)
    cleaned = mark_closed(cleaned, period, now)
    realtime = 0
    if drop_open_tail:
        while cleaned and not cleaned[-1].closed:
            cleaned.pop()
            realtime += 1
        if realtime:
            issues.append(f"dropped {realtime} still-forming tail bar(s)")
    out = [_replace(b, index=i) for i, b in enumerate(cleaned)]
    return out, issues

_BACKBONE_CANDIDATES = (("30m", "sina", 5000), ("30m", "eastmoney", 5000),
                        ("5m", "sina", 5000), ("5m", "eastmoney", 5000),
                        ("daily", "tencent", 2000), ("daily", "eastmoney", 2000))
_LOCATOR_COUNT = {"1m": 2000, "5m": 5000}

def build_level_chain_for(code, fetch_fn=None, diagnostics=None):
    """Spec 11.1: ONE backbone series (single source/adjustment); coarser
    levels are aggregated from it. Finer-than-backbone levels are fetched
    separately as locator levels and labelled as such.
    fetch_fn(period, count, prefer) -> (bars, src); injectable for tests.
    Returns (bars_by_level, sources, backbone_period, level_status) when
    ``diagnostics`` is a dict (mutable out-param filled per period), else
    the legacy 3-tuple. CR-029 API-001: every period gets an explicit
    status so a missing locator level is diagnosable, never silent."""
    if fetch_fn is None:
        def _default_fetch(period, count=2000, prefer=None):
            _diag = []
            try:
                _res = fetch_period(code, period=period, count=count, prefer=prefer, diagnostics=_diag)
                _default_fetch.last_diagnostics = _diag
                return _res
            except Exception:
                _default_fetch.last_diagnostics = _diag
                raise
        _default_fetch.last_diagnostics = []
        fetch_fn = _default_fetch
    want_diag = isinstance(diagnostics, dict)
    level_status = {} if want_diag else None
    def _rec(lv, status, src=None, raw=0, cleaned=0, error=None, providers=None):
        if level_status is not None:
            level_status[lv] = {"status": status, "source": src,
                                "raw_count": raw, "cleaned_count": cleaned,
                                "error": error,
                                "providers": providers or []}
    backbone = None
    for period, prefer, count in _BACKBONE_CANDIDATES:
        prov = []
        try:
            bars, src = fetch_fn(period, count=count, prefer=prefer)
        except Exception as e:
            prov.append({"source": prefer, "status": "error", "raw_count": 0,
                         "cleaned_count": 0, "error": f"{type(e).__name__}: {e}"})
            getattr(fetch_fn, "_last_diagnostics", [])
            diag = getattr(fetch_fn, "last_diagnostics", None)
            if diag: prov = list(diag)
            _rec(period, "unavailable", None, 0, 0, str(e), providers=prov)
            continue
        diag = getattr(fetch_fn, "last_diagnostics", None)
        if diag: prov = list(diag)
        raw_n = len(bars) if bars else 0
        bars, _issues = clean_bars(bars, period=period)
        if len(bars) >= 30:
            backbone = (period, bars, src)
            _rec(period, "available", src, raw_n, len(bars), providers=prov)
            break
        _rec(period, "empty_after_cleaning" if raw_n else "unavailable",
             src, raw_n, len(bars), providers=prov)
    if backbone is None:
        raise SourceError("无可用骨干序列: 30m/5m/daily 全部数据源失败")
    bperiod, bbars, bsrc = backbone
    levels = {bperiod: bbars}
    sources = {bperiod: bsrc}
    idx = PERIODS.index(bperiod)
    prev = bperiod
    for lv in PERIODS[idx+1:]:
        agg = aggregate_bars(levels[prev], lv)
        raw_n = len(agg)
        agg, _i = clean_bars(agg, period=lv)
        if agg:
            levels[lv] = agg
            sources[lv] = f"agg({prev})@{bsrc}"
            prev = lv
            _rec(lv, "available", sources[lv], raw_n, len(agg))
        else:
            _rec(lv, "empty_after_cleaning" if raw_n else "unavailable", None, raw_n, 0)
    for lv in PERIODS[:idx]:
        try:
            bars, src = fetch_fn(lv, count=_LOCATOR_COUNT.get(lv, 2000), prefer=None)
        except Exception as e:
            diag = getattr(fetch_fn, "last_diagnostics", None)
            prov = list(diag) if diag else []
            _empty = any(p.get("status") == "empty_after_cleaning" for p in prov)
            _rec(lv, "empty_after_cleaning" if _empty else "unavailable",
                 None, 0, 0, str(e), prov)
            continue
        diag = getattr(fetch_fn, "last_diagnostics", None)
        raw_n = len(bars) if bars else 0
        bars2, _issues = clean_bars(bars, period=lv)
        prov = list(diag) if diag else []
        if bars2:
            levels[lv] = bars2
            sources[lv] = f"{src} (定位级)"
            _rec(lv, "available", sources[lv], raw_n, len(bars2), providers=prov)
        else:
            _rec(lv, "empty_after_cleaning" if raw_n else "unavailable",
                 None, raw_n, 0, providers=prov)
    if want_diag:
        diagnostics.update(level_status)
        return levels, sources, bperiod, level_status
    return levels, sources, bperiod


def fetch_quote_name(code):
    """名称+现价: 复用 giao.stock_info, 不可用时返回空."""
    try:
        from giao.stock_info import fetch_quote
        q=fetch_quote(code)
        return {"name":q.name,"price":q.price,"pct_chg":q.pct_chg,"time":q.time}
    except Exception:
        return {}
