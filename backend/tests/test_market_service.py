from datetime import date
import pandas as pd
from app.data.service import MarketDataService

class FakeProvider:
    def daily_klines(self, symbol, start, end, adjust="qfq"):
        return pd.DataFrame([{
            "trade_date": date(2024, 1, 2), "open": 10, "high": 11,
            "low": 9, "close": 10.5, "volume": 1000, "amount": 10500,
        }])

def test_market_service_normalizes_provider_rows():
    service = MarketDataService(provider=FakeProvider())
    rows = service.get_klines("600000", date(2024, 1, 1), date(2024, 1, 5))
    assert len(rows) == 1
    assert rows[0].symbol == "600000"
    assert str(rows[0].close) == "10.5"
    assert rows[0].adjust == "qfq"
