# CR-028：CR-022～CR-027 独立复审

- Date: 2027-01-01
- Reviewer: ChatGPT independent reviewer
- Branch: `develop`
- Code-under-review SHA: `c58e1add37178c3197ba360bda086d0c3eed1e5e`
- Review-artifact HEAD at review start: `c58e1add37178c3197ba360bda086d0c3eed1e5e`
- Review type: independent follow-up review
- Prior reviewed product-code snapshot: `fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`

## 1. Scope and evidence

本轮复审自上次代码快照以来的 8 个提交（`7a32aac..c58e1ad`），覆盖：

- `chanview/backtest.py`
- `chanview/multilevel.py`
- `chanview/cli.py`
- `chanview/server.py`
- `tests/test_v2.py`
- `specs/chan108-v1.md`
- CR-021 response、CR-022～CR-027 决策记录及 REVIEW-INDEX。

已重新读取 `REVIEW-PROTOCOL.md`、`REVIEW-BASELINE.md`、`REVIEW-INDEX.md`、CR-021 报告与回复，以及当前 `specs/chan108-v1.md`。适用规则以当前规格和明确用户决策为准；不把工程实现细节冒充缠论原文。

本轮主要检查：
1. NEST-001 §11.5 三层否证窗口及 CR-021 Gap A/B 实现；
2. CR-023 §11.6 T+1 DEFER 两个执行器；
3. CR-024 多级别回测入口、骨干轴和 CLI/API 接线；
4. CR-025 H2 原型隔离；
5. CR-026 周线盘整底背驰 opt-in，尤其单级别与 D2 正式联立路径；
6. CR-027 30m 真实数据基准。

## 2. Changes since previous reviewed code snapshot

`7a32aac589e648f91eaf46391960d83af14aefeb` → `c58e1add37178c3197ba360bda086d0c3eed1e5e`：8 commits，14 changed files。

产品/测试/规格变化：
- `backtest.py`: +118/-27
- `multilevel.py`: +32/-3
- `cli.py`: +13/-4
- `server.py`: +18/-5
- `tests/test_v2.py`: +295/-11
- `specs/chan108-v1.md`: +36/-11

另有 CR-021 response、CR-022～CR-027 决策记录和 REVIEW-INDEX 文档变更。

## 3. Findings

| Finding | Severity | Status | Confidence |
|---|---:|---|---|
| BT-003 — 同日被阻塞的卖单没有进入 T+1 DEFER | P1 | Confirmed | High |
| BT-004 — 周线盘整底背驰无法通过真实 D2 formal-linkage 路径进入回测 | P2 | Confirmed | High |
| NEST-001 — §11.5 Gap A/B | P1 | Coverage Gap / Needs Verification（保持开放） | Medium |
| CR-027 分钟线真实数据验证范围 | P2 | Partial coverage / documented limitation | High |

### BT-003 — 同日被阻塞的卖单没有进入 T+1 DEFER

**Rule basis:** confirmed project decision, `specs/chan108-v1.md` §11.6 and `CR-023-t1-defer-decision.md`. This is an explicit user decision, not a claim about original theory.

**Code:** `chanview/backtest.py::causal_execute_events` (around lines 260–282).

**Evidence chain:**
1. §11.6 says a sell whose execution bar is still the buy day is T+1-blocked and must remain pending; the deferred sell retries on later bars and skips limit-locked/suspended bars until the first tradable bar.
2. Current executor calls `_exec_price(...)` before checking whether `day == buy_day`.
3. If `_exec_price` returns `None` on the first same-day sell execution bar, control enters the blocked-bar branch. It sets `defer=True` only when `sell_deferred` was already true.
4. On this first attempt `sell_deferred` is still false, so `defer` remains false and `if filled or not defer` clears `pending`. The sell order is lost instead of being marked T+1-deferred.

**Concrete counterexample satisfying §11.6 preconditions:**
- Buy fills on a tradable bar on day D.
- A sell signal is discovered and its next-bar execution attempt is also on day D.
- That execution bar is suspended (zero volume and flat OHLC) or limit-down locked, so `_exec_price` returns `None`.
- A later bar on day D+1 is tradable.

