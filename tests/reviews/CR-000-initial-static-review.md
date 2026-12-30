# ChanView Code Review — Initial Static Review

> 本文档是独立静态代码审查记录，供后续 Claude Opus 复核和实施使用。
> 本轮只审查、不修改代码；未运行 pytest，未执行行情样本回放。
> 任何尚未由代码与明确规则共同证明的问题均标记为 Suspected / Needs Verification。

## 1. Review Metadata

| Field | Value |
|---|---|
| Project | `Giiioat/ChanView` |
| Branch | `develop` |
| Reviewed HEAD | `889e368749d090220d61fd9807827f2d32dae910` |
| Commit date | 2026-12-30 |
| Review scope | 单级别结构引擎重点检查；多级别状态联立、模型校验和回测因果设计初筛 |
| Review type | Static code review |
| Code modification | None |
| Test execution | Not run |
| Primary specification | `specs/chan108-v1.md`（同时含 v2 / v2.1 口径） |

### Snapshot files

本轮实际读取的文件及 blob SHA：

- `chanview/engine.py`: `b3e83d1e8eeb387d6f18ae9a9c12be1c423ef58b`
- `chanview/models.py`: `f8b3065ea0a286bc357431fc8d28b47a522858ed`
- `chanview/multilevel.py`: `6db0b5585382324a6954aa295cce8ef523267501`
- `chanview/backtest.py`: `f63d2e39b796675bfe0ce661d4016272d6ed9e48`
- `tests/test_engine.py`: `77bfacb5cbc0290670241b4427935ff4a94ba8d8`
- `tests/test_v2.py`: `42cce807ad5be30048491e1ea635928031859de7`
- `specs/chan108-v1.md`: fetched from the reviewed `develop` branch.

> 行号均对应上述 reviewed HEAD。若 Opus 使用的代码版本不同，应先重新核对行号和逻辑。

## 2. Executive Summary

本轮最重要的发现是：**生产线段构建逻辑没有落实候选线段前三笔必须存在正长度共同重叠区间的成立资格检查**。当前 `build_segments()` 在候选起点满足至少有三笔时即开始扫描，没有先验证前三笔共同重叠；`validate()` 也只检查笔数，不检查共同重叠。现有测试只验证线段至少三笔、相邻线段方向交替等，没有针对前三笔共同重叠建立金标准测试。

这与项目规格第 5 节以及本项目已经确认的 SEGMENT-V1 规则冲突，应作为 P0 优先处理。

另外发现一项多级别联立的明确逻辑不一致：`build_formal_linkage()` 的 docstring 明确说 `unknown/forming` 状态不能构成正式联立，但实现只对 `unknown` 执行跳过；`forming` 状态不会使 `formal=False`。当粗级别没有已确认结构时，细级别信号可能仍被标为正式联立。

本轮还发现 Bar 的 open 校验是无效代码，以及线段第三笔快捷确认、较高级别中枢状态有效时间等需要进一步核验的疑点。

### Findings summary

| ID | Severity | Status | Summary |
|---|---|---|---|
| CR-001 | P0 | Confirmed | 线段候选前三笔正长度共同重叠资格未检查 |
| CR-002 | P1 | Confirmed | 正式联立未排除 coarse-level `forming` 状态 |
| CR-003 | P1 | Needs Verification | `_reverse_confirm()` 第三笔快捷路径可能混淆旧段终结与新段成立 |
| CR-004 | P2 | Confirmed | `Bar.__post_init__` 的 open 范围校验恒真，实际无效 |
| CR-005 | P1 | Suspected | `level_state_at()` 对 higher center 的状态判断可能缺少时间范围约束 |
| CR-006 | P1 | Coverage Gap | 线段成立资格和终结状态机缺少针对关键理论边界的测试 |

## 3. Findings

### CR-001: Candidate segment does not validate the first-three-pen overlap qualification

- **Severity:** P0
- **Status:** Confirmed
- **File:** `chanview/engine.py`
- **Functions:** `build_segments()` (lines 189–226 onward), `validate()` (lines 444–458)
- **Related specification:** `specs/chan108-v1.md`, section 5
- **Related confirmed project rule:** candidate segment's first three pens must have a positive-length common price overlap; touching at a boundary is not overlap.

#### 3.1 Expected Behavior

