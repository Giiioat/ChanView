"""Market data orchestration with whole-range provider failover."""
from datetime import date, datetime
from decimal import Decimal
from app.data.cache import SQLiteMarketCache
from app.data.models import Kline, SymbolInfo
from app.data.providers.akshare_provider import AkShareProvider
from app.data.providers.baostock_provider import BaoStockProvider
from app.data.providers.manager import ProviderManager
from app.data.providers.sina_provider import SinaProvider

class MarketDataUnavailableError(RuntimeError):
    """All configured historical market-data providers failed."""

class MarketDataService:
    def __init__(self, provider=None, cache=None, providers=None, provider_manager=None, cooldown_seconds: float = 300.0):
        configured = providers if providers is not None else ([provider] if provider is not None else [BaoStockProvider(), SinaProvider()])
        for index, item in enumerate(configured):
            if not getattr(item, "name", None):
                item.name = f"custom_{index}"
        self.provider_manager = provider_manager or ProviderManager(configured, cooldown_seconds=cooldown_seconds)
        self.cache = cache or SQLiteMarketCache()
        self.symbol_provider = provider if provider is not None and hasattr(provider, "search_symbols") else AkShareProvider()

    def get_klines(self, symbol: str, start: date, end: date, timeframe: str = "daily", adjust: str = "qfq") -> list[Kline]:
        code = self._validate_symbol(symbol)
        if start > end:
            raise ValueError("start must be <= end")
        if timeframe != "daily":
            raise ValueError("V0.1 currently supports daily klines only")
        if adjust not in ("qfq", "hfq", ""):
            raise ValueError("adjust must be qfq, hfq, or empty")

        errors = []
        for provider in self.provider_manager.available():
            name = provider.name
            cached = self.cache.get(code, timeframe, adjust, start, end, provider=name)
            if cached is not None:
                return cached
            try:
                frame = provider.daily_klines(code, start, end, adjust)
                rows = self._normalize_rows(frame, code, timeframe, adjust, name, start, end)
                if not rows:
                    raise RuntimeError(f"{name} returned no K-line records")
                self.cache.put(rows)
                self.provider_manager.mark_success(provider)
                return rows
            except Exception as exc:
                self.provider_manager.mark_failure(provider, exc)
                errors.append(f"{name}: {type(exc).__name__}: {exc}")

        if not errors:
            errors = [
                f"{name} cooling down ({state['cooldown_remaining_seconds']:.0f}s remaining)"
                for name, state in self.provider_manager.status().items()
            ]
        raise MarketDataUnavailableError(
            "No market data provider could serve the complete requested range. " + "; ".join(errors)
        )

    @staticmethod
    def _normalize_rows(frame, code, timeframe, adjust, source, start, end):
        if frame is None or frame.empty:
            return []
        rows, seen = [], set()
        for row in frame.to_dict(orient="records"):
            trade_date = row["trade_date"]
            if isinstance(trade_date, datetime):
                trade_date = trade_date.date()
            elif not isinstance(trade_date, date):
                trade_date = date.fromisoformat(str(trade_date)[:10])
            if not start <= trade_date <= end:
                raise ValueError(f"provider returned out-of-range date: {trade_date}")
            if trade_date in seen:
                raise ValueError(f"provider returned duplicate date: {trade_date}")
            seen.add(trade_date)
            rows.append(Kline(
                symbol=code, timeframe=timeframe, trade_date=trade_date,
                open=Decimal(str(row["open"])), high=Decimal(str(row["high"])),
                low=Decimal(str(row["low"])), close=Decimal(str(row["close"])),
                volume=Decimal(str(row["volume"])), amount=Decimal(str(row["amount"])),
                adjust=adjust, source=source,
            ))
        rows.sort(key=lambda item: item.trade_date)
        return rows

    def search_symbols(self, keyword: str = "") -> list[SymbolInfo]:
        return [SymbolInfo(**item) for item in self.symbol_provider.search_symbols(keyword)]

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        code = symbol.strip()
        if not code.isdigit() or len(code) != 6:
            raise ValueError("symbol must be a 6-digit A-share code")
        return code
