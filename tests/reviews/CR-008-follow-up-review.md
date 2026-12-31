# ChanView 独立复审与验证尝试（CR-008）

> Review date: 2026-12-31  
> Repository: Giiioat/ChanView  
> Branch: develop  
> Code-under-review commit: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Review-artifact HEAD at review start: 0a75a70941c6ab38ddb42c024e1abc00d951f66c  
> Previous reviewed code commit: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Review type: independent follow-up / validation-focused re-review under the current Review Protocol  
> Reviewer-run repository tests: not run (checkout blocked by DNS/network failure)  
> Isolated scratch reproductions: run; explicitly not equivalent to repository tests  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮重新按当前 tests/reviews/REVIEW-PROTOCOL.md 完成仓库状态重建、规则复核、目标代码静态追踪、测试断言检查，并尝试独立运行测试。

审查目标仍是最近一次实现代码提交 ac62ab4...。当前 develop HEAD 为 0a75a709...；与目标代码提交相比，之后只有两笔 Review 文档提交，新增 CR-007 报告并更新 Review Index，没有产品代码或测试代码变化。

**本轮没有发现足以新增 Confirmed 实现缺陷的证据。此前 Findings 的处理如下：**

| Finding | Severity | CR-008 assessment | 本轮结论 |
|---|---:|---|---|
| CR-003 | P1 | **Needs Verification** | 第 71 课第 7 段两个后续边界结果在目标代码中均有对应分支；隔离复现得到预期返回值。但没有运行仓库测试，结局 2 的追溯补入也仍缺少可观察的下游分型测试。 |
| CR-006 | P1 | **Coverage Gap / Open** | 仍缺结局 2 追溯补入对标准特征序列/分型结果的可观察测试；等号边界缺少向下镜像；真实数据影响报告未独立重算。 |
| CR-007 | P1 | **Needs Verification** | 重复极值 provenance 的字段、构造逻辑和合成断言已存在；隔离复现结果符合预期，但仓库测试未能执行，故不标 Fixed/Verified。 |

CR-001、CR-002、CR-004、CR-005 没有被本轮新证据实质触及，沿用 Index 中的状态，不借本轮扩大其结论。

## 2. Repository reconstruction

### 2.1 Repository state

审查开始时从 GitHub 读取到：

- develop HEAD：0a75a70941c6ab38ddb42c024e1abc00d951f66c
- Code-under-review：ac62ab4e06735bf020bd7d2c5e4a723ea023aae6
- Review-artifact HEAD：0a75a70941c6ab38ddb42c024e1abc00d951f66c

目标代码提交与上一轮 CR-007 所审查的代码提交相同。比较 ac62ab4... 到当前 HEAD，共 2 个提交，仅变更：

- tests/reviews/CR-007-follow-up-review.md（新增）
- tests/reviews/REVIEW-INDEX.md（更新）

因此，本轮没有新的 Opus 产品代码提交可供审查；本轮属于对同一代码快照按最新守则做验证型复审。

### 2.2 Governing records re-read

本轮重新读取：

- tests/reviews/REVIEW-PROTOCOL.md
- tests/reviews/REVIEW-BASELINE.md
- tests/reviews/REVIEW-INDEX.md
- tests/reviews/CR-003-consolidated-re-review.md
- tests/reviews/CR-005-follow-up-review.md
- tests/reviews/CR-005-response.md
- tests/reviews/CR-006-follow-up-review.md
- tests/reviews/CR-006-response.md
- tests/reviews/CR-007-follow-up-review.md
- specs/chan108-v1.md

CR-007-response.md 在当前仓库中不存在；本轮没有假设存在该文件，也没有把其他轮次的 Opus 回复误当作 CR-007 response。

### 2.3 Code and tests inspected at exact SHA

在 ac62ab4... 精确快照检查：

- chanview/engine.py：_reverse_confirm()、_l65_breaks()、_std_feature()、_feat_fractal()、build_pens()、build_segments()
- chanview/models.py：Pen endpoint/envelope/provenance fields
- tests/test_cr003.py：第 71 课第 7 段分支测试、等号测试、重复极值 provenance 测试
- specs/chan108-v1.md §4、§5

## 3. Rule basis and source check

### 3.1 Lesson 71, paragraphs 6–7 and 10–12

重新核对课程正文：

- 第 6 段：转折点后的第一笔先破坏旧线段，延伸三笔且第三笔破第一笔结束位置，则新线段成立、旧线段结束。
- 第 7 段：第三笔完全在第一笔范围内时，不能据此定义新段方向；后续先破第一笔结束位置，对应新段成立；先破第一笔开始位置，对应旧段延续。
- 第 10 段：假设某转折点为分界点，用两种情况检验；均不满足则旧线段延续。
- 第 11–12 段：假设分界点前后两个元素的取法与包含边界；这两个假设边界元素不做包含处理，转折点后的同类元素可以做包含处理。

