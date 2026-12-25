from datetime import date
import pandas as pd
import pytest
from app.data.service import MarketDataService, MarketDataUnavailableError

class FakeCache:
    def __init__(self):
        self.items, self.writes = {}, []
    def get(self, symbol, timeframe, adjust, start, end, provider=None):
        return self.items.get((symbol, timeframe, adjust, start, end, provider))
    def put(self, records):
        self.writes.append(records)

class FakeProvider:
    def __init__(self, name, frame=None, error=None):
        self.name, self.frame, self.error, self.calls = name, frame, error, 0
    def daily_klines(self, symbol, start, end, adjust):
        self.calls += 1
        if self.error:
            raise self.error
        return self.frame

def valid_frame():
    return pd.DataFrame([{"trade_date": date(2024, 1, 2), "open": 10, "high": 11,
        "low": 9, "close": 10.5, "volume": 1000, "amount": 10500}])

def test_primary_failure_falls_back_and_records_source():
    primary = FakeProvider("baostock", error=TimeoutError("offline"))
    backup = FakeProvider("sina", frame=valid_frame())
    cache = FakeCache()
    service = MarketDataService(providers=[primary, backup], cache=cache)
    rows = service.get_klines("600000", date(2024, 1, 1), date(2024, 1, 5))
    assert [row.source for row in rows] == ["sina"]
    assert primary.calls == backup.calls == 1
    assert cache.writes[0] == rows

def test_invalid_primary_data_triggers_backup():
    invalid = valid_frame()
    invalid.loc[0, "high"] = 8
    service = MarketDataService(providers=[
        FakeProvider("baostock", frame=invalid), FakeProvider("sina", frame=valid_frame())
    ], cache=FakeCache())
    assert service.get_klines("600000", date(2024, 1, 1), date(2024, 1, 5))[0].source == "sina"

def test_empty_primary_triggers_backup():
    service = MarketDataService(providers=[
        FakeProvider("baostock", frame=pd.DataFrame()), FakeProvider("sina", frame=valid_frame())
    ], cache=FakeCache())
    assert service.get_klines("600000", date(2024, 1, 1), date(2024, 1, 5))[0].source == "sina"

def test_all_provider_failures_are_explicit():
    providers = [FakeProvider("baostock", error=TimeoutError()), FakeProvider("sina", error=TimeoutError())]
    service = MarketDataService(providers=providers, cache=FakeCache())
    with pytest.raises(MarketDataUnavailableError):
        service.get_klines("600000", date(2024, 1, 1), date(2024, 1, 5))
