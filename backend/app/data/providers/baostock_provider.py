"""BaoStock daily A-share history adapter; volume is in shares."""
from datetime import date
import pandas as pd
from app.data.providers.base import MarketDataProvider

class BaoStockProvider(MarketDataProvider):
    name = "baostock"

    def daily_klines(self, symbol: str, start: date, end: date, adjust: str = "qfq") -> pd.DataFrame:
        code = self._validate_symbol(symbol)
        if code.startswith(("4", "8")):
            raise RuntimeError("BaoStock does not support Beijing Stock Exchange symbols")
        import baostock as bs
        adjustflag = {"hfq": "1", "qfq": "2", "": "3"}.get(adjust)
        if adjustflag is None:
            raise ValueError("adjust must be qfq, hfq, or empty")
        market = "sh" if code.startswith(("6", "9")) else "sz"
        login = bs.login()
        if getattr(login, "error_code", None) != "0":
            raise RuntimeError(f"BaoStock login failed: {getattr(login, 'error_code', '?')} {getattr(login, 'error_msg', '')}")
        try:
            result = bs.query_history_k_data_plus(
                f"{market}.{code}", "date,open,high,low,close,volume,amount",
                start_date=start.isoformat(), end_date=end.isoformat(),
                frequency="d", adjustflag=adjustflag,
            )
            if getattr(result, "error_code", None) != "0":
                raise RuntimeError(f"BaoStock query failed: {getattr(result, 'error_code', '?')} {getattr(result, 'error_msg', '')}")
            rows, fields = [], list(result.fields)
            while result.next():
                rows.append(result.get_row_data())
            return pd.DataFrame(rows, columns=fields).rename(columns={"date": "trade_date"})
        finally:
            bs.logout()

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        code = str(symbol).strip()
        if len(code) != 6 or not code.isdigit():
            raise ValueError("symbol must be a 6-digit A-share code")
        return code
