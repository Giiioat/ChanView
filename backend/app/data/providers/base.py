from abc import ABC, abstractmethod
from datetime import date
import pandas as pd

class MarketDataProvider(ABC):
    @abstractmethod
    def daily_klines(self, symbol: str, start: date, end: date, adjust: str = "qfq") -> pd.DataFrame:
        raise NotImplementedError