For the first three pens of a candidate segment, compute their common price interval:

```python
common_low = max(p.low for p in first_three)
common_high = min(p.high for p in first_three)
qualified = common_low < common_high
```

The strict inequality is intentional. If `common_low == common_high`, the intervals only touch and the candidate is not qualified.

A later feature-sequence fractal must not retroactively grant structural qualification to a candidate whose first three pens fail this condition.

This qualification rule must remain separate from:
- whether an existing segment has been damaged;
- whether the old segment's termination has been confirmed;
- whether a new segment has itself been established.

#### 3.2 Actual Behavior

At `engine.py:203–208`, `build_segments()` initializes the scan and enters the loop when `start + 2 < n`. It immediately selects the direction and starts scanning. There is no common-overlap calculation or rejection gate for the first three pens.

At `engine.py:444–458`, `validate()` checks normalized-bar containment, pen minimum length, segment direction, and segment pen count. It does not check the common overlap of the first three pens in a segment.

#### 3.3 Evidence

Relevant code shape:

```python
n = len(pens)
start = 0
while start + 2 < n:
    d = pens[start].direction
    opp = "down" if d == "up" else "up"
    # running extremes within candidate segment
```

Validation:

```python
for s in segs:
    if s.direction not in ("up", "down"):
        issues.append("bad segment direction")
    if not s.gap and s.pen_end - s.pen_start + 1 < 3:
        issues.append(...)
```

No first-three-pen overlap test is present in either location.

#### 3.4 Impact

A candidate that fails the first-three-pen qualification may still be emitted as a segment. This can contaminate downstream centers, trend classification, divergence and signals, multi-level linkage, and backtests.

This is a structural correctness issue, not merely a missing diagnostic.

#### 3.5 Test Coverage

`tests/test_engine.py:43–50` checks that segments contain at least three pens and alternate direction. It does not assert positive common overlap among the first three pens.

The reviewed `tests/test_v2.py` includes feature-sequence and irregular-segment tests, but no explicit positive-overlap / zero-overlap / boundary-touch qualification test was found in the inspected test set.

#### 3.6 Recommendation for Opus

1. Reconstruct the segment qualification state machine from the project specification and the agreed source-text interpretation before changing the scan loop.
2. Add tests for:
   - positive-length common overlap;
   - no common overlap;
   - boundary-only contact;
   - a later feature-sequence fractal after an unqualified first-three-pen candidate;
   - qualification failure without incorrectly inferring old-segment termination.
3. Do not implement this as an unexamined sliding-window increment such as `start += 2`. The correct next-candidate boundary and old/new segment ownership must be derived and justified.
4. Keep candidate qualification, old-segment damage, old-segment termination confirmation, and new-segment establishment as distinct states.
5. Do not change unrelated segment logic in the same patch.

---

### CR-002: Formal linkage accepts a coarse-level `forming` state

- **Severity:** P1
- **Status:** Confirmed
- **File:** `chanview/multilevel.py`
- **Function:** `build_formal_linkage()`, around lines 219 onward
- **Related specification:** function docstring and v2 formal linkage state semantics.

#### 3.1 Expected Behavior

The function docstring says:

> Unknown/forming does not link.

Therefore, if any required coarser level is in `unknown` or `forming` state, a fine-level signal should not be classified as formally linked. A state that has not established a valid posture cannot be treated as affirmative evidence that there is no contradiction.

#### 3.2 Actual Behavior

The implementation initializes `formal = bool(coarse)`. During the coarser-level loop it only skips `unknown`:

```python
if st["state"] == "unknown":
    continue
```

There is no corresponding branch for `forming` that sets `formal = False`. If a coarser level returns `forming` and no contradiction is found, `formal` can remain true.

#### 3.3 Impact

A fine-level buy/sell signal may be labelled formally linked even though one of the required coarser levels has not established a confirmed state. This can overstate multi-level confirmation and may affect any downstream consumer that treats `formal=True` as an execution-quality filter.

#### 3.4 Recommendation for Opus

1. Align implementation with the documented state contract.
2. Add tests for coarse state `unknown`, `forming`, `trend_up`, `trend_down`, and consolidation states for both buy and sell signals.
3. Explicitly define whether every available coarser level is mandatory or whether unavailable levels are ignored. Do not infer this from `bool(coarse)` alone.
4. Keep display-only linkage separate from formal/executable linkage.

