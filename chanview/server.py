"""本地Web服务(标准库): API返回分析JSON, 静态页为Canvas图表+回放滑杆。"""
import json, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .cli import _to_json
from .engine import analyze

STATIC = Path(__file__).resolve().parent.parent / "static"

def _bars_for(code, count, use_cache_only=False, period="daily"):
    from .sources import fetch_period, save_cache, load_cached, fetch_quote_name
    src = "cache"
    try:
        if not use_cache_only:
            bars, src = fetch_period(code, period=period, count=count)
            save_cache(bars, code, period=period)
            return bars, src, fetch_quote_name(code)
    except Exception:
        pass
    from .sources import clean_bars
    bars = load_cached(code, period=period)
    bars, _issues = clean_bars(bars, period=period)
    return bars, "cache", fetch_quote_name(code)

def _level_bars(code, period, base_bars):
    """Fetch one level; intraday finer levels fall back to aggregation of base.
    base_bars is the finest fetched series (1m if available else 30m else daily)."""
    from .sources import fetch_period, save_cache, load_cached, aggregate_bars
    try:
        bars, src = fetch_period(code, period=period, count=2000)
        save_cache(bars, code, period=period)
        return bars, src
    except Exception:
        pass
    try:
        return load_cached(code, period=period), "cache"
    except Exception:
        pass
    return None, "unavailable"

