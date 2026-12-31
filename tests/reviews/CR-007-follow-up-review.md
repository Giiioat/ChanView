# ChanView 独立复审（CR-007，合并整理版）

> Review date: 2026-12-31  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`  
> Original review-artifact HEAD: `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`  
> Consolidation base HEAD: `e4903684e8cf7f3eef8c6beb689cf6c5aca31d9e`  
> Review type: independent follow-up review and exact-commit test verification  
> Product/source-code changes by reviewer: none

## 1. Scope and final conclusions

本报告是对目标代码提交 `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6` 的唯一审查记录。目标提交之后到本次整理前的 6 个提交，只有 Review 报告和 `REVIEW-INDEX.md` 变更，没有产品代码、测试代码或规范文件变更。

本报告只保留能够由目标 SHA 的代码、实际测试断言、可核验 Actions 记录或明确用户裁决支持的结论；不把推测写成缺陷，也不把没有执行的验证写成已验证。

| Finding | Severity | 最终状态 | 结论 |
|---|---:|---|---|
| CR-003 | P1 | **Verified** | 第 71 课第 7 段后续先破中间笔结束位置/开始位置的两个分支，代码路径和正反方向测试均存在；完整仓库测试在精确目标 SHA 上实际通过。 |
| CR-006 | P1 | **Coverage Gap / Open** | 结局 2 的测试没有证明首破笔追溯补入后对旧特征序列包含处理及后续分型的可观察影响；等号边界没有向下镜像；002466 影响报告没有由审查方独立复算。以上是覆盖/证据缺口，不据此断言实现错误。 |
| CR-007 | P1 | **Verified** | `build_pens()` 的确定性测试实际验证端点区间、诊断 envelope 和重复极值 provenance；完整仓库测试通过。 |

CR-001、CR-002、CR-004、CR-005 不属于本轮复审范围，本报告不更新其状态。

## 2. Repository and change scope

### 2.1 Commit boundary

比较目标代码 SHA `ac62ab4...` 与整理前的 `develop` HEAD `e490368...`：

- 后续 6 个提交；
- 变更文件只有：
  - `tests/reviews/CR-007-follow-up-review.md`
  - `tests/reviews/CR-008-follow-up-review.md`
  - `tests/reviews/CR-009-follow-up-review.md`
  - `tests/reviews/REVIEW-INDEX.md`
- 没有 `chanview/`、`tests/`（测试代码）或 `specs/` 产品相关变更。

因此，CR-008、CR-009 没有审查新的实现提交；它们针对的仍是同一个 `ac62ab4...` 代码快照。本报告把有效的验证证据合并到本 CR-007，不把文档提交误认为产品进展。

### 2.2 Reviewed files and records

目标 SHA 上检查的代码/测试：

- `chanview/engine.py`：`_l65_breaks()`、`_reverse_confirm()`、`_std_feature()`、`_feat_fractal()`、`build_pens()`、`build_segments()`；
- `tests/test_cr003.py`：第 71 课第 7 段分支测试、等号测试、重复极值 provenance 测试；
- `specs/chan108-v1.md`：相关实现口径。

治理和历史材料：

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-006-follow-up-review.md`
- `tests/reviews/CR-006-response.md`
- `tests/reviews/CR-005-follow-up-review.md`
- `tests/reviews/CR-005-response.md`

## 3. Rule basis and decision categories

### 3.1 Source-backed rules

- 《教你炒股票》第 65 课第 14、15 段：笔破坏关系及索引间隔条件。来源：https://mychan.cn/yuanwen/65.html
- 《教你炒股票》第 71 课第 6、7 段：第三笔直接破第一笔结束位置的情形；第三笔完全在第一笔范围内时，后续先破第一笔结束位置或开始位置的两种结果。来源：https://mychan.cn/yuanwen/71.html
- 第 71 课第 11、12 段涉及假设转折点两侧元素的边界处理。来源同上。

本轮没有检查原始 PDF 扫描件；不对扫描件版本或未核对段落作结论。

### 3.2 Explicit user decisions (not presented as verbatim theory)