---

### CR-003: Third-pen shortcut in `_reverse_confirm()` needs source-rule verification

- **Severity:** P1
- **Status:** Needs Verification
- **File:** `chanview/engine.py`
- **Function:** `_reverse_confirm()`, lines 159–187
- **Relevant source topics:** lessons 67, 71, 77, 78.

#### 3.1 Concern

At lines 166–171, the function returns `("confirmed", turn_pen + 3)` when a price comparison between `pens[turn_pen + 1]` and `pens[turn_pen + 3]` succeeds.

The comment describes this as the lesson-71 third-pen rule and says the new segment is necessarily established. The code path directly confirms the old segment's termination at `turn_pen`.

However, the implementation does not visibly check the candidate new segment's first-three-pen positive common overlap before making that return.

#### 3.2 Why this is not yet classified as a confirmed defect

The precise meaning and counting of the “third pen” condition must be reconstructed against the original lesson context and examples. The code may be intended to implement a specific theorem whose premises are established elsewhere. The comment alone is not sufficient evidence.

The key unresolved distinction is whether the rule:
- confirms only the old segment's termination;
- also proves the new segment's establishment;
- or applies only under additional structural premises that this helper currently does not verify.

#### 3.3 Required verification

Opus should trace every caller of `_reverse_confirm()`, reconstruct the exact pen indices and direction sequence, and compare the condition with the lesson-71 / lesson-78 examples.

Tests should include:
- a reverse sequence satisfying the price comparison but failing the first-three-pen overlap qualification;
- a sequence satisfying both the price comparison and overlap qualification;
- the mirrored up/down cases;
- a case where the old segment is damaged but the new segment is not yet established.

Do not remove or rewrite the shortcut until the source-rule premises are established.

---

### CR-004: Bar open-price validation is a no-op

- **Severity:** P2
- **Status:** Confirmed
- **File:** `chanview/models.py`
- **Function:** `Bar.__post_init__()`, lines 16–20

#### Evidence

```python
if not (self.low <= self.open <= self.high or True):
    pass
```

The `or True` makes the expression always true, so the negated condition is always false. The body never executes. The code does not validate that `open` is within `[low, high]`.

#### Impact

Directly constructed `Bar` objects can pass this particular model-level check with an open price outside the high/low range. Upstream cleaning may catch some invalid input paths, but it does not make this model-level check effective for all callers.

#### Recommendation for Opus

Replace the no-op with an explicit, tested OHLC invariant or remove the misleading check if validation is intentionally centralized elsewhere. Also inspect whether close, finite values, positive prices, and volume have a clearly defined validation owner. Avoid duplicating incompatible validation policies across constructors and data cleaners.

---

### CR-005: Higher-center state may persist outside its temporal span

- **Severity:** P1
- **Status:** Suspected
- **File:** `chanview/multilevel.py`
- **Function:** `level_state_at()`, lines 196–208

#### 3.1 Evidence

The function builds `higher` using whether the higher center's ending segment has been confirmed by the queried index:

```python
higher = [h for h in analysis.higher_centers
          if h.seg_end < len(analysis.segments)
          and analysis.segments[h.seg_end].confirm_idx <= idx]
if higher:
    state = "higher_consolidation"
```

Unlike `active_center` (lines 183–186), this does not visibly check whether the queried index lies within the higher center's represented segment/time span.

#### 3.2 Concern

Once any higher center has become knowable, the function may continue to return `higher_consolidation` for later query times, even after the market has moved beyond the center's span. Whether this is a defect depends on the intended lifecycle semantics of a higher-level consolidation state.

#### 3.3 Required verification

Opus should clarify the state contract:
- Is `higher_consolidation` an active state limited to a defined interval?
- Or is it a persistent historical posture until another event changes it?

Then add tests querying before, during, and after the higher-center span. Do not change behavior until this semantic question is resolved.

---

### CR-006: Important segment-state rules are not adequately covered by focused tests

- **Severity:** P1
- **Status:** Coverage Gap
- **Files:** `tests/test_engine.py`, `tests/test_v2.py`

The currently inspected tests cover general segment count, alternation, prefix invariance, feature-sequence normalization, and irregular segment extrema. They do not establish the critical segment state transitions with focused, minimal, hand-constructed pen sequences.

