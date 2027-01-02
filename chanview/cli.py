"""ChanView CLI: python3 -m chanview.cli analyze/fetch/serve/sample"""
import argparse, json, sys
from pathlib import Path

def _analyze_bars(bars):
    from .engine import analyze
    return analyze(bars)

def _report(a, bars, source="", title=""):
    lines=[]
    lines.append(f"标题: {title or source}")
    rng = f"{bars[0].time} ~ {bars[-1].time}" if bars else "无K线"
    lines.append(f"规则版本: {a.rules}  K线: {len(bars)} ({rng})")
    lines.append(f"标准化K线={len(a.norm)} 分型={len(a.fractals)} 笔={len(a.pens)} 线段={len(a.segments)} 中枢={len(a.centers)} 信号={len(a.signals)}")
    if a.issues:
        lines.append("校验问题: "+"；".join(a.issues))
    lines.append("\n线段:")
    for i,s in enumerate(a.segments):
        lines.append(f"  #{i} {'向上' if s.direction=='up' else '向下'} 笔{s.pen_start}-{s.pen_end} 区间[{s.low:.2f},{s.high:.2f}] {bars[s.start_chart_idx].time}~{bars[s.end_chart_idx].time} {'已确认' if s.confirmed else '未完成(尾部)'}")
    lines.append("\n中枢:")
    for c in a.centers:
        lines.append(f"  #{c.cid} [{c.zd:.2f},{c.zg:.2f}] 线段{c.seg_start}-{c.seg_end} 方向{c.form_direction} 关系={c.relation_to_prev} GG={c.gg:.2f} DD={c.dd:.2f}")
    for h in getattr(a, "higher_centers", []):
        lines.append(f"  高级别中枢H{h.cid} [{h.zd:.2f},{h.zg:.2f}] 线段{h.seg_start}-{h.seg_end} (级别扩展)")
    lines.append("\n走势类型:")
    for t in a.trends: lines.append(f"  {t}")
    lines.append("\n背驰/买卖点(最近):")
    for s in a.signals[-25:]:
        lines.append(f"  {s.kind} {s.side} @{s.price:.2f} {bars[s.chart_idx].time if s.chart_idx<len(bars) else s.chart_idx} 确认于bar{s.confirm_idx} :: {s.title}")
        for e in s.evidence: lines.append(f"      - {e}")
    return "\n".join(lines)

def main(argv=None):
    ap=argparse.ArgumentParser(prog="chanview")
    sub=ap.add_subparsers(dest="cmd", required=True)
    pa=sub.add_parser("analyze"); pa.add_argument("file"); pa.add_argument("--json",action="store_true")
    pf=sub.add_parser("fetch"); pf.add_argument("code"); pf.add_argument("--count",type=int,default=640); pf.add_argument("--source",default=None)
    pe=sub.add_parser("sample"); pe.add_argument("--n",type=int,default=240); pe.add_argument("--json",action="store_true")
    ps=sub.add_parser("serve"); ps.add_argument("--host",default="127.0.0.1"); ps.add_argument("--port",type=int,default=8765)
    pscan=sub.add_parser("scan"); pscan.add_argument("codes"); pscan.add_argument("--period",default="daily"); pscan.add_argument("--count",type=int,default=640)
    pbt=sub.add_parser("backtest"); pbt.add_argument("code",nargs="?",default="002466"); pbt.add_argument("--period",default="30m"); pbt.add_argument("--start",default="2026-01-01"); pbt.add_argument("--cash0",type=float,default=1000000); pbt.add_argument("--slippage-bps",type=float,default=0); pbt.add_argument("--limit-pct",default=None,help="float, none, or auto (board table: main10/ST5/ChiNext-STAR20/BJ30)"); pbt.add_argument("--out",default="results/backtest_generic.json"); pbt.add_argument("--multilevel",action="store_true"); pbt.add_argument("--profile",default="standard",choices=["standard","formal_only","other"]); pbt.add_argument("--weekly-pan-bottom-as-buy",action="store_true"); pbt.add_argument("--is-st",action="store_true"); pbt.add_argument("--listing-trading-days",type=int,default=None)
    args=ap.parse_args(argv)
    if args.cmd=="analyze":
        from .data import load_csv
        bars=load_csv(args.file); a=_analyze_bars(bars)
        if args.json: print(json.dumps(_to_json(a,bars,args.file),ensure_ascii=False,indent=2))
        else: print(_report(a,bars,title=args.file))
    elif args.cmd=="fetch":
        from .sources import fetch_daily, save_cache, fetch_quote_name
        bars,src=fetch_daily(args.code,count=args.count,prefer=args.source)
        p=save_cache(bars,args.code)
        q=fetch_quote_name(args.code)
        rng = f"{bars[0].time}~{bars[-1].time}" if bars else "无数据"
        print(f"来源={src} 名称={q.get('name','')} 现价={q.get('price','')} 缓存={p} 条数={len(bars)} {rng}")
        a=_analyze_bars(bars); print(_report(a,bars,source=src,title=f"{args.code} {q.get('name','')}"))
    elif args.cmd=="sample":
        from .data import sample_bars
        bars=sample_bars(args.n); a=_analyze_bars(bars)
        if args.json: print(json.dumps(_to_json(a,bars,"sample"),ensure_ascii=False,indent=2))
        else: print(_report(a,bars,title="合成样本(非真实行情)"))
    elif args.cmd=="scan":
        from .server import scan_codes
        rows=scan_codes(args.codes.split(","),period=args.period,count=args.count)
        print(json.dumps(rows,ensure_ascii=False,indent=2))
    elif args.cmd=="backtest":
        if getattr(args, "multilevel", False):
            # CR-024: multi-level causal backtest on backbone axis.
            from .backtest import multilevel_backtest
            out,_warm,_a=multilevel_backtest(code=args.code,start=args.start,cash0=args.cash0,slippage_bps=args.slippage_bps,limit_pct=args.limit_pct,profile=args.profile,weekly_pan_bottom_as_buy=args.weekly_pan_bottom_as_buy,is_st=args.is_st,listing_trading_days=args.listing_trading_days)
            from pathlib import Path as _P
            _P(args.out).parent.mkdir(parents=True,exist_ok=True)
            _P(args.out).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
            print(f"code={out['code']} level={out['level']} multilevel={out.get('multilevel_profile')} axis={out.get('execution_axis')} return={out['return']*100:.2f}% trades={len(out['trades'])} metrics={out.get('metrics')} blocked={out.get('blocked_count')} -> {args.out}")
        else:
            from .backtest import run_and_save
            out=run_and_save(path=args.out,code=args.code,period=args.period,start=args.start,cash0=args.cash0,slippage_bps=args.slippage_bps,limit_pct=args.limit_pct,weekly_pan_bottom_as_buy=args.weekly_pan_bottom_as_buy,is_st=args.is_st,listing_trading_days=args.listing_trading_days)
            print(f"code={out['code']} level={out['level']} return={out['return']*100:.2f}% trades={len(out['trades'])} metrics={out.get('metrics')} blocked={out.get('blocked_count')} -> {args.out}")
    elif args.cmd=="serve":
        from .server import serve
        serve(args.host,args.port)
    return 0

