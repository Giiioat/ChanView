from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.data.models import Kline, SymbolInfo
from app.data.service import MarketDataService

router = APIRouter()
service = MarketDataService()


@router.get("/symbols", response_model=list[SymbolInfo])
def search_symbols(keyword: str = Query("", min_length=0, max_length=40)):
    try:
        return service.search_symbols(keyword)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Symbol provider error: {exc}") from exc


@router.get("/klines", response_model=list[Kline])
def get_klines(
    symbol: str = Query(..., description="Six-digit A-share code, e.g. 600000"),
    start: date = Query(...),
    end: date = Query(...),
    timeframe: str = Query("daily", pattern="^(daily)$"),
    adjust: str = Query("qfq", pattern="^(qfq|hfq|)$"),
) -> list[Kline]:
    if start > end:
        raise HTTPException(status_code=400, detail="start must be <= end")
    try:
        return service.get_klines(symbol, start, end, timeframe, adjust)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data provider error: {exc}") from exc
