"""Sina historical daily K-line adapter via AKShare."""
from datetime import date
import pandas as pd
from app.data.providers.base import MarketDataProvider
from app.data.source_compare import fetch_source_frame, normalize_source_frame

class SinaProvider(MarketDataProvider):
    name = "sina"

    def daily_klines(self, symbol: str, start: date, end: date, adjust: str = "qfq") -> pd.DataFrame:
        raw = fetch_source_frame("sina", symbol, start, end, adjust)
        normalized = normalize_source_frame(raw, "sina", start, end)
        return normalized
