from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Adjustment = Literal["qfq", "hfq", ""]


class Kline(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    symbol: str
    timeframe: str = "daily"
    trade_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal = Field(ge=0)
    amount: Decimal = Field(ge=0)
    adjust: Adjustment = ""
    source: str = "akshare"

    @model_validator(mode="after")
    def validate_ohlc(self):
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must be >= open, close and low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must be <= open, close and high")
        return self


class SymbolInfo(BaseModel):
    symbol: str
    name: str
    exchange: str | None = None
