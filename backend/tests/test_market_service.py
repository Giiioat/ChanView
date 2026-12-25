from datetime import date
import pandas as pd
from app.data.service import MarketDataService

class FakeCache:
    def __init__(self):
        self.items = {}
        self.put_calls = 0
    def get(self, symbol, timeframe, adjust, start, end, provider=None):
        return self.items.get((symbol, timeframe, adjust, start, end, provider))
    def put(self, records):
        self.put_calls += 1
        key = ("600000", "daily", "qfq", date(2024, 1, 1), date(2024, 1, 5), records[0].source)
        self.items[key] = records

class FakeProvider:
    def __init__(self):
        self.calls = 0
    def daily_klines(self, symbol, start, end, adjust="qfq"):
        self.calls += 1
        return pd.DataFrame([{"trade_date": date(2024, 1, 2), "open": 10, "high": 11,
            "low": 9, "close": 10.5, "volume": 1000, "amount": 10500}])
    def search_symbols(self, keyword=""):
        return [{"symbol": "600000", "name": "浦发银行", "exchange": "SH"}]

def test_market_service_normalizes_provider_rows_and_caches():
    provider, cache = FakeProvider(), FakeCache()
    service = MarketDataService(provider=provider, cache=cache)
    start, end = date(2024, 1, 1), date(2024, 1, 5)
    rows = service.get_klines("600000", start, end)
    assert len(rows) == 1
    assert rows[0].symbol == "600000"
    assert str(rows[0].close) == "10.5"
    assert rows[0].adjust == "qfq"
    assert rows[0].source == "custom_0"
    assert cache.put_calls == 1
    cached_rows = service.get_klines("600000", start, end)
    assert cached_rows == rows
    assert provider.calls == 1

def test_symbol_search_maps_provider_result():
    service = MarketDataService(provider=FakeProvider(), cache=FakeCache())
    results = service.search_symbols("浦发")
    assert results[0].symbol == "600000"
    assert results[0].exchange == "SH"