Missing or insufficiently demonstrated cases include:
1. First-three-pen common overlap qualification, including boundary-only contact.
2. A candidate failing qualification followed by a later feature-sequence fractal.
3. Old-segment damage versus confirmed termination.
4. Old-segment termination versus new-segment establishment.
5. The `MIDDLE_PEN` ownership rule when the first reverse pen directly damages the old segment.
6. CASE_1 / CASE_2 confirmation and abort paths under mirrored directions.
7. Prefix behavior while a candidate is pending and after confirmation.

Recommendation: add small deterministic fixtures whose expected pen ownership, segment boundaries, and confirmation indices are stated explicitly. Random or real-market sample tests are useful regression coverage but are not substitutes for these theorem-level fixtures.

## 4. Cross-Module Impact

| Finding | Potentially affected modules |
|---|---|
| CR-001 | centers, trends, signals, higher centers, multi-level nesting/linkage, backtest |
| CR-002 | multi-level formal signal output and consumers of formal linkage |
| CR-003 | segment boundaries, confirmation indices, all downstream structures |
| CR-004 | data ingestion and any direct `Bar` construction |
| CR-005 | multi-level posture and formal linkage |

CR-001 should be resolved before using downstream center, trend, signal, or backtest results as evidence of theoretical correctness.

## 5. Positive Observations

These are observations, not a claim that the full behavior has been proven correct:

1. `discover_causal_signals()` scans prefixes and records first discovery indices, which is a meaningful defense against using signals before they become knowable.
2. `causal_execute_events()` schedules pending events and executes on a subsequent execution bar rather than simply filling at the signal bar close.
3. The code distinguishes signal chart position, engine confirmation index, and discovery index.
4. `build_centers()` excludes an unconfirmed tail segment from center construction.
5. The project has deterministic unit tests and explicit specifications, providing a foundation for theorem-level regression tests.

These mechanisms still require separate validation for timestamp alignment, point-in-time price series, corporate-action adjustment factors, and cross-timeframe execution mapping.

## 6. Required Actions for Opus

### Priority 0 — resolve before downstream review

1. Re-review `build_segments()` against the first-three-pen qualification rule.
2. Propose a state-machine-level correction, not a local conditional patch without candidate-boundary reasoning.
3. Add deterministic tests for overlap qualification and failure.
4. Verify that a later feature-sequence fractal cannot establish an unqualified candidate.
5. Preserve the distinction between damage, old-segment termination confirmation, and new-segment establishment.

### Priority 1

1. Fix or formally resolve the `forming` state behavior in `build_formal_linkage()`.
2. Audit `_reverse_confirm()` and the lesson-71 shortcut against the original source premises.
3. Define higher-center active-state lifecycle and test `level_state_at()` around the center's time span.
4. Add mirrored up/down tests and prefix confirmation tests.

### Priority 2

1. Correct the no-op Bar validation.
2. Review data-cleaning and model-construction invariants for consistent ownership.

### Constraints

- Do not perform broad refactors.
- Do not silently change the public API or output schema.
- Do not treat comments as proof of theory.
- Do not treat passing tests as proof of theoretical correctness.
- Do not introduce a sliding candidate-window policy unless it is explicitly derived and tested.
- Keep theory-derived requirements, engineering assumptions, and unresolved interpretations clearly separated.
- Report exact changed files and tests in any proposed implementation response.
- Do not modify unrelated modules while fixing a focused finding.

## 7. Review Conclusion

### Confirmed

- CR-001: first-three-pen positive common overlap qualification is not enforced in the segment builder or validator.
- CR-002: `forming` coarse-level state is not excluded from formal linkage despite the function's documented contract.
- CR-004: Bar open-price validation is a no-op.

### Suspected / unresolved

- CR-003: lesson-71 third-pen shortcut may be confirming more than its verified premises support.
- CR-005: higher-center state may not be time-bounded as expected.
- CR-006: focused theorem-level tests are insufficient for the critical segment state machine.

### Recommended next step

Treat CR-001 as the first blocking review item. Have Opus independently reconstruct the segment qualification and termination state machine from the specification and cited source lessons, propose minimal changes and deterministic tests, and return the proposed diff for a second review. Do not accept a patch merely because the current test suite passes.
