from datetime import date
from decimal import Decimal

from app.data.cache import SQLiteMarketCache
from app.data.models import Kline


def test_sqlite_cache_round_trip(tmp_path):
    cache = SQLiteMarketCache(tmp_path / "test.sqlite3")
    item = Kline(
        symbol="600000", trade_date=date(2024, 1, 2), open=Decimal("10"),
        high=Decimal("11"), low=Decimal("9"), close=Decimal("10.5"),
        volume=Decimal("1000"), amount=Decimal("10500"), adjust="qfq",
    )
    cache.put([item])
    rows = cache.get("600000", "daily", "qfq", date(2024, 1, 1), date(2024, 1, 5))
    assert rows is not None
    assert len(rows) == 1
    assert rows[0].close == Decimal("10.5")
