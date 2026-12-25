from datetime import date, datetime, timezone
from decimal import Decimal
import json
import sqlite3
from app.data.cache import SQLiteMarketCache
from app.data.models import Kline

def make_kline(source="baostock"):
    return Kline(symbol="600000", trade_date=date(2024, 1, 2), open=Decimal("10"),
        high=Decimal("11"), low=Decimal("9"), close=Decimal("10.5"),
        volume=Decimal("1000"), amount=Decimal("10500"), adjust="qfq", source=source)

def test_cache_round_trip_and_provider_isolation(tmp_path):
    cache = SQLiteMarketCache(tmp_path / "test.sqlite3")
    baostock, sina = make_kline("baostock"), make_kline("sina")
    cache.put([baostock, sina])
    args = ("600000", "daily", "qfq", date(2024, 1, 1), date(2024, 1, 5))
    assert cache.get(*args, provider="baostock") == [baostock]
    assert cache.get(*args, provider="sina") == [sina]

def test_legacy_cache_migration_preserves_rows(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    item = make_kline("akshare")
    fetched = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE market_klines (
            symbol TEXT NOT NULL, timeframe TEXT NOT NULL, adjust TEXT NOT NULL,
            trade_date TEXT NOT NULL, payload TEXT NOT NULL, fetched_at TEXT NOT NULL,
            PRIMARY KEY (symbol, timeframe, adjust, trade_date))""")
        conn.execute("INSERT INTO market_klines VALUES (?, ?, ?, ?, ?, ?)",
            (item.symbol, item.timeframe, item.adjust, item.trade_date.isoformat(),
             json.dumps(item.model_dump(mode="json")), fetched))
    cache = SQLiteMarketCache(path)
    assert cache.get("600000", "daily", "qfq", date(2024, 1, 1),
        date(2024, 1, 5), provider="akshare") == [item]