Source checked: https://mychan.cn/yuanwen/71.html, paragraphs 6–7 and 10–12. The page identifies itself as a collation of the original Sina Blog post. The original PDF scan was not inspected.

### 3.2 Lesson 65 break predicate

重新核对第 65 课第 14–16 段：

- Up segment: exists i,j, j >= i+2, with d_j <= g_i.
- Down segment: symmetric g_j >= d_i.
- The following paragraph separately states the first-three-pen overlap premise.

Source checked: https://mychan.cn/yuanwen/65.html, paragraphs 14–16.

### 3.3 Strict equality boundary

The Lesson 71 phrase “break the end/start position” does not itself state a mathematical strict inequality. The current strict comparison policy (equality is not a break) is the user's explicit project decision recorded in CR-006-response.md and specs/chan108-v1.md §5. This report treats it as a project decision, not a verbatim original-text formula.

### 3.4 Outcome-2 middle-pen ownership

The user's choice (a), recorded in CR-006-response.md, is to retroactively restore the suspended first breaking pen to the old feature sequence after outcome 2 falsifies the assumed turning point. This is an implementation ownership decision; it is not claimed to be a literal sentence in Lesson 71.

## 4. CR-003 — Lesson 71 paragraph 7 implementation

### 4.1 Static path

In chanview/engine.py::_reverse_confirm():

1. The shortcut is gated by seg_start and _l65_breaks(..., turn_pen + 1, old_dir).
2. It checks whether the third pen directly breaks the first pen's end.
3. If the third pen is fully within the first pen's endpoint interval, it scans later pens in order.
4. A later reverse-direction pen strictly crossing the first pen's end returns ("confirmed", j).
5. A later old-direction pen strictly crossing the first pen's start returns ("abort", j).
6. If neither event occurs, it returns ("undecided", None).

In build_segments(), the outcome-2 path detects status == "abort", appends the originally suspended first breaking pen p to elems, recalculates _std_feature(), and calls _feat_fractal() before continuing the old-segment scan. This is statically consistent with the user's selected ownership rule.

The pending path still stops with pending_tail=True; it does not treat an unresolved boundary as confirmed.

### 4.2 Isolated reproduction executed

Because the repository could not be cloned in this execution environment (see §7), I transcribed the relevant _l65_breaks() and Lesson-71 paragraph-7 branch from the exact reviewed source into an isolated Python scratch reproduction. This is not a repository test and does not exercise the complete build_segments() integration path.

Observed outputs:

| Case | Up direction | Price-negated mirror |
|---|---|---|
| Outcome 1, later pen breaks first pen end | ("confirmed", 9) | ("confirmed", 9) |
| Outcome 2, later pen breaks first pen start | ("abort", 8) | ("abort", 8) |
| Equality at first pen end | ("undecided", None) | not run in this scratch block |
| Equality at first pen start | ("undecided", None) | not run in this scratch block |

The committed equality test itself checks both end/start equality cases for the up direction only. Its missing down-direction mirror remains a coverage gap.

### 4.3 Remaining limitation

The committed test_cr006_para7_outcome2_later_breaks_middle_start checks:

- _reverse_confirm() returns ("abort", 8);
- build_segments() emits one unconfirmed segment spanning the input.

It does not observe the restored P5 inside the standard feature sequence, nor construct a downstream feature fractal whose position/confirmation changes because P5 was restored. The implementation append is statically present, but this behavior is not locked by an observable integration assertion.

**Disposition:** no basis to retain the previous “paragraph 7 branches are absent” defect claim; keep CR-003 at Needs Verification until repository tests and integration behavior are independently verified.

## 5. CR-006 — outstanding coverage gap

CR-006 remains **Coverage Gap / Open**, not a proven implementation defect.

Still missing:

1. A deterministic outcome-2 fixture where including the restored first breaking pen changes the standard feature sequence or later fractal/segment confirmation, with assertions on the resulting position and confirm_idx.
2. A price-negated mirror of the strict equality boundary cases.
3. Independent recomputation of the implementation-agent's 002466 before/after impact assets from the same raw input snapshot and parameters.

The outcome-1/outcome-2 branch helper scratch reproduction in §4.2 does not close these integration/data gaps.

## 6. CR-007 — endpoint interval and repeated-extreme provenance

### 6.1 Static implementation

At the reviewed snapshot:

