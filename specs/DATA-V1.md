# DATA-V1 — Market Data Contract

Status: V0.2

## Scope
Daily A-share OHLCV history for one six-digit symbol.

## Canonical fields
symbol, timeframe, trade_date, open, high, low, close, volume, amount, adjust, source. Prices use Decimal. Volume and amount retain provider-native units and must be documented by the provider adapter.

## Invariants
- high >= max(open, close, low)
- low <= min(open, close, high)
- volume and amount are non-negative
- no synthetic bars for non-trading days
- records are sorted ascending by trade_date before analysis

## Adjustment
Supported modes: qfq (前复权), hfq (后复权), and empty string (不复权). The selected mode is explicit in each response and forms part of the cache key. Adjusted prices are suitable for continuous chart analysis; backtesting must use executable unadjusted prices with corporate-action-aware accounting.

## Cache
SQLite stores normalized daily records keyed by symbol, timeframe, adjustment mode and trade date. Cache entries expire after six hours by default. Database path can be overridden using CHANVIEW_DB_PATH; default is ~/.chanview/chanview.sqlite3.

## Symbol lookup
The provider returns symbol, display name and exchange. Exchange classification is an adapter-level convenience, not an exchange-truth source for all special listings.

## Limitations
No raw provider payload retention, adjustment factors, intraday bars, incremental partial-range cache fill, retry/rate-limit orchestration or alternate provider fallback yet. Provider corrections can change historical results.