def _validate_fresh_bars(value):
    """SCAN-001 contract: fresh_bars must be a non-negative int.

    Booleans, floats/strings, and negative values are rejected (ValueError)
    rather than silently clamped, so a malformed query cannot be mistaken
    for a deliberate freshness window. ``fresh_bars=0`` means only a signal
    confirmed on the final bar itself alerts.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"fresh_bars must be a non-negative integer, got {value!r}")
    return value


def scan_codes(codes, period="daily", count=640, fresh_bars=3):
    """G2 scanner (cache-first, no look-ahead): per-code level posture and
    latest signal alert. Never trades; alerts are informational.

    CR-038: an alert is raised only when the latest signal was confirmed
    within ``fresh_bars`` bars of the series end (confirm_idx age), so a
    months-old signal does not re-alert on every scan. The underlying
    signal kind is always reported as ``alert_if_fresh`` and the age as
    ``signal_age_bars`` for callers that want the unfiltered view."""
    fresh_bars = _validate_fresh_bars(fresh_bars)
    from .multilevel import level_posture
    rows = []
    for code in codes:
        code = str(code).strip()
        if not code:
            continue
        try:
            bars, src, _q = _bars_for(code, count, period=period)
            if len(bars) < 30:
                rows.append({"code": code, "period": period, "error": "insufficient bars", "bars": len(bars)})
                continue
            a = analyze(bars)
            post = level_posture(a)
            last = post.get("last_signal") or {}
            alert_if_fresh = None
            if last.get("kind") in ("buy1", "buy2", "buy3", "divergence_bottom"):
                alert_if_fresh = "buy_signal"
            elif last.get("kind") in ("sell1", "sell2", "sell3", "divergence_top"):
                alert_if_fresh = "sell_signal"
            elif last.get("kind") in ("pan_divergence_bottom", "pan_divergence_top"):
                alert_if_fresh = "pan_divergence_wait"
            age = last.get("bars_since_confirm")
            if age is None and a.signals:
                age = len(bars) - 1 - a.signals[-1].confirm_idx
            fresh = age is not None and 0 <= age <= fresh_bars
            alert = alert_if_fresh if fresh else None
            rows.append({"code": code, "period": period, "source": src, "bars": len(bars),
                         "counts": {"pens": len(a.pens), "segments": len(a.segments), "centers": len(a.centers), "signals": len(a.signals)},
                         "posture": post, "alert": alert, "alert_if_fresh": alert_if_fresh,
                         "signal_fresh": fresh, "signal_age_bars": age,
                         "last_time": bars[-1].time if bars else None})
        except Exception as e:
            rows.append({"code": code, "period": period, "error": str(e)})
    return rows

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/":
                f = STATIC / "index.html"
                return self._send(200, f.read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/static/"):
                f = STATIC / u.path[len("/static/"):]
                if f.is_file():
                    ct = "text/javascript; charset=utf-8" if f.suffix == ".js" else "text/css; charset=utf-8"
                    return self._send(200, f.read_bytes(), ct)
            if u.path == "/api/analyze":
                code = (q.get("code") or ["002466"])[0]
                count = int((q.get("count") or ["640"])[0])
                upto = q.get("upto", [None])[0]
                at = q.get("at", [None])[0]
                period = (q.get("period") or ["daily"])[0]
                bars, src, quote = _bars_for(code, count, period=period)
                total_bars = len(bars)
                if at is not None:
                    bars = [b for b in bars if b.time <= at]
                elif upto is not None:
                    bars = bars[:int(upto)]
                if not bars:
                    # CR-032 §3.3: distinguish the three empty causes instead
                    # of always claiming the cut predates the first bar.
                    # e.g. a shared cursor time from another period predates
                    # this period's first bar (count-limited fetch window).
                    if total_bars == 0:
                        _err = f"{period} 周期无可用K线，区间为空（来源={src}）"
                    elif at is not None:
                        _err = f"该时刻({at})早于 {period} 周期首根K线，区间为空；请切换周期时清除同步游标或选择更晚时刻（来源={src}，共 {total_bars} 根）"
                    elif upto is not None:
                        _err = f"upto={upto} 截断后区间为空（{period} 周期共 {total_bars} 根，来源={src}）"
                    else:
                        _err = f"{period} 周期区间为空（来源={src}，共 {total_bars} 根）"
                    return self._send(200, json.dumps({"error": _err, "code": code, "period": period, "at": at}, ensure_ascii=False))
                a = analyze(bars)
                payload = _to_json(a, bars, f"{code}@{src}")
                payload["quote"] = quote
                payload["code"] = code
                payload["period"] = period
                payload["total_bars"] = total_bars
                payload["at"] = at
                return self._send(200, json.dumps(payload, ensure_ascii=False))
            if u.path == "/api/multi":
                from .multilevel import analyze_multi, level_posture, LEVELS
                from .sources import build_level_chain_for, save_cache, load_cached, clean_bars
                code = (q.get("code") or ["002466"])[0]
                def _chain_fetch(period, count=2000, prefer=None):
                    diag = []
                    try:
                        b, s = __import__("chanview.sources", fromlist=["fetch_period"]).fetch_period(code, period=period, count=count, prefer=prefer, diagnostics=diag)
                        _chain_fetch.last_diagnostics = diag
                        try:
                            save_cache(b, code, period=period)
                        except Exception:
                            pass
                        return b, s
                    except Exception as live_err:
                        diag.append({"source": "cache", "status": "fallback", "raw_count": 0, "cleaned_count": 0, "error": f"{type(live_err).__name__}: {live_err}"})
                        try:
                            b = load_cached(code, period=period)
                        except Exception as cache_err:
                            diag[-1].update({"status": "error", "error": f"cache {type(cache_err).__name__}: {cache_err}"})
                            _chain_fetch.last_diagnostics = diag
                            raise live_err
                        raw_n = len(b) if b else 0
                        b, _i = clean_bars(b, period=period)
                        diag[-1]["raw_count"] = raw_n; diag[-1]["cleaned_count"] = len(b)
                        if not b:
                            diag[-1].update({"status": "empty_after_cleaning" if raw_n else "empty"})
                            _chain_fetch.last_diagnostics = diag
                            raise live_err
                        diag[-1]["status"] = "ok"; diag[-1]["provider_src"] = "cache"
                        _chain_fetch.last_diagnostics = diag
                        return b, "cache"
                _chain_fetch.last_diagnostics = []
                level_status = {}
                try:
                    chain = build_level_chain_for(code, fetch_fn=_chain_fetch, diagnostics=level_status)
                    if len(chain) == 4:
                        bars_by_level, sources, backbone, level_status = chain
                    else:
                        bars_by_level, sources, backbone = chain
                except Exception as ce:
                    return self._send(200, json.dumps({"code": code, "rules": "chan108.v2", "error": f"同源数据链不可用: {ce}", "sources": {}, "levels": {}, "level_status": level_status, "nesting": [], "linkage": []}, ensure_ascii=False))
                at = (q.get("at") or [None])[0]
                if at:
                    bars_by_level = {lv: [b for b in bs if b.time <= at] for lv, bs in bars_by_level.items()}
                    bars_by_level = {lv: bs for lv, bs in bars_by_level.items() if bs}
                res = analyze_multi(bars_by_level)
                payload = {"code": code, "rules": "chan108.v2", "backbone": backbone, "sources": sources, "level_status": level_status, "at": at,
                           "levels": {}, "nesting": res["nesting"], "linkage": res["linkage"],
                           "causal_nesting": res.get("causal_nesting", []),
                           "formal_linkage": res.get("formal_linkage", []),
                           "executable_signals": [{"side": e["side"], "kind": e["kind"], "start_level": e["start_level"],
                                                   "final_level": e["final_level"], "price": e["price"],
                                                   "chart_time": e["chart_time"], "executable_time": e["executable_time"],
                                                   "depth": e["depth"]} for e in res.get("executable_signals", [])]}
                res["nesting"] = [dict(c, kind_note="展示型链接(全样本)，不可直接交易") for c in res["nesting"]]
                payload["nesting"] = res["nesting"]
                for lv, a in res["levels"].items():
                    one = _to_json(a, a.bars, f"{code}@{lv}")
                    one["posture"] = level_posture(a)
                    one["realtime_tail"] = sum(1 for b in a.bars if not getattr(b, "closed", True))
                    payload["levels"][lv] = one
                return self._send(200, json.dumps(payload, ensure_ascii=False))
            if u.path == "/api/scan":
                codes = (q.get("codes") or ["002466"])[0].split(",")
                period = (q.get("period") or ["daily"])[0]
                try:
                    count = int((q.get("count") or ["640"])[0])
                    fresh_bars = _validate_fresh_bars(int((q.get("fresh_bars") or ["3"])[0]))
                except (TypeError, ValueError) as _ve:
                    return self._send(400, json.dumps({"error": f"invalid count/fresh_bars: {_ve}", "codes": codes, "period": period}, ensure_ascii=False))
                rows = scan_codes(codes, period=period, count=count, fresh_bars=fresh_bars)
                return self._send(200, json.dumps({"codes": codes, "period": period, "fresh_bars": fresh_bars, "rows": rows}, ensure_ascii=False))
            if u.path == "/api/backtest":
                code = (q.get("code") or ["002466"])[0]
                period = (q.get("period") or ["30m"])[0]
                start = (q.get("start") or ["2026-01-01"])[0]
                cash0 = float((q.get("cash0") or ["1000000"])[0])
                slip = float((q.get("slippage_bps") or ["0"])[0])
                limit_pct = (q.get("limit_pct") or [None])[0]
                limit_pct = float(limit_pct) if limit_pct not in (None, "", "none", "auto") else ("auto" if limit_pct == "auto" else None)
                # CR-024: multilevel=1 -> D1/D2 causal events on backbone axis.
                multilevel = (q.get("multilevel") or ["0"])[0] in ("1", "true", "True")
                profile = (q.get("profile") or ["standard"])[0]
                weekly_pan = (q.get("weekly_pan_bottom_as_buy") or ["0"])[0] in ("1", "true", "True")
                _is_st_raw = (q.get("is_st") or ["0"])[0]
                is_st = _is_st_raw in ("1", "true", "True")
                _ltd_raw = (q.get("listing_trading_days") or [None])[0]
                listing_trading_days = int(_ltd_raw) if _ltd_raw not in (None, "") else None
                if multilevel:
                    from .backtest import multilevel_backtest
                    out, _warm, _a = multilevel_backtest(
                        code=code, start=start, cash0=cash0,
                        slippage_bps=slip, limit_pct=limit_pct, profile=profile,
                        weekly_pan_bottom_as_buy=weekly_pan, is_st=is_st, listing_trading_days=listing_trading_days)
                    src = out.get("level_sources", {})
                else:
                    from .backtest import run_generic
                    bars, src, _q = _bars_for(code, 5000, period=period)
                    out, _warm, _a = run_generic(code=code, period=period, start=start, cash0=cash0, bars=bars, slippage_bps=slip, limit_pct=limit_pct, weekly_pan_bottom_as_buy=weekly_pan, is_st=is_st, listing_trading_days=listing_trading_days)
                summary = {k: out.get(k) for k in ("code","level","start","return","final_value","final_cash","open_shares","bench_buyhold_return","metrics","blocked_count","bars_total_warm","multilevel","multilevel_profile","execution_axis","backbone","level_sources","levels","weekly_pan_bottom_as_buy","profile")}
                summary["trades"] = out.get("trades", [])
                if not multilevel:
                    summary["source"] = src
                return self._send(200, json.dumps(summary, ensure_ascii=False))
            return self._send(404, json.dumps({"error": "not found"}))
        except Exception as e:
            return self._send(500, json.dumps({"error": str(e)}, ensure_ascii=False))

def serve(host="127.0.0.1", port=8765):
    srv = ThreadingHTTPServer((host, port), H)
    print(f"ChanView http://{host}:{port}/  (Ctrl-C 退出)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
