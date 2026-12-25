# DATA-V1 — Market Data Contract

Status: Draft, V0.1.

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
V0.1 defaults to qfq for continuous chart analysis. The selected mode is explicit in the response. Backtesting must later use executable unadjusted prices with corporate-action-aware accounting.

## Limitations
V0.1 does not yet persist raw responses, adjustment factors, symbol metadata, intraday bars, or retry/rate-limit state. Provider corrections can change historical results.
