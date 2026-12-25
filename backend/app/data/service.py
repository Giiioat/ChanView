from datetime import date
from decimal import Decimal
from app.data.models import Kline
from app.data.providers.akshare_provider import AkShareProvider

class MarketDataService:
    def __init__(self, provider=None):
        self.provider = provider or AkShareProvider()

    def get_klines(self, symbol: str, start: date, end: date, timeframe: str = "daily", adjust: str = "qfq") -> list[Kline]:
        if timeframe != "daily":
            raise ValueError("V0.1 currently supports daily klines only")
        frame = self.provider.daily_klines(symbol, start, end, adjust)
        rows = []
        for row in frame.to_dict(orient="records"):
            rows.append(Kline(symbol=symbol, timeframe=timeframe, trade_date=row["trade_date"],
                open=Decimal(str(row["open"])), high=Decimal(str(row["high"])), low=Decimal(str(row["low"])),
                close=Decimal(str(row["close"])), volume=Decimal(str(row["volume"])), amount=Decimal(str(row["amount"])), adjust=adjust))
        return sorted(rows, key=lambda item: item.trade_date)
