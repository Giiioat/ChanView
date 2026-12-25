# DATA-V1 — Market Data Contract

Status: V0.3

## Scope
Daily A-share OHLCV history for one six-digit symbol.

## Canonical fields
symbol, timeframe, trade_date, open, high, low, close, volume, amount, adjust, source. Prices use Decimal. The production adapters normalize volume to shares and amount to CNY: BaoStock and Sina historical daily interfaces report volume in shares; provider-specific conversions must remain inside adapters.

## Invariants
- high >= max(open, close, low)
- low <= min(open, close, high)
- volume and amount are non-negative
- no synthetic bars for non-trading days
- records are sorted ascending by trade_date before analysis
- one response uses exactly one provider for the complete requested date range; never fill gaps by mixing providers
- duplicate dates and out-of-range records are rejected

## Providers and failover
- BaoStock is the primary historical daily provider.
- Sina (through AKShare) is the secondary provider.
- Provider exceptions, empty responses, and invalid records cause the complete request to fail over to the next available provider.
- A failed provider enters a five-minute in-memory cooldown. A successful request resets its health state.
- If every provider is unavailable, the API returns an explicit upstream error; it does not silently synthesize or combine data.
- Symbol search remains on the existing AKShare symbol-list adapter and is independent of historical K-line provider selection.

## Adjustment
Supported modes: qfq (前复权), hfq (后复权), and empty string (不复权). The selected mode is explicit in each response and forms part of the cache key. Adjusted prices are suitable for continuous chart analysis; backtesting must use executable unadjusted prices with corporate-action-aware accounting. Each provider's adjustment implementation is independent; cross-provider adjusted prices may differ slightly.

## Cache
SQLite stores normalized daily records keyed by symbol, timeframe, adjustment mode, provider and trade date. Cache entries expire after six hours by default. Existing caches are migrated in place; the provider value is recovered from the stored K-line payload source field, falling back to akshare for legacy rows without a source. Database path can be overridden using CHANVIEW_DB_PATH; default is ~/.chanview/chanview.sqlite3.

## Symbol lookup
The provider returns symbol, display name and exchange. Exchange classification is an adapter-level convenience, not an exchange-truth source for all special listings.

## Limitations
No raw provider payload retention, adjustment factors, intraday bars, incremental partial-range cache fill, persistent provider-health state, or automated data-source reconciliation. Provider corrections can change historical results. The current five-minute cooldown is process-local and resets when the backend restarts.
