from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal

from app.chan.klines import normalize_klines
from app.data.service import MarketDataService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch A-share daily klines and inspect ChanView inclusion normalization."
    )
    parser.add_argument("--symbol", default="600000", help="six-digit A-share code")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2024, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    parser.add_argument("--adjust", choices=("qfq", "hfq", ""), default="qfq")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    service = MarketDataService()
    raw = service.get_klines(
        symbol=args.symbol,
        start=args.start,
        end=args.end,
        timeframe="daily",
        adjust=args.adjust,
    )
    result = normalize_klines(raw)

    print(f"Symbol: {args.symbol}")
    print(f"Period: {args.start} -> {args.end}")
    print(f"Adjustment: {args.adjust or 'none'}")
    print(f"Raw bars: {len(raw)}")
    print(f"Normalized bars: {len(result.bars)}")
    if raw:
        ratio = Decimal(len(result.bars)) / Decimal(len(raw))
        print(f"Normalized/raw ratio: {ratio:.4f}")
    print(f"Direction initialized: {result.direction_initialized}")
    print(f"Initial direction: {result.initial_direction}")

    if not result.bars:
        print("No normalized bars were produced for this input.")
        return

    print("\nindex | date range | low -> high | direction | raw indexes | raw count")
    for index, bar in enumerate(result.bars):
        direction = bar.direction.value if bar.direction else "undirected"
        print(
            f"{index:>5} | {bar.start_date} -> {bar.end_date} | "
            f"{bar.low} -> {bar.high} | {direction:<10} | "
            f"{bar.start_raw_index}-{bar.end_raw_index} | {bar.raw_count}"
        )


if __name__ == "__main__":
    main()
