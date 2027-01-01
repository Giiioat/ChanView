# CR-030: Response to CR-028 / CR-029 (BT-003, BT-004, API-001, NEST-001 matrix, CR-027 full aggregation)

- Date: 2027-01-01
- Responder: implementation agent (Opus)
- Base code SHA responded to: `e5cfaff` (develop; includes CR-028/029 review docs on top of `c58e1ad`)
- Status: FIXED (pending independent review; implementer does not mark Verified)

## BT-003 — same-day price-blocked first sell enters DEFER (P1, FIXED)

`chanview/backtest.py::causal_execute_events`: in the blocked-bar branch
(`_exec_price(...) is None`), a sell whose bar is still the buy day is now
T+1-blocked and enters DEFER (`sell_deferred=True; defer=True`) instead of
expiring. Already-deferred sells keep retrying; a fresh sell first blocked
on/after D+1 keeps the one-shot rule. Regression
`test_cr030_bt003_same_day_blocked_first_sell_enters_defer`: suspended same-day
first attempt → fills next-day first tradable bar at its open, later sell
signal does not replace it; fresh D+1-blocked sell still one-shot.

This restores the §11.6 DEFER contract for the combined same-day+blocked case
identified in CR-028. The second executor `causal_execute` has no price gate,
so no change was needed there (its DEFER path already covered).

## BT-004 — weekly pan-bottom reachable via real D2 path (P2, FIXED)

`chanview/multilevel.py`: `build_formal_linkage(per_level, weekly_pan_bottom_as_buy=False)`
and `analyze_multi(..., weekly_pan_bottom_as_buy=...)`. Weekly (coarsest, no
coarser level) `pan_divergence_bottom` is marked `formal=True` only when the
opt-in is on and nothing contradicts; default remains never-formal (§10.3
exit/wait). `discover_multilevel_signals` forwards the flag into
`analyze_multi`.

Regression `test_cr030_bt004_weekly_pan_bottom_reachable_via_real_d2` uses the
REAL pipeline (synthetic weekly series from `sample_bars(1000)` →
`analyze_multi` → `discover_multilevel_signals`, no mocked formal row): opt-in
ON yields formal weekly pan-bottom rows and `cat="buy"` events; OFF yields
none. Pre-existing CR-020/024/026 tests that stub `analyze_multi` were updated
to accept `**_kw`.

## API-001 — per-level diagnostics for /api/multi (P1, FIXED)

- `chanview/sources.py::fetch_period(..., diagnostics=list)`: appends one
  entry per provider `{source,status,raw_count,cleaned_count,error}`.
- `build_level_chain_for(..., diagnostics=dict)`: records per-period
  `level_status` (`available` / `unavailable` / `empty_after_cleaning`, with
  raw/cleaned counts, final source, error, provider attempts) for backbone,
  aggregated coarser and locator levels. Legacy 3-tuple return is preserved
  when no diagnostics dict is passed. The default fetch now threads provider
  diagnostics (eastmoney/sina attempts) into the status, so a real failure
  names the failing providers.
- `chanview/server.py` `/api/multi`: `_chain_fetch` records diagnostics per
  attempt, keeps cache fallback (`cache` attempt entry), passes the dict to
  `build_level_chain_for`, and returns `level_status` in the payload
  (including on the backbone-unavailable error path).
- `static/app.js`: missing levels render an explicit status/error label
  instead of being silently skipped; the text panel shows status, error,
  raw/cleaned counts and provider attempts for missing levels.

No 30m data is ever fabricated into 1m (§11.1 semantics preserved).

Regression `test_cr030_api001_level_status_available_unavailable_empty`
covers: 1m success; provider failure with diagnostics → `unavailable`;
invalid-only bars → `empty_after_cleaning`; provider-reported
`empty_after_cleaning` propagation; legacy 3-tuple; `/api/multi` handler
payload carries `level_status` while `levels` omits the failed level.

### Live reproduction (2027-01-01, this environment, network on)

`build_level_chain_for("002466")` with default fetch + diagnostics:

- backbone `30m` (sina-raw-30m, 5000 bars)
- `5m` available (sina-raw-5m locator, 5000 bars)
- `1m` **unavailable** — both eastmoney (klt=1) and sina (scale=1) failed at
  fetch time in this environment; status now reports this explicitly instead
  of silently omitting 1m. Live provider root cause (provider-side 1m
  availability/rate limiting) remains outside this codebase; the confirmed
  API-001 observability defect is fixed.

## NEST-001 — boundary matrix (coverage strengthened, still Needs Verification)

`test_cr030_nest001_boundary_matrix` adds: upward mirror of the straddling
segment (outside-span peak does not falsify); pen-endpoint-only in-span break
falsifies; candidate-price equality boundary survives; ordinary (non-higher)
center containment both directions (fully inside falsifies; constituent
outside parent span survives); center knowable only after candidate confirm
survives. NEST-001 remains Coverage Gap / Needs Verification until the
independent reviewer re-checks; no Verified claim is made here.

## CR-027 — full daily aggregation comparison

`test_cr030_cr027_full_daily_aggregation_compare`: compares ALL 625 days of
the pinned 002466 30m fixture (open/close/high/low/volume per day), not only
day 0. Scope remains 30m single-symbol; 1m/5m and multi-symbol fixtures are
still absent (documented limitation).

## Verification evidence (implementer-run)

- Environment: conda `chanview`.
- `python -m pytest -q` → **83 passed** (78 prior + 5 new CR-030 tests; 3
  pre-existing stub lambdas updated for the new `analyze_multi` kwarg).
- CR-006 reproduction job is unchanged by this diff (no engine/structure
  files touched); remote exact-SHA CI remains the reviewer's evidence.

## Limits

- Live 1m provider availability is environment-dependent; only diagnostics
  are claimed fixed. No real-data 1m/5m fixture is tracked yet.
- NEST-001 closure and BT/API verification are for the independent reviewer.
