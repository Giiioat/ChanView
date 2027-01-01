# CR-031：CR-030 独立复审与测试

- Date: 2027-01-01
- Reviewer: ChatGPT independent reviewer
- Branch: develop
- Code-under-review SHA: `b6e529771076b88ac992e36e3544e6a0da7cdb8b`
- Review-artifact HEAD at review start: `b6e529771076b88ac992e36e3544e6a0da7cdb8b`
- Review type: independent follow-up review of CR-028 / CR-029 implementation

## 1. Scope and evidence boundary

本轮复审 CR-030 对 CR-028 的 BT-003、BT-004、NEST-001，以及 CR-029 的 API-001 修复；同时检查 CR-027 30m 全日聚合验证的新增测试。

已重新读取：
- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-028-follow-up-review.md`
- `tests/reviews/CR-029-multilevel-1m-data-availability.md`
- `tests/reviews/CR-030-response.md`
- `specs/chan108-v1.md`，重点 §10.3、§11.1、§11.5、§11.6、§11.7

HEAD 经 GitHub 再次确认仍为 `b6e529771076b88ac992e36e3544e6a0da7cdb8b`。该提交的父提交为 `e5cfafffc8358c8e502d0a0c137bb3747f4d1f1b`，两者之间只有一个实现提交。与上一轮代码基线相比，改动文件为：
- `chanview/backtest.py`
- `chanview/multilevel.py`
- `chanview/server.py`
- `chanview/sources.py`
- `static/app.js`
- `tests/test_v2.py`
- 新增 `tests/reviews/CR-030-response.md`，并更新 `REVIEW-INDEX.md`

本轮未修改任何产品、源码、测试或规格文件。

## 2. Findings summary

| Finding | Severity | 本轮状态 | 置信度 |
|---|---:|---|---|
| BT-003 — 同日首次卖出受阻后丢失，而非 T+1 DEFER | P1 | **Fixed / Verified at b6e5297** | High |
| BT-004 — 周线盘整底背驰无法通过真实 D2 路径成为 formal | P2 | **Fixed / Verified at b6e5297（限显式 opt-in）** | High |
| API-001 — /api/multi 细周期失败时静默省略，缺少逐级诊断 | P1 | **Needs Verification（核心修复已核实，缓存回退测试矩阵不完整）** | High for code path; incomplete runtime matrix |
| NEST-001 — §11.5 因果否证边界覆盖 | P1 | **Coverage Gap / Needs Verification，保持开放** | High |
| CR-027 — 30m 全历史日聚合比较 | — | 新增全 625 日比较测试通过；真实数据范围仍限 002466 / 30m | High within tested scope |

## 3. BT-003 — verified

**Rule basis:** confirmed project decision, `specs/chan108-v1.md` §11.6. Same-day sell is DEFER, not cancellation; a deferred sell survives blocked bars and is not replaced by later signals. A fresh non-deferred sell blocked on/after D+1 remains one-shot.

**Implementation:** `chanview/backtest.py::causal_execute_events`. In the `_exec_price(...) is None` sell branch, the implementation now enters DEFER when either `sell_deferred` is already true or the blocked execution bar is still `buy_day`:
`sell_deferred=True; defer=True`.

**Regression evidence:** `tests/test_v2.py::test_cr030_bt003_same_day_blocked_first_sell_enters_defer` exercises:
1. buy fills on the buy day;
2. first sell execution attempt is suspended on that same day;
3. the original sell remains pending and fills at the next day's first tradable open;
4. a later sell signal does not replace the deferred original;
5. a fresh sell first blocked on D+1 remains one-shot and expires.

This directly covers the missing combined same-day + blocked-bar branch identified in CR-028. The state transition now matches §11.6. **BT-003 is Fixed / Verified at this exact SHA.**

## 4. BT-004 — verified, opt-in scope only

**Rule basis:** confirmed project decision, `specs/chan108-v1.md` §10.3 and CR-026: weekly `pan_divergence_bottom` can be treated as a buy only when `weekly_pan_bottom_as_buy=True`; default remains exit/wait, and the exception must not leak to other levels.

**Implementation path:**
- `chanview/multilevel.py::build_formal_linkage` sets weekly pan-bottom formal only when the explicit opt-in is true and no coarser contradiction exists.
- `analyze_multi` forwards the option into `build_formal_linkage`.
- `chanview/backtest.py::discover_multilevel_signals` forwards the same option to `analyze_multi`, then converts a formal weekly pan-bottom to a buy event only through the existing `_pan_bottom_is_buy` gate.

**Regression evidence:** `tests/test_v2.py::test_cr030_bt004_weekly_pan_bottom_reachable_via_real_d2` calls the real `analyze_multi → build_formal_linkage` path and then `discover_multilevel_signals`; it does not inject a mocked formal row. Opt-in ON produces formal weekly pan-bottom rows and buy events; default OFF produces no formal weekly pan-bottom buy event.

The test uses deterministic synthetic bars, not a live weekly provider series. That is sufficient to verify reachability and option gating through the production functions, but it is not a real-market data validation. **BT-004 is Fixed / Verified for the opt-in contract at this SHA.**

## 5. API-001 — core fix present; full acceptance matrix not yet verified

**Rule basis:** confirmed project decision, `specs/chan108-v1.md` §11.1. A finer locator level is independently fetched and must not be fabricated from the 30m backbone or mixed into backbone price comparisons.

**Code path checked:**
- `chanview/sources.py::fetch_period` records provider attempts, status, raw/cleaned counts and provider errors.
- `build_level_chain_for(..., diagnostics=dict)` records per-level status and returns the extended 4-tuple when diagnostics are requested, while preserving the legacy 3-tuple otherwise.
- `chanview/server.py` passes diagnostics through the `/api/multi` fetch/cache path and includes `level_status` in normal and backbone-error payloads.
- `static/app.js::renderMultiCharts` creates an explicit missing-level label; `loadMulti` includes status, error, counts and provider attempts in the text panel.
- The inspected code does not synthesize 1m from 30m. Locator bars remain separately fetched and labelled.

**Tests observed:** `test_cr030_api001_level_status_available_unavailable_empty` covers 1m available, unavailable provider path, invalid bars removed by cleaning, propagation of provider-level `empty_after_cleaning`, preservation of the legacy 3-tuple, and handler payload carrying `level_status` while omitting the unavailable chart.

**Remaining acceptance gap:** CR-029 explicitly required a deterministic provider-failure + cache-success case. The new test does not exercise the actual `server.py::_chain_fetch` cache fallback; its injected fetchers bypass that closure. It also does not deterministically exercise the combined all-provider-failure + cache-miss path through the handler. Therefore the cache fallback and its diagnostic propagation are not independently verified by the added tests. The live 002466 provider result described in Opus's response was not independently reproduced by this reviewer.

**Disposition:** the original silent-omission code path has been replaced with per-level status reporting and the main provider-failure/cleaning cases are covered. However, the full CR-029 acceptance matrix is incomplete. Keep API-001 **Needs Verification** until tests cover cache success and cache miss through the real handler fetch path, and the live 1m result is independently recorded if live availability is claimed. This is not a claim that 1m must always be available from external providers.

## 6. NEST-001 — remains open

**Rule basis:** frozen project decision in `specs/chan108-v1.md` §11.5 and CR-022: strict extreme break, window-in-span provenance, and center/extension knowability are governed by candidate confirmation time. Equality is not a break.

The new `test_cr030_nest001_boundary_matrix` adds useful cases:
- upward mirror for straddling-segment extreme provenance;
- pen-endpoint-only in-span extreme;
- candidate-price equality;
- ordinary center fully contained in the parent span;
- ordinary center with a constituent segment outside the parent span;
- center becoming knowable only after candidate confirmation.

The implementation in `_find_causal_signal_in_span` still uses strict `>` / `<` for break comparison and checks center constituent-span containment plus confirmation time. The added tests strengthen coverage, and prior CR-021 tests still cover the higher-center extension confirmation-time boundary.

However, these tests do not constitute a complete proof of all §11.5 combinations, and no new real-data/prefix audit specifically isolates each new boundary. The existing test suite also does not convert a coverage gap into a theory proof. **NEST-001 remains Coverage Gap / Needs Verification**; do not close it in the index.

## 7. CR-027 full daily aggregation comparison

`test_cr030_cr027_full_daily_aggregation_compare` reads the pinned 002466 30m fixture, cleans it, aggregates daily, and compares every daily bar's open, close, high, low and volume against all constituent 30m bars. It asserts 625 daily groups and contiguous aggregate indices. This is materially stronger than the prior day-0-only check.

Scope remains one symbol, one 30m raw fixture, 625 daily groups. It does not validate 1m/5m provider data or multi-symbol behavior.

## 8. Test and CI evidence

Reviewer independently inspected GitHub Actions run **53154870901** for exact SHA `b6e529771076b88ac992e36e3544e6a0da7cdb8b`.

- Workflow: ChanView Review Tests
- Event: push
- Jobs: `test` and `cr006-reproduce`, both completed successfully.
- Both jobs checked out the requested SHA and verified `git rev-parse HEAD` equals it.
- Focused command: `python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py` → **33 passed**.
- Full command: `python -m pytest -q --junitxml=results-full.xml` → **83 passed**.
- CR-006 reproduction: pinned daily and 30m fixture SHA-256 checks matched; before/after sample600, daily and 30m results matched saved assets; final output **`RESULT: MATCH`**.
- JUnit XML artifacts were uploaded by the workflow. The logs directly show the executed commands and pass counts.

Reviewer did not run local pytest. No live `/api/multi?code=002466` request was run by the reviewer. Opus's local 83-pass claim is not used as independent evidence; the exact-SHA Actions run is.

## 9. Three-pass self-audit

- **Pass A — Rule and scope:** BT-003 is checked against frozen §11.6 DEFER; BT-004 against the explicit §10.3/CR-026 opt-in; API-001 against §11.1 data-source semantics; NEST-001 against frozen §11.5. No implementation detail is promoted to original Chan theory.
- **Pass B — Code and execution:** reviewed the modified source paths, downstream D2 event conversion, frontend missing-level rendering, and actual assertions. The cache fallback path remains the explicit unverified test gap.
- **Pass C — Consistency and falsifiability:** compared CR-028/029, CR-030 response, current index, and exact-SHA code. BT-003 and BT-004 have direct new regression evidence; API-001's core behavior changed but cache acceptance is not fully covered; NEST-001 remains open. No prior finding is closed solely from Opus's claim.

## 10. Conclusion and next actions

- **BT-003: Fixed / Verified.**
- **BT-004: Fixed / Verified**, limited to explicit opt-in and the real D2 function path; the regression data is synthetic.
- **API-001: Needs Verification** until cache-success/cache-miss paths are covered deterministically through the real `/api/multi` fetch path; live provider result remains independently unverified.
- **NEST-001: Coverage Gap / Needs Verification** remains open.
- CR-027 full 625-day 30m→daily aggregation comparison passes within its stated single-symbol scope.

Reviewer made no product/source/test/spec changes.
