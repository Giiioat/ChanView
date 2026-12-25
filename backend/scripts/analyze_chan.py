from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from app.chan.pipeline import analyze_klines
from app.data.service import MarketDataService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch daily A-share klines and run ChanView K-line, fractal and pen analysis."
    )
    parser.add_argument("--symbol", default="600000", help="six-digit A-share code")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2024, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    parser.add_argument("--adjust", choices=("qfq", "hfq", ""), default="qfq")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="JSON output path (default: results/chan_<symbol>_<start>_<end>.json)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.start > args.end:
        raise SystemExit("--start must be <= --end")

    klines = MarketDataService().get_klines(
        symbol=args.symbol,
        start=args.start,
        end=args.end,
        timeframe="daily",
        adjust=args.adjust,
    )
    if not klines:
        raise SystemExit("No historical K-line records returned by the providers.")

    result = analyze_klines(klines)
    output = args.output or Path("results") / f"chan_{args.symbol}_{args.start}_{args.end}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    metadata = result["metadata"]
    print(f"Symbol: {metadata['symbol']}")
    print(f"Period: {metadata['start_date']} -> {metadata['end_date']}")
    print(f"Source(s): {', '.join(metadata['sources'])}")
    print(f"Raw / normalized K-lines: {metadata['raw_kline_count']} / {metadata['normalized_kline_count']}")
    print(f"Fractals: {metadata['fractal_count']}; pens: {metadata['pen_count']}")
    print(f"Initial direction: {metadata['initial_direction'] or 'not initialized'}")
    print(f"JSON written to: {output.resolve()}")


if __name__ == "__main__":
    main()
