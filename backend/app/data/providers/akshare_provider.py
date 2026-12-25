from datetime import date

import akshare as ak
import pandas as pd

from app.data.providers.base import MarketDataProvider


class AkShareProvider(MarketDataProvider):
    COLUMN_MAP = {
        "日期": "trade_date", "开盘": "open", "收盘": "close",
        "最高": "high", "最低": "low", "成交量": "volume", "成交额": "amount",
    }

    def daily_klines(self, symbol: str, start: date, end: date, adjust: str = "qfq") -> pd.DataFrame:
        code = self._validate_symbol(symbol)
        if adjust not in ("qfq", "hfq", ""):
            raise ValueError("adjust must be qfq, hfq, or empty")
        frame = ak.stock_zh_a_hist_em(
            symbol=code, period="daily", start_date=start.strftime("%Y%m%d"),
            end_date=end.strftime("%Y%m%d"), adjust=adjust,
        )
        if frame is None or frame.empty:
            return pd.DataFrame(columns=list(self.COLUMN_MAP.values()))
        frame = frame.rename(columns=self.COLUMN_MAP)
        columns = list(self.COLUMN_MAP.values())
        missing = [name for name in columns if name not in frame.columns]
        if missing:
            raise RuntimeError(f"AkShare response missing columns: {missing}")
        return frame[columns].copy()

    def search_symbols(self, keyword: str = "") -> list[dict[str, str]]:
        frame = ak.stock_info_a_code_name()
        if frame is None or frame.empty:
            return []
        frame = frame.rename(columns={"code": "symbol", "name": "name"})
        if not {"symbol", "name"}.issubset(frame.columns):
            raise RuntimeError("AkShare stock list response has unexpected columns")
        keyword = keyword.strip().lower()
        if keyword:
            mask = (
                frame["symbol"].astype(str).str.lower().str.contains(keyword, regex=False)
                | frame["name"].astype(str).str.lower().str.contains(keyword, regex=False)
            )
            frame = frame.loc[mask]
        results = []
        for row in frame.head(30).to_dict(orient="records"):
            symbol = str(row["symbol"]).zfill(6)
            if symbol.startswith(("6", "9")):
                exchange = "SH"
            elif symbol.startswith(("4", "8")):
                exchange = "BJ"
            else:
                exchange = "SZ"
            results.append({"symbol": symbol, "name": str(row["name"]), "exchange": exchange})
        return results

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        code = symbol.strip()
        if not code.isdigit() or len(code) != 6:
            raise ValueError("symbol must be a 6-digit A-share code")
        return code