- 破坏必须严格越过，等号不算破坏：这是用户明确作出的项目实现裁决。
- 第 71 课第 7 段结局 2 中，先破第一笔开始位置、假设转折点被否证时，将此前挂起的首破笔追溯补入旧特征序列：这是用户明确选择的归属方案 (a)。

上述两项作为实现约束核对，不声称它们是原文逐字给出的代码规则。

## 4. CR-003 — Lesson 71 paragraph 7 branch handling

### 4.1 Implementation path

在目标 SHA 的 `_reverse_confirm()` 中：

1. 第三笔直接越过第一笔结束位置时返回 `confirmed`。
2. 第三笔完全处于第一笔价格范围内时，从其后的笔开始按时间顺序扫描：
   - 反向笔先严格越过第一笔结束位置，返回 `("confirmed", j)`；
   - 原方向笔先严格越过第一笔开始位置，返回 `("abort", j)`；
   - 两种事件均未发生，返回 `undecided`。
3. `build_segments()` 对 `confirmed` 结束旧段并从首破笔建立新候选；对 `abort` 按用户方案 (a) 恢复首破笔到旧特征序列并继续旧段扫描；对 `undecided` 保持 pending。

### 4.2 Actual test assertions

`tests/test_cr003.py` 中的以下测试已随完整测试套件在目标 SHA 上实际执行：

- `test_cr006_para7_outcome1_later_breaks_middle_end`
  - 正向及价格镜像；
  - 断言 `_reverse_confirm()` 返回 `("confirmed", 9)`；
  - 断言旧段终点、确认状态和 `confirm_idx`；
  - 断言新尾段从首破笔开始。
- `test_cr006_para7_outcome2_later_breaks_middle_start`
  - 正向及价格镜像；
  - 断言 `_reverse_confirm()` 返回 `("abort", 8)`；
  - 断言最终只有旧段延续，不在首破笔处建立新段。

### 4.3 Disposition

先前 CR-006 对 CR-003 的具体指控是：第三笔处于第一笔范围内后，后续先破第一笔结束位置的结果没有被识别。目标 SHA 已增加按笔序扫描两个边界事件的分支；相应结局 1/2 测试包含正反方向，并已实际通过。

因此，CR-003 从此前的 Confirmed / Needs Verification 更新为 **Verified**。该 Verified 仅覆盖本 Finding 所定义的第 71 课第 7 段两个分支及其当前测试所断言的线段状态，不代表所有相关边界行为均已覆盖；CR-006 的独立 coverage gap 仍保留。

## 5. CR-006 — remaining coverage gaps

本轮重新检查测试断言后，以下缺口仍然存在：

1. 结局 2 测试检查了 `abort` 返回值和最终旧段延续，但没有直接断言恢复的首破笔进入旧段标准特征序列后，实际如何影响后续包含处理、分型位置或线段确认位置。
2. `test_cr006_para7_equality_is_not_a_break` 只构造向上方向，没有价格镜像/向下方向断言。
3. Opus 提供的 002466 before/after 影响资产没有由审查方使用相同原始数据、参数和代码快照独立重算。

这些是测试覆盖和独立证据不足。它们本身不能证明当前实现违反原文，故维持 **Coverage Gap / Open**，不新增或臆造实现缺陷。

客观关闭条件：
- 增加结局 2 的确定性用例，使首破笔追溯补入后的标准特征序列/分型效果可观察，并断言相关位置和 `confirm_idx`；
- 增加等号边界的向下镜像测试；
- 在原始数据、参数和运行环境可复现时，独立重算 002466 影响资产。

## 6. CR-007 — endpoint, envelope, and provenance

按已记录的项目决定，`Pen.high/low` 使用端点分型价格；覆盖 K 线的 envelope 和极值 provenance 是诊断信息，不替代结构端点。

`test_cr007_build_pens_synthetic_envelope_repeated_extremes` 直接调用目标 SHA 的 `build_pens()`，断言：

- 端点 `high/low` 不被内部极值改变；
- `envelope_high/low` 保留覆盖区间内的实际包络；
- 重复低极值下标完整保留为 `(2, 3)`；
- 重复内部高极值下标完整保留为 `(1, 2)`；
- 对应的 `has_inside_extreme` 与 fixture 预期一致。

