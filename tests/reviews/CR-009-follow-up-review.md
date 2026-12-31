# ChanView 独立复审与测试验证（CR-009）

> Review date: 2026-12-31  
> Repository: Giiioat/ChanView  
> Branch: develop  
> Code-under-review commit: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Review-artifact HEAD at review start: 99fc628529068f93957fb29d9d11822df347fda9  
> Previous reviewed code commit: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Review type: independent follow-up / runtime verification of CR-003, CR-006, and CR-007  
> Reviewer-run repository tests: GitHub Actions hosted runner; complete suite, 60 passed  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮继续 CR-008，重点把此前缺失的仓库测试执行证据纳入审查，并重新核对三个相关 Finding：

- CR-003：第 71 课第 7 段双分支状态机的候选修复；
- CR-006：结局 2 首破笔追溯补入后的下游特征序列/分型可观察覆盖、严格等号镜像、真实数据影响复算；
- CR-007：端点区间与诊断包络分离，以及重复极值 provenance。

**本轮结论：**

| Finding | Severity | CR-008 之前状态 | CR-009 结论 |
|---|---:|---|---|
| CR-003 | P1 | Needs Verification | **Verified**：精确目标 SHA 的完整仓库测试实际执行，60/60 通过；两个第 71 课第 7 段结果均有正反方向断言，且静态调用路径与断言一致。 |
| CR-006 | P1 | Coverage Gap / Open | **保持 Coverage Gap / Open**：完整测试通过不等于缺失断言已补齐。结局 2 测试仍未证明追溯补入的首破笔实际改变/参与后续标准特征序列分型；等号测试仍缺向下镜像；真实数据影响报告未独立重算。 |
| CR-007 | P1 | Needs Verification | **Verified**：完整测试实际执行，包含真实调用 build_pens() 的确定性重复极值 fixture，断言 endpoint、envelope 和所有重复 provenance 下标。 |

本轮没有发现新的 Confirmed 实现缺陷。没有修改产品代码。

## 2. Repository reconstruction

### 2.1 Current develop HEAD and review target

从 GitHub 重新查询提交记录，当前 develop HEAD 为：

- Review-artifact HEAD：`99fc628529068f93957fb29d9d11822df347fda9`
- HEAD commit message：`docs(review): index CR-008 validation review`
- Code-under-review：`ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`

两者是不同提交，不能混为一谈。

### 2.2 Changes since the previous reviewed code snapshot

比较 ac62ab4... 到当前 develop HEAD 99fc628...：

- ahead_by = 4；
- 变更文件仅为：
  - 新增 `tests/reviews/CR-007-follow-up-review.md`；
  - 新增 `tests/reviews/CR-008-follow-up-review.md`；
  - 更新 `tests/reviews/REVIEW-INDEX.md`。
- 没有产品代码、测试代码或规范文件变化。

因此，CR-009 仍审查 ac62ab4... 这一实现快照；CR-008 之后没有新的 Opus 产品实现提交。

### 2.3 Governing records re-read