Expected by §11.6: preserve the sell order through the blocked same-day attempt and fill at the first tradable bar on/after D+1. Actual branch behavior: clear `pending` on day D; no sell occurs on D+1.

**Existing test coverage:** CR-023's test covers (a) a tradable same-day bar blocked by T+1 and then next-day fill, and (b) a blocked next-day bar after the order has already been marked deferred. It does not cover the combined case above: the *first* execution attempt is both same-day and price-blocked.

**Disposition:** Confirmed implementation mismatch by direct branch/state trace. The exact-SHA CI run passed, but it cannot establish this missing scenario. Required regression: first same-day execution bar blocked, next-day tradable bar fills the same original sell; also assert later sell signals do not replace it.

### BT-004 — Weekly PAN bottom is unreachable through actual D2 formal-linkage path

**Rule basis:** confirmed project decision, `specs/chan108-v1.md` §10.3 and `CR-026-weekly-pan-exception.md`. With opt-in enabled, only weekly `pan_divergence_bottom` is classified as a buy; CR-026 response explicitly claims D2 inclusion is covered.

**Code:**
- `chanview/multilevel.py::build_formal_linkage` (around lines 320–355).
- `chanview/backtest.py::discover_multilevel_signals` (around lines 300–350).

**Evidence chain:**
1. `build_formal_linkage` initializes `formal = bool(coarse)`. For the coarsest `weekly` level, there is no coarser level, so the row cannot become formal.
2. Independently, the same function explicitly forces both `pan_divergence_bottom` and `pan_divergence_top` to `formal = False`.
3. `discover_multilevel_signals` iterates D2 rows only when `r.get("formal")` is true. The weekly PAN-bottom classification branch is therefore never reached for rows produced by the real `build_formal_linkage` path.
4. The CR-026 test monkeypatches `analyze_multi` to return a fabricated `formal_linkage` row with `formal: True`. That bypasses the real `build_formal_linkage` behavior and does not prove production D2 reachability.

**Impact:** `weekly_pan_bottom_as_buy=True` works for the isolated predicate/single-level classification and for an injected D2 row, but the actual multilevel D2 pipeline cannot produce the weekly PAN-bottom buy event. The advertised opt-in is therefore only partially wired.

**Disposition:** Confirmed production-path reachability defect. Required regression: construct real per-level analyses including a weekly PAN-bottom and run `build_formal_linkage` → `analyze_multi` → `discover_multilevel_signals`; assert the event is included only when opt-in is true. The test must not mock a pre-approved `formal_linkage` row.

### NEST-001 — §11.5 Gap A/B remains unverified

**Rule basis:** user-frozen project rule, `specs/chan108-v1.md` §11.5 and CR-022. The freeze resolves governance only; it does not verify implementation.

**Positive evidence:** current code:
- Recomputes in-span extremes for boundary-straddling segments from in-span bars and in-span pen endpoints rather than importing whole-segment extrema.
- Uses center end-segment confirmation time, and requires the center's outer span to remain inside the parent span.

**Remaining coverage limitations:**
- Gap A test covers a downward straddling segment with an outside-span low and an in-span bar low counterexample. It does not cover the upward mirror, equality boundary, or a pen-endpoint-only in-span extreme.
- Gap B test exercises a higher-center extension; it does not independently exercise an ordinary center, nor the full constituent-segment containment boundary in both directions.
- No reviewer-run targeted reproduction was available in this environment.

**Disposition:** Keep NEST-001 at Coverage Gap / Needs Verification. Do not mark Verified based on the two CR-021 tests or the user freeze record.

### CR-027 — minute-line validation scope

The committed benchmark is useful and deterministic for the tracked 002466 30m fixture (5,000 bars). The exact-SHA CI run confirms that test passes. It does **not** establish 1m/5m behavior or multi-symbol coverage; the spec and CR-027 decision record explicitly acknowledge those omissions. The test also checks the first day's aggregation fields and aggregate count/date endpoints, not a full per-day comparison against a daily reference fixture. Treat this as a partial 30m baseline, not completion of the broader multi-symbol × 1m/5m/30m validation goal.