该测试随下述完整测试套件实际执行并通过。因此 CR-007 从 Needs Verification 更新为 **Verified**。该结论限于 Finding 所定义的 endpoint/envelope/provenance 行为和上述确定性 fixture，不扩大为对所有数据路径的全面正确性背书。

## 7. Exact-SHA runtime test evidence

GitHub Actions 托管 Runner 对目标代码快照执行完整仓库测试：

- Actions run：52887767020
- Run URL：https://github.com/Giiioat/ChanView/actions/runs/52887767020
- Job ID：163732066714
- Workflow run head SHA：`98a3a6248d606f96065868946888f2524513cefa`
- workflow 显式 checkout 的被测代码 SHA：`ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`
- Python：3.11.18
- pytest：9.2.0
- Runner：Ubuntu 26.04.1
- 命令：

```bash
python -m pytest -q --junitxml=pytest-results.xml
```

结果：**60 passed, 0 failed, 0 skipped**。Job 和 workflow run 均为 success。

测试报告 artifact：https://github.com/Giiioat/ChanView/actions/runs/52887767020/artifacts/18298540019

SHA 说明：`98a3...` 是承载临时验证 workflow 的提交；workflow checkout 明确固定到被测产品代码 `ac62ab4...`。不能把 workflow head SHA 写成被测代码 SHA。

验证边界：
- 这是 GitHub Actions 托管 Runner 对完整仓库测试套件的实际执行结果，不是 Opus 自报。
- 没有独立重算 002466 真实数据影响报告。
- 临时验证分支 `review-runner-ac62ab4` 已恢复指向原始目标 SHA；分支仍存在，未声称已删除。
- 本轮没有修改产品代码或测试代码。

## 8. Final finding status

| Finding | Severity | Status | Evidence |
|---|---:|---|---|
| CR-003 | P1 | **Verified** | 第 71 课第 7 段两个结果的正反向测试在精确目标 SHA 上实际执行通过；代码调用路径复核一致。 |
| CR-006 | P1 | **Coverage Gap / Open** | 结局 2 下游可观察断言、等号向下镜像和真实数据影响独立复算仍缺。 |
| CR-007 | P1 | **Verified** | 实际 `build_pens()` 重复极值 fixture 与完整测试套件执行通过。 |

## 9. Three-pass self-audit

### Pass A — Rule and scope
- 区分第 65/71 课原文、用户明确裁决和工程实现。
- 没有将结局 2 的归属方案或严格等号口径伪装成原文逐字公式。
- 没有把 Coverage Gap 说成已证实实现缺陷。

### Pass B — Code and execution
- 在精确目标 SHA 检查 `_reverse_confirm()`、`build_segments()`、`_std_feature()`、`_feat_fractal()`、`build_pens()` 和对应测试。
- 检查实际断言，不以测试名称代替覆盖证据。
- 核对 GitHub Actions run、job 和 checkout SHA；完整测试 60/60 实际通过。
- 未修改产品代码。

### Pass C — Consistency and prior-conclusion audit
- CR-003 从未解决的实现缺陷收敛为已覆盖并通过测试的两个边界分支；没有把 CR-006 的更深覆盖要求混入 CR-003 的 Verified 范围。
- CR-006 仍为 Coverage Gap / Open；没有因全套测试通过而关闭缺失断言。
- CR-007 的验证依据是实际 `build_pens()` fixture 和完整测试执行，不是隔离 scratch reproduction。
- 未声称复算真实数据影响报告或检查原始 PDF 扫描件。

## 10. Final conclusion

本报告为目标代码提交 `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6` 的合并整理版，也是当前唯一保留的本轮审查报告。

- **CR-003：Verified**
- **CR-006：Coverage Gap / Open**
- **CR-007：Verified**

完整测试：GitHub Actions run 52887767020，60 passed / 0 failed / 0 skipped。

本报告不包含无法证实的推测，不将测试缺口升级为实现错误，也不把未执行的数据复算写成已完成。