def _to_json(a,bars,source):
    return {"source":source,"rules":a.rules,"bars":len(bars),
      "time_range":[bars[0].time,bars[-1].time] if bars else [None,None],
      "counts":{"norm":len(a.norm),"fractals":len(a.fractals),"pens":len(a.pens),"segments":len(a.segments),"centers":len(a.centers),"signals":len(a.signals),"gate_skipped":len(getattr(a,"gate_skipped",[]))},
      "gate_skipped":[{"pen_start":g["pen_start"],"direction":g["direction"],"common_low":g["common_low"],"common_high":g["common_high"]} for g in getattr(a,"gate_skipped",[])],
      "issues":a.issues,
      "bars_data":[{"i":b.index,"time":b.time,"open":b.open,"high":b.high,"low":b.low,"close":b.close,"volume":b.volume,"closed":getattr(b,"closed",True)} for b in bars],
      "norm":[{"high":n.high,"low":n.low,"start":n.start_idx,"end":n.end_idx} for n in a.norm],
      "fractals":[{"kind":f.kind,"price":f.price,"chart_idx":f.chart_idx,"confirm_idx":f.confirm_idx} for f in a.fractals],
      "pens":[{"direction":p.direction,"start_price":p.start_price,"end_price":p.end_price,"start_chart_idx":p.start_chart_idx,"end_chart_idx":p.end_chart_idx,"start_confirm_idx":p.start_confirm_idx,"end_confirm_idx":p.end_confirm_idx} for p in a.pens],
      "segments":[{"direction":s.direction,"pen_start":s.pen_start,"pen_end":s.pen_end,"start_price":s.start_price,"end_price":s.end_price,"peak_price":s.peak_price,"trough_price":s.trough_price,"start_chart_idx":s.start_chart_idx,"end_chart_idx":s.end_chart_idx,"confirm_idx":s.confirm_idx,"confirmed":s.confirmed} for s in a.segments],
      "centers":[{"cid":c.cid,"zd":c.zd,"zg":c.zg,"seg_start":c.seg_start,"seg_end":c.seg_end,"form_direction":c.form_direction,"gg":c.gg,"g":c.g,"d":c.d,"dd":c.dd,"level":c.level,"relation_to_prev":c.relation_to_prev,"prev_cid":c.prev_cid} for c in a.centers],
      "higher_centers":[{"cid":h.cid,"zd":h.zd,"zg":h.zg,"seg_start":h.seg_start,"seg_end":h.seg_end,"gg":h.gg,"g":h.g,"d":h.d,"dd":h.dd,"level":h.level,"prev_cid":h.prev_cid} for h in getattr(a,"higher_centers",[])],
      "trends":a.trends,
      "signals":[{"kind":s.kind,"side":s.side,"price":s.price,"chart_idx":s.chart_idx,"confirm_idx":s.confirm_idx,"title":s.title,"evidence":s.evidence} for s in a.signals]}

if __name__=="__main__": sys.exit(main())
