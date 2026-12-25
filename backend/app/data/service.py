from datetime import date
from decimal import Decimal

from app.data.cache import SQLiteMarketCache
from app.data.models import Kline, SymbolInfo
from app.data.providers.akshare_provider import AkShareProvider


class MarketDataService:
    def __init__(self, provider=None, cache=None):
        self.provider = provider or AkShareProvider()
        self.cache = cache or SQLiteMarketCache()

    def get_klines(self, symbol: str, start: date, end: date, timeframe: str = "daily", adjust: str = "qfq") -> list[Kline]:
        code = self._validate_symbol(symbol)
        if start > end:
            raise ValueError("start must be <= end")
        if timeframe != "daily":
            raise ValueError("V0.1 currently supports daily klines only")
        if adjust not in ("qfq", "hfq", ""):
            raise ValueError("adjust must be qfq, hfq, or empty")

        cached = self.cache.get(code, timeframe, adjust, start, end)
        if cached is not None:
            return cached

        frame = self.provider.daily_klines(code, start, end, adjust)
        rows = []
        for row in frame.to_dict(orient="records"):
            rows.append(Kline(
                symbol=code, timeframe=timeframe, trade_date=row["trade_date"],
                open=Decimal(str(row["open"])), high=Decimal(str(row["high"])),
                low=Decimal(str(row["low"])), close=Decimal(str(row["close"])),
                volume=Decimal(str(row["volume"])), amount=Decimal(str(row["amount"])),
                adjust=adjust,
            ))
        rows.sort(key=lambda item: item.trade_date)
        self.cache.put(rows)
        return rows

    def search_symbols(self, keyword: str = "") -> list[SymbolInfo]:
        return [SymbolInfo(**item) for item in self.provider.search_symbols(keyword)]

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        code = symbol.strip()
        if not code.isdigit() or len(code) != 6:
            raise ValueError("symbol must be a 6-digit A-share code")
        return code