- Pen.high/low remain endpoint-based properties derived from start_price and end_price.
- build_pens() slices the covered normalized bars inclusively from a.norm_idx through b.norm_idx.
- It computes diagnostic envelope extrema and constructs env_high_norm_idxs / env_low_norm_idxs from every covered bar whose value equals the corresponding extreme.
- Pen stores the provenance tuples separately from the structural endpoint interval.

This matches the confirmed project decision recorded in REVIEW-BASELINE.md §3.2 and specs/chan108-v1.md §4.

### 6.2 Tests inspected and isolated reproduction

tests/test_cr003.py::test_cr007_build_pens_synthetic_envelope_repeated_extremes includes:

- repeated low extreme at normalized indices (2, 3);
- endpoint high provenance at index (0);
- repeated interior high at (1, 2);
- repeated interior low at (2, 3);
- assertions that endpoint high/low remain unchanged and has_inside_extreme is true.

I transcribed the corresponding build_pens() envelope/provenance construction into an isolated Python scratch reproduction. It returned:

- first fixture: low indices (2, 3), high indices (0,), endpoint interval [27.20, 30.85], envelope [25.57, 30.85];
- second fixture: high indices (1, 2), low indices (2, 3), endpoint interval [9, 15], envelope [7.5, 16.0].

This confirms the extracted construction logic for these fixtures, but it is not execution of the repository's actual build_pens() or pytest test.

### 6.3 Disposition

The earlier static provenance omission appears addressed: the model fields, population logic, and deterministic test assertions now exist. The actual repository test has not run in this environment, so CR-007 remains **Needs Verification**, not Fixed/Verified.

## 7. Tests and validation actually executed

### 7.1 Repository checkout attempt

Command attempted:

    git clone --quiet https://github.com/Giiioat/ChanView.git /tmp/chanview-review

Result:

    fatal: unable to access 'https://github.com/Giiioat/ChanView.git/':
    Could not resolve host: github.com

The checkout therefore did not exist locally at the target SHA. No pytest, unittest, or project test command was run. Do not interpret this as a test failure in ChanView; it is an environment/network failure before test execution.

### 7.2 Isolated scratch checks

Executed in Python:

- extracted paragraph-7 boundary helper reproduction: outcome 1/2 up and mirrored results as recorded in §4.2;
- extracted envelope/provenance construction reproduction: repeated-extreme tuples as recorded in §6.2.

These checks do not validate imports, full source integration, unrelated tests, or complete build_segments() behavior.

### 7.3 GitHub CI evidence

For target SHA ac62ab4...:

- combined status: no status entries;
- push-triggered Actions runs: none returned.

There is no inspectable CI result for this target SHA in the queried status/runs endpoints. Opus's CR-006 response reports 60/60 local tests, but that remains an implementation-agent self-report, not reviewer verification.

## 8. Three-pass self-audit

### Pass A — Rule and scope

- Re-read current protocol, baseline, index, applicable specification, prior reports/responses, and Lesson 65/71 source text.
- Kept source-backed rules distinct from explicit user decisions (strict equality and outcome-2 ownership).
- Did not treat the repository's site-guide note about its own inclusion convention as overriding the original paragraph 12 text.

### Pass B — Code and execution

- Traced _reverse_confirm() paragraph-7 branch and its build_segments() caller path.
- Inspected actual assertions in the outcome-1, outcome-2, equality, and repeated-extreme tests.
- Ran isolated scratch reproductions, but did not claim they were repository tests.
- Attempted repository checkout; DNS failure prevented all repository test execution.

### Pass C — Consistency, falsifiability, and prior conclusions

- Reconciled the current evidence with CR-007 and the living index.
- Did not repeat the prior “paragraph 7 outcomes absent” allegation against code that now contains both branches.
- Preserved CR-006 as a coverage gap rather than promoting it to a confirmed defect.
- Kept CR-003 and CR-007 unverified because no repository test run or CI evidence was available.
- Did not create a new Finding ID where existing IDs already describe the unresolved issues.

## 9. Final disposition and next objective evidence

1. **CR-003 — Needs Verification.** Run the target repository's focused CR-003 tests and full suite when a checkout is available; verify outcome-1/outcome-2 integration.
2. **CR-006 — Coverage Gap / Open.** Add the outcome-2 observable downstream feature/fractal fixture and mirrored equality cases; independently reproduce the impact report.
3. **CR-007 — Needs Verification.** Run the actual repeated-extreme build_pens test and full suite on the target SHA.

本轮未修改任何产品代码。由于网络 DNS 故障，没有运行仓库测试；隔离 scratch reproduction 不替代 pytest，也不作为 Fixed/Verified 的依据。
