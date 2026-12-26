"""Fetch, cross-check and replay 002466 for PEN-V2 real-market validation."""
from __future__ import annotations

import argparse
import json
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.chan.pipeline import analyze_klines
from app.data.models import Kline
from app.data.source_compare import (
    compare_normalized_frames,
    fetch_source_frame,
    normalize_source_frame,
)
from scripts.analyze_pen_prefix_changes import build_prefix_report


SYMBOL = "002466"
START = date(2024, 1, 1)
END = date(2026, 12, 25)
SOURCES = ("baostock", "sina")


def fetch_with_retry(source: str, attempts: int = 3):
    errors = []
    for attempt in range(attempts):
        try:
            raw = fetch_source_frame(source, SYMBOL, START, END, "qfq")
            normalized = normalize_source_frame(raw, source, START, END)
            if normalized.empty:
                raise RuntimeError(f"{source} returned no rows")
            return normalized
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            if attempt + 1 < attempts:
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{source} failed after {attempts} attempts: {' | '.join(errors)}")


def compare_sources(frames: dict) -> dict:
    if set(frames) != set(SOURCES):
        raise RuntimeError(f"both sources are required; got {sorted(frames)}")
    left = frames["baostock"].set_index("trade_date").sort_index()
    right = frames["sina"].set_index("trade_date").sort_index()
    if not left.index.equals(right.index):
        raise RuntimeError(
            "BaoStock/Sina trading dates differ: "
            f"BaoStock-only={len(left.index.difference(right.index))}, "
            f"Sina-only={len(right.index.difference(left.index))}"
        )

    report = compare_normalized_frames(frames, price_tolerance=0.011)
    pair = report["pairwise"][0]
    for field in ("open", "high", "low", "close"):
        stats = pair["fields"][field]
        if stats["mismatch_count"] != 0:
            raise RuntimeError(f"{field} differs beyond 0.011: {stats}")
    volume_diff = (left["volume"].astype(float) - right["volume"].astype(float)).abs()
    if float(volume_diff.max()) != 0:
        raise RuntimeError(f"BaoStock/Sina volume mismatch: max_abs_diff={volume_diff.max()}")
    amount_diff = (left["amount"].astype(float) - right["amount"].astype(float)).abs()
    if float(amount_diff.max()) > 0.5:
        raise RuntimeError(f"BaoStock/Sina amount mismatch: max_abs_diff={amount_diff.max()}")
    report["strict_checks"] = {
        "same_trade_dates": True,
        "same_row_count": True,
        "ohlc_tolerance": 0.011,
        "ohlc_mismatch_count": 0,
        "volume_max_abs_diff": float(volume_diff.max()),
        "amount_max_abs_diff": float(amount_diff.max()),
        "chosen_source": "baostock",
    }
    return report


def to_klines(frame) -> list[Kline]:
    rows = []
    for item in frame.to_dict(orient="records"):
        rows.append(Kline(
            symbol=SYMBOL,
            timeframe="daily",
            trade_date=date.fromisoformat(str(item["trade_date"])[:10]),
            open=Decimal(str(item["open"])),
            high=Decimal(str(item["high"])),
            low=Decimal(str(item["low"])),
            close=Decimal(str(item["close"])),
            volume=Decimal(str(item["volume"])),
            amount=Decimal(str(item["amount"])),
            adjust="qfq",
            source="baostock",
        ))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("results/002466_validation"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    frames = {}
    for source in SOURCES:
        print(f"Fetching {SYMBOL} from {source} ...", flush=True)
        frames[source] = fetch_with_retry(source)

    source_report = compare_sources(frames)
    raw_klines = to_klines(frames["baostock"])
    result = analyze_klines(raw_klines)
    prefix_report = build_prefix_report(raw_klines)

    source_path = args.output_dir / "source_comparison.json"
    input_path = args.output_dir / "chan_002466_2024-01-01_2026-12-25.json"
    replay_path = args.output_dir / "chan_002466_replayed.json"
    prefix_path = args.output_dir / "chan_002466_pen_prefix_changes.json"

    source_path.write_text(json.dumps(source_report, ensure_ascii=False, indent=2), encoding="utf-8")
    input_payload = {
        "symbol": SYMBOL,
        "adjust": "qfq",
        "source": "baostock",
        "source_comparison": source_report,
        "raw_klines": [item.model_dump(mode="json") for item in raw_klines],
        "pens": result["pens"],
    }
    input_path.write_text(json.dumps(input_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    replay_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    prefix_path.write_text(json.dumps(prefix_report, ensure_ascii=False, indent=2), encoding="utf-8")

    pens = result["pens"]
    print(json.dumps({
        "symbol": SYMBOL,
        "date_range": [START.isoformat(), END.isoformat()],
        "adjust": "qfq",
        "source_rows": {name: len(frame) for name, frame in frames.items()},
        "raw_klines": len(raw_klines),
        "normalized_klines": result["metadata"]["normalized_kline_count"],
        "fractals": result["metadata"]["fractal_count"],
        "pens": len(pens),
        "up_pens": sum(item["direction"] == "up" for item in pens),
        "down_pens": sum(item["direction"] == "down" for item in pens),
        "provisional_pens": sum(item["status"] == "provisional" for item in pens),
        "confirmed_pen_freeze_violation_count": prefix_report["summary"]["confirmed_pen_freeze_violation_count"],
        "files": [str(source_path), str(input_path), str(replay_path), str(prefix_path)],
    }, ensure_ascii=False, indent=2))

    if prefix_report["summary"]["confirmed_pen_freeze_violation_count"]:
        raise SystemExit("PEN-V2 confirmed-pen freeze audit failed")


if __name__ == "__main__":
    main()
