"""Compare A-share daily K-line coverage and values across public sources.

Run from backend/: python -m scripts.compare_market_sources
This is a diagnostic script; it does not alter the production provider.
"""
import argparse
import json
from datetime import date
from pathlib import Path

from app.data.source_compare import SOURCE_NAMES, run_comparison


def parse_args():
    parser = argparse.ArgumentParser(description="Compare A-share daily K-line data sources")
    parser.add_argument("--symbols", default="600000,000001,002466")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2024, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    parser.add_argument("--adjust", choices=("qfq", "hfq", "none"), default="qfq")
    parser.add_argument(
        "--sources", default="tx,baostock,sina,em",
        help="comma-separated sources; available: " + ",".join(SOURCE_NAMES),
    )
    parser.add_argument("--pause-seconds", type=float, default=2.0)
    parser.add_argument("--output", default="results/market_source_comparison.json")
    return parser.parse_args()


def main():
    args = parse_args()
    symbols = [item.strip() for item in args.symbols.split(",") if item.strip()]
    sources = tuple(item.strip() for item in args.sources.split(",") if item.strip())
    unknown = set(sources) - set(SOURCE_NAMES)
    if unknown:
        raise SystemExit(f"Unknown sources: {sorted(unknown)}")
    if not symbols:
        raise SystemExit("At least one symbol is required")

    report = run_comparison(
        symbols=symbols,
        start=args.start,
        end=args.end,
        adjust="" if args.adjust == "none" else args.adjust,
        sources=sources,
        pause_seconds=args.pause_seconds,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nReport saved to: {output.resolve()}")


if __name__ == "__main__":
    main()