本轮重新读取：

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-008-follow-up-review.md`
- `tests/reviews/CR-007-follow-up-review.md`
- `tests/reviews/CR-006-follow-up-review.md`
- `tests/reviews/CR-006-response.md`
- `tests/reviews/CR-005-follow-up-review.md`
- `tests/reviews/CR-005-response.md`
- `specs/chan108-v1.md`

CR-007-response.md 与 CR-008-response.md 未作为现存文件读取；本轮没有假设它们存在，也没有把其他轮次的回复冒充对应回复。

### 2.4 Exact code and test snapshot

在 code-under-review SHA ac62ab4... 重新检查：

- `chanview/engine.py`：`_l65_breaks()`、`_reverse_confirm()`、`_std_feature()`、`_feat_fractal()`、`build_pens()`、`build_segments()`；
- `tests/test_cr003.py`：第 71 课第 7 段结局 1/2、等号、重复极值 provenance 测试；
- `specs/chan108-v1.md` §4、§5。

## 3. Runtime test evidence

### 3.1 GitHub Actions run

通过 GitHub Actions hosted runner 对目标代码快照运行完整测试套件：

- Actions run：52887767020
- Run URL：https://github.com/Giiioat/ChanView/actions/runs/52887767020
- Job：`pytest`（job id 163732066714）
- Workflow run head SHA：`98a3a6248d606f96065868946888f2524513cefa`
- Workflow 显式 checkout 的 code-under-review SHA：`ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`
- Python：3.11.18
- pytest：9.2.0
- Runner：Ubuntu 26.04.1
- 命令：

```bash
python -m pytest -q --junitxml=pytest-results.xml
```

- 结果：**60 passed, 0 failed, 0 skipped**
- Job conclusion：success
- 完整 workflow run conclusion：success
- 测试报告 artifact：https://github.com/Giiioat/ChanView/actions/runs/52887767020/artifacts/18298540019

注意：workflow run 的 head SHA 98a3... 是承载临时测试 workflow 的提交，不是被测产品代码 SHA。workflow 中 checkout 步骤明确固定到 ac62ab4...，所以本轮测试结论绑定的是 ac62ab4...。

### 3.2 Evidence classification

- 上述 60/60 是 GitHub Actions 托管 Runner 实际执行的仓库完整测试结果，不是 Opus 自报。
- job 的 checkout、Python setup、test runner install、complete repository test suite 和 artifact upload 步骤均成功。
- 之前 CR-008 的 DNS checkout 失败仍是当时的真实环境限制，但已被本轮新的托管 Runner 执行证据取代；不再把“仓库测试未运行”作为当前状态。
- 本轮没有在本地隔离环境声称执行 pytest。
- 本轮没有独立重算 002466 真实数据影响资产。

## 4. CR-003 — 第 71 课第 7 段状态机

### 4.1 Rule and decision basis

- 第 71 课第 7 段：第三笔完全在第一笔范围内时，不能立即确定新段方向；后续先破第一笔结束位置则新段成立，先破第一笔开始位置则旧段延续。
- 第 65 课第 14–16 段：笔破坏判据及索引间隔关系。
- 严格越过、不以等号作为破坏，是用户在 CR-006-response.md 和规格 §5 明确裁决的实现口径；不是声称第 71 课原文给出了严格不等式公式。
- 结局 2 将挂起首破笔追溯补入旧特征序列，是用户明确选择的方案 (a)，属于项目实现裁决。

原文文本来源及局限沿用 CR-007 的来源记录：Lesson 65 https://mychan.cn/yuanwen/65.html；Lesson 71 https://mychan.cn/yuanwen/71.html。原始 PDF 扫描件未检查。

### 4.2 Static execution path

在 `_reverse_confirm()` 中：

1. 只有传入 `seg_start` 且转折后第一笔满足 `_l65_breaks()`，才启用第 71 课第三笔快捷；
2. 第三笔越过首笔结束位置时直接返回 `("confirmed", turn_pen + 3)`；
3. 第三笔完全落在首笔区间内时，从转折后第四笔开始按序检查：
   - 反向笔严格越过首笔结束位置 → `confirmed`；
   - 原方向笔严格越过首笔开始位置 → `abort`；
   - 均未发生 → `undecided`。
4. `build_segments()` 对 confirmed 将旧段终点设为转折笔，并使用返回确认笔的 `end_confirm_idx`；对 abort 恢复挂起笔到旧段特征元素后重新执行标准包含/分型检查；对 undecided 保持 pending。

### 4.3 Actual test assertions executed

`tests/test_cr003.py` 中：

- `test_cr006_para7_outcome1_later_breaks_middle_end`：
  - 正向及价格镜像；
  - 断言 `_reverse_confirm()` 返回 `("confirmed", 9)`；
  - 断言旧段区间、confirmed 状态、确认下标；
  - 断言新尾段从首破笔开始。
- `test_cr006_para7_outcome2_later_breaks_middle_start`：
  - 正向及价格镜像；
  - 断言 `_reverse_confirm()` 返回 `("abort", 8)`；
  - 断言最终只有旧段延续，不产生从首破笔开始的新段。
- `test_cr006_para7_equality_is_not_a_break`：
  - 断言等于首笔结束位置或开始位置时保持 undecided；
  - 该测试仍仅覆盖向上方向，属于 CR-006 的剩余 coverage gap。

完整测试套件已在固定目标 SHA 上通过，因此上述已提交测试断言均已实际执行。

### 4.4 Disposition

CR-008 的 Needs Verification 主要源于仓库测试未实际运行。现在的新证据是：

1. 完整仓库 suite 已在精确目标 SHA ac62ab4... 上执行；
2. 60/60 通过；
3. 第 71 课第 7 段结局 1/2 均有正向与镜像断言，实际随完整 suite 执行；
4. 对应静态调用路径已重新检查，确认测试所断言的分支与调用方状态处理一致。

因此，CR-003 从 **Needs Verification** 更新为 **Verified**。该结论仅表示 CR-003 所定义的两个后续边界分支和其调用方行为已通过代码追踪与现有确定性测试验证；不表示 CR-006 所列的所有更深层测试覆盖要求均已完成。

## 5. CR-006 — 保留 Coverage Gap / Open

完整 suite 通过不能自动填补不存在的断言。本轮重新检查实际测试代码后，以下缺口仍然存在：

1. `test_cr006_para7_outcome2_later_breaks_middle_start` 断言 abort 下标和最终旧段列表，但没有直接观察恢复的首破笔进入旧 standard feature sequence 后，如何影响后续包含处理、分型位置或 segment confirmation。
2. `test_cr006_para7_equality_is_not_a_break` 没有价格镜像/向下方向断言。
3. CR-006-response 提供的 002466 before/after 影响资产尚未由审查方从相同原始数据、参数和实现快照独立重算。

这些是测试覆盖/独立证据缺口，不足以推导当前实现存在理论错误。CR-006 保持 **Coverage Gap / Open**，不得因 60/60 通过而关闭。

客观下一步：
- 增加结局 2 的确定性 fixture，使恢复与不恢复首破笔产生可观察的标准特征序列/分型结果差异，并断言位置与 `confirm_idx`；
- 增加严格等号用例的价格镜像；
- 在可复现的原始数据和参数可得时，独立重算 002466 影响资产。

## 6. CR-007 — endpoint / envelope / provenance

### 6.1 Project decision

按 `REVIEW-BASELINE.md` §3.2 和 `specs/chan108-v1.md` §4：

- `Pen.high/low` 是两端分型端点价格的极值，作为结构区间；
- 覆盖标准化 K 线的 envelope 仅为诊断信息；
- `env_high_norm_idxs` / `env_low_norm_idxs` 记录所有达到包络极值的 norm 下标，包括重复值；
- provenance 不参与线段结构判定。

### 6.2 Actual deterministic test executed

`test_cr007_build_pens_synthetic_envelope_repeated_extremes` 直接调用仓库实际 `build_pens()`，断言：

- endpoint `high/low` 不因内部极值改变；
- diagnostic `envelope_high/low` 保留内部高低极值；
- 重复低极值的下标为 `(2, 3)`；
- 端点高极值 provenance 为 `(0,)`；
- 第二组 fixture 中重复内部高极值为 `(1, 2)`，重复内部低极值为 `(2, 3)`；
- `has_inside_extreme` 与预期一致。

该测试属于本轮 60 项完整 suite，已在目标 SHA ac62ab4... 上实际执行并通过。与 CR-008 的隔离 scratch reproduction 不同，本轮证据是仓库真实函数和真实测试断言执行结果。

### 6.3 Disposition

此前 CR-007 的 Needs Verification 由“仓库测试未运行”导致。现在已有：
- exact-SHA full-suite execution；
- 实际 `build_pens()` deterministic fixture；
- endpoint、envelope、重复 provenance 断言全部通过。

因此 CR-007 更新为 **Verified**。此结论覆盖 CR-007 所定义的 endpoint/envelope/provenance 行为；不扩大为对所有产品路径、所有数据源或整个 ChanView 的全面正确性背书。

## 7. Findings summary and evidence delta

| Finding | Severity | CR-008 | CR-009 | Evidence delta |
|---|---:|---|---|---|
| CR-003 | P1 | Needs Verification | **Verified** | 精确目标 SHA 的 GitHub Actions 完整测试 60/60；第 71 课第 7 段两个结果的正反向测试实际执行通过，静态调用路径复核一致。 |
| CR-006 | P1 | Coverage Gap / Open | **Coverage Gap / Open** | 新增完整测试执行证据，但缺失断言和未独立复算的真实数据资产没有变化。 |
| CR-007 | P1 | Needs Verification | **Verified** | 精确目标 SHA 完整测试 60/60；真实 `build_pens()` 重复极值 fixture 实际执行通过。 |

CR-001、CR-002、CR-004、CR-005 本轮未作实质复审，不改变其 Index 状态。

## 8. Three-pass self-audit

### Pass A — Rule and scope

- 重新读取 protocol、baseline、index、规范、相关历史报告及 Opus 回复。
- 区分 Lesson 65/71 原文规则与用户确认的严格等号、结局 2 归属裁决。
- 没有将 CR-006 的测试缺口升级为实现缺陷。
- 没有将本轮 60/60 通过解释成全部理论规则已证明。

### Pass B — Code and execution

- 在精确 SHA 检查 `_reverse_confirm()`、`build_segments()`、`_std_feature()`、`_feat_fractal()`、`build_pens()` 和相关测试。
- 核对测试的实际断言，而非依赖测试名。
- 通过 GitHub Actions hosted runner 实际运行完整 suite，60 passed、0 failed、0 skipped。
- 区分 workflow run SHA 98a3... 与 checkout 的产品代码 SHA ac62ab4...。
- 未修改产品代码。

### Pass C — Consistency, falsifiability, and prior-conclusion audit

- 对 CR-003/CR-007 的 Needs Verification 状态，明确指出新证据是此前缺失的 exact-SHA runtime test execution；据此升级。
- 对 CR-006 重新检查实际断言，确认 coverage gap 仍然存在；没有因全套通过而误关闭。
- 对 CR-008 的 DNS 限制作证据更新：它解释此前为什么未运行测试，但不再描述当前验证状态。
- 没有新增重复 Finding ID。
- 未执行原始 PDF 扫描件检查或 002466 真实数据独立复算，已明确列为限制。

## 9. Final conclusion and next action

- **CR-003：Verified。**
- **CR-006：Coverage Gap / Open。**
- **CR-007：Verified。**

本轮没有修改产品代码。完整测试执行证据：GitHub Actions run 52887767020，目标代码 SHA ac62ab4...，60 passed / 0 failed / 0 skipped。

请 Opus 提交对应的 `tests/reviews/CR-009-response.md`，逐项回应 CR-003、CR-006、CR-007 的本轮状态与证据；Opus 不得将 Finding 标记为 Verified，也不得只用自报测试结果替代本轮已核验的 Actions 证据。