## 4. Other reviewed changes

- **CR-024 multilevel entry:** CLI flag and API route are wired to `multilevel_backtest`; the helper selects the backbone axis and routes execution through `causal_execute_events`. The focused test covers backbone-axis fill and API/CLI route selection. No additional defect established in this pass; this is not a complete end-to-end live-source test.
- **CR-025 H2 isolation:** the spec explicitly keeps `recursive.py` as a measurement-only prototype. No production wiring was found in the inspected call paths. The test is a source-scan guard; it is not evidence that the prototype algorithm is correct.
- **BT-001 / BT-002:** no evidence in this change set reopens the previously verified, narrowly scoped fixes.
- **T+1 governance:** CR-023 correctly supersedes the earlier CANCELLATION proposal with the user's DEFER decision. BT-003 is an implementation defect against that frozen decision, not an open governance question.

## 5. Tests and execution evidence

### Reviewer-verified remote CI

- Workflow: ChanView Review Tests
- Run ID: `53149901357`
- URL: https://github.com/Giiioat/ChanView/actions/runs/53149901357
- Event: `push`
- Exact head SHA: `c58e1add37178c3197ba360bda086d0c3eed1e5e`
- Both jobs: `completed / success`
- Test job ID: `164586491363`
- CR-006 job ID: `164586491034`

Reviewer inspected both jobs' logs:
- Checkout ref and `git rev-parse HEAD` both equal the requested full SHA.
- Focused command: `python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py` → **33 passed**.
- Full command: `python -m pytest -q --junitxml=results-full.xml` → **78 passed in 2.36s**.
- CR-006 reproduction: pinned daily and 30m CSV hashes matched; before/after sample600, daily and 30m snapshots matched; output **`RESULT: MATCH`**.

### Reviewer-local execution

- Reviewer did not run pytest locally. This review relies on exact-SHA GitHub Actions logs for suite execution.
- No BT-003 or BT-004 targeted regression test exists in the current suite; therefore the 78-pass result does not falsify either finding.
- No JUnit artifact was downloaded or independently parsed; the pass counts above are taken directly from the inspected raw job logs.

## 6. Three-pass self-audit

### Pass A — Rule and scope
- Re-read current §10.3, §11.5, §11.6 and CR-022/023/026 decision records.
- Kept user decisions distinct from original-text claims.
- BT-003 and BT-004 are assessed against explicit project contracts, not an inferred theory rule.

### Pass B — Code and execution
- Traced both T+1 executor paths, with BT-003 in the active `causal_execute_events` path used by `run_generic` and `multilevel_backtest`.
- Traced actual D2 producer (`build_formal_linkage`) through consumer (`discover_multilevel_signals`); challenged the mocked-test interpretation.
- Inspected CR-021 boundary implementation and the actual test cases.
- Verified exact-SHA Actions checkout, commands, counts, and CR-006 reproduction logs. No local pytest execution.

### Pass C — Consistency and falsifiability
- BT-003 would be falsified by a regression showing the same-day blocked first sell attempt remains pending and fills at the first tradable eligible bar; current code has no such state transition.
- BT-004 would be falsified by a test proving a real weekly PAN-bottom can be emitted by the unmocked D2 pipeline; current producer explicitly marks it non-formal.
- NEST-001 remains open because the current tests do not cover the full frozen boundary matrix.
- No prior finding ID was renamed or silently closed.

## 7. Conclusion and next actions

1. Opus should address BT-003 and BT-004 individually, with code diff and focused tests; reviewer will independently verify.
2. Keep NEST-001 open until the remaining boundary tests and execution paths are independently checked.
3. Keep CR-027 described as a 30m single-symbol baseline; add 1m/5m and additional symbols before claiming the broader validation objective complete.
4. No product/source/test/spec files were changed by the Reviewer. This report and the living review index are the only permitted review artifacts.
