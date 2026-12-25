from datetime import date
import akshare as ak
import pandas as pd
from app.data.providers.base import MarketDataProvider

class AkShareProvider(MarketDataProvider):
    COLUMN_MAP = {"日期":"trade_date", "开盘":"open", "收盘":"close", "最高":"high", "最低":"low", "成交量":"volume", "成交额":"amount"}

    def daily_klines(self, symbol: str, start: date, end: date, adjust: str = "qfq") -> pd.DataFrame:
        code = symbol.strip()
        if not code.isdigit() or len(code) != 6:
            raise ValueError("symbol must be a 6-digit A-share code")
        if adjust not in ("qfq", "hfq", ""):
            raise ValueError("adjust must be qfq, hfq, or empty")
        frame = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start.strftime("%Y%m%d"), end_date=end.strftime("%Y%m%d"), adjust=adjust)
        if frame is None or frame.empty:
            return pd.DataFrame(columns=list(self.COLUMN_MAP.values()))
        frame = frame.rename(columns=self.COLUMN_MAP)
        columns = list(self.COLUMN_MAP.values())
        missing = [name for name in columns if name not in frame.columns]
        if missing:
            raise RuntimeError(f"AkShare response missing columns: {missing}")
        return frame[columns].copy()
