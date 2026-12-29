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
    bars = load_cached(code, period=period)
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
                period = (q.get("period") or ["daily"])[0]
                bars, src, quote = _bars_for(code, count, period=period)
                if upto is not None:
                    bars = bars[:int(upto)]
                a = analyze(bars)
                payload = _to_json(a, bars, f"{code}@{src}")
                payload["quote"] = quote
                payload["code"] = code
                payload["period"] = period
                return self._send(200, json.dumps(payload, ensure_ascii=False))
            if u.path == "/api/multi":
                from .multilevel import analyze_multi, level_posture, LEVELS
                from .sources import aggregate_bars
                code = (q.get("code") or ["002466"])[0]
                # build a consistent chain: fetch 30m base, aggregate daily/weekly from it;
                # fetch 5m/1m directly when available (cached if present)
                bars_by_level = {}
                sources = {}
                def _get(period, count=2000):
                    try:
                        b, s, _q = _bars_for(code, count, period=period)
                        return b, s
                    except Exception:
                        return None, "unavailable"
                b30, s30 = _get("30m")
                b5, s5 = _get("5m")
                b1, s1 = _get("1m")
                bd, sd = _get("daily")
                if b1: bars_by_level["1m"] = b1; sources["1m"] = s1
                if b5: bars_by_level["5m"] = b5; sources["5m"] = s5
                elif b1: bars_by_level["5m"] = aggregate_bars(b1, "5m"); sources["5m"] = "agg(1m)"
                if b30: bars_by_level["30m"] = b30; sources["30m"] = s30
                elif b5: bars_by_level["30m"] = aggregate_bars(b5, "30m"); sources["30m"] = "agg(5m)"
                elif b1: bars_by_level["30m"] = aggregate_bars(b1, "30m"); sources["30m"] = "agg(1m)"
                if bd: bars_by_level["daily"] = bd; sources["daily"] = sd
                elif b30: bars_by_level["daily"] = aggregate_bars(b30, "daily"); sources["daily"] = "agg(30m)"
                if bars_by_level.get("daily"):
                    bars_by_level["weekly"] = aggregate_bars(bars_by_level["daily"], "weekly"); sources["weekly"] = "agg(daily)"
                res = analyze_multi(bars_by_level)
                payload = {"code": code, "rules": "chan108.v2", "sources": sources,
                           "levels": {}, "nesting": res["nesting"], "linkage": res["linkage"]}
                for lv, a in res["levels"].items():
                    one = _to_json(a, a.bars, f"{code}@{lv}")
                    one["posture"] = level_posture(a)
                    payload["levels"][lv] = one
                return self._send(200, json.dumps(payload, ensure_ascii=False))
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
