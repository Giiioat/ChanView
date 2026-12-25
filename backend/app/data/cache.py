"""Small SQLite cache for normalized market data records."""
import json
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from app.data.models import Kline

DEFAULT_DB = Path.home() / ".chanview" / "chanview.sqlite3"


class SQLiteMarketCache:
    def __init__(self, db_path: str | Path | None = None, ttl_seconds: int = 21600):
        self.db_path = Path(db_path or os.getenv("CHANVIEW_DB_PATH", DEFAULT_DB))
        self.ttl_seconds = ttl_seconds
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=20)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS market_klines (
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    adjust TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY (symbol, timeframe, adjust, trade_date)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_market_klines_lookup
                ON market_klines(symbol, timeframe, adjust, trade_date)
            """)

    def get(self, symbol: str, timeframe: str, adjust: str, start: date, end: date) -> list[Kline] | None:
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT payload, fetched_at FROM market_klines
                WHERE symbol=? AND timeframe=? AND adjust=? AND trade_date BETWEEN ? AND ?
                ORDER BY trade_date
            """, (symbol, timeframe, adjust, start.isoformat(), end.isoformat())).fetchall()
        if not rows:
            return None
        newest_fetch = max(datetime.fromisoformat(row["fetched_at"]) for row in rows)
        now = datetime.now(timezone.utc)
        if newest_fetch.tzinfo is None:
            newest_fetch = newest_fetch.replace(tzinfo=timezone.utc)
        if now - newest_fetch > timedelta(seconds=self.ttl_seconds):
            return None
        return [Kline.model_validate(json.loads(row["payload"])) for row in rows]

    def put(self, records: list[Kline]) -> None:
        if not records:
            return
        fetched_at = datetime.now(timezone.utc).isoformat()
        payloads = []
        for item in records:
            payload = item.model_dump(mode="json")
            payloads.append((
                item.symbol, item.timeframe, item.adjust, item.trade_date.isoformat(),
                json.dumps(payload, ensure_ascii=False), fetched_at,
            ))
        with self._connect() as conn:
            conn.executemany("""
                INSERT INTO market_klines(symbol, timeframe, adjust, trade_date, payload, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, timeframe, adjust, trade_date) DO UPDATE SET
                    payload=excluded.payload, fetched_at=excluded.fetched_at
            """, payloads)
