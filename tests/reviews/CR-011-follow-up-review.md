# ChanView 独立跟进复审（CR-011）

> Review date: 2026-12-31  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `02f6663aecd53d372b59d16af0a114d81ef26c52`  
> Review-artifact HEAD at review start: `dc903e4a6c2ed706e2d39ae2dc4a5c7531b4d86f`  
> Previous reviewed code snapshot: `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`  
> Review type: independent follow-up review  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮按 `REVIEW-PROTOCOL.md` 复核新提交 `02f6663...`，重点是 CR-006 的三项覆盖/证据缺口：

1. 第 71 课第 7 段结局 2 中，挂起首破笔追溯补入后，是否有可观察的下游特征序列/分型断言；
2. 等号边界是否有向下镜像测试；
3. 002466 before/after 影响是否可由审查方独立复算。

**结论：CR-006 仍为 P1 / Coverage Gap / Open，但缺口已缩小。** 新增等号镜像断言已补入测试源码；结局 2 新增了生产函数输出断言和一组独立构造的标准特征序列断言，较上一轮有实质改善，但二者之间缺少直接的生产路径观测/负对照；影响复算脚本只复算 after，并依赖未纳入仓库的 `data_cache/` 文件。因此，尚不足以关闭 CR-006。

本轮没有发现足以新增实现缺陷 Finding 的证据。没有修改产品代码、测试代码或规范。

| Finding | Severity | 本轮结论 | 状态 |
|---|---:|---|---|
| CR-003 | P1 | 本轮未修改其实现路径；沿用在 `ac62ab4...` 上的既有验证范围，本轮未重测。 | Verified（carry-forward） |
| CR-006 | P1 | 新增测试补强了结局 2 输出与等号镜像；生产路径内部标准特征序列关联、负对照、before/after 独立复算和运行时验证仍不足。 | **Coverage Gap / Open** |
| CR-007 | P1 | 本轮未修改其实现路径；沿用在 `ac62ab4...` 上的既有验证范围，本轮未重测。 | Verified（carry-forward） |

## 2. Repository reconstruction and change scope

### 2.1 Repository identity

审查时最新 `develop` HEAD：

`dc903e4a6c2ed706e2d39ae2dc4a5c7531b4d86f`

代码审查目标为 `02f6663aecd53d372b59d16af0a114d81ef26c52`，不是最新文档 HEAD。比较 `02f6663...` 到当前 HEAD，之后只有两个文档提交：

- `1dd6dcae6515241d0ac38be270cd27a0e787c7c4`：新增 `tests/reviews/CR-010-follow-up-review.md`；
- `dc903e4a6c2ed706e2d39ae2dc4a5c7531b4d86f`：更新 `tests/reviews/REVIEW-INDEX.md`。

这两个提交没有产品代码、测试代码或规范文件变化。

目标提交 `02f6663...` 的变更内容为：

- 新增 `tests/reviews/CR-007-response.md`；
- 新增 `tests/reviews/assets/reproduce_cr006_impact.py`；
- 修改 `tests/test_cr003.py`。

目标提交没有修改 `chanview/engine.py` 或 `specs/chan108-v1.md`。提交信息中的“fix(reviews)”不能理解为产品逻辑修复。

### 2.2 Re-read materials

本轮重新读取：

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-007-follow-up-review.md`
- `tests/reviews/CR-007-response.md`
- `tests/reviews/CR-006-follow-up-review.md`
- `tests/reviews/CR-006-response.md`
- `tests/reviews/CR-010-follow-up-review.md`
- `specs/chan108-v1.md`
- 目标 SHA 的 `chanview/engine.py`、`tests/test_cr003.py`、影响复算脚本及 JSON 资产、`.gitignore`。

### 2.3 Rule categories

- 第 71 课第 7 段对第三笔在第一笔范围内时的后续两种先后结果，是原文依据。
- “先破”必须严格越过、等号不算破，是用户明确的项目裁决；不是声称原文给出了逐字的等号公式。
- 结局 2 假设转折点被否证后，将此前挂起首破笔追溯补入旧特征序列，是用户明确选择的方案 (a)；不是声称原文逐字规定了软件状态处理方式。

## 3. CR-006 evidence delta

### 3.1 Outcome-2 observable test

新增测试：`test_cr006_para7_outcome2_restored_pen_observable_effect`。

源码中实际存在两组断言：

1. 测试自行从 pen 下标 `(1, 3, 5, 7, 9, 11)` 构造 `_FE` 列表，调用 `_std_feature()` 和 `_feat_fractal()`，断言合并后的五个标准特征元素及分型位置 3。
2. 对正向和价格镜像输入调用生产函数 `build_segments()`，断言旧段为 `(0, 8, direction, confirmed=True, confirm_idx=119)`，尾段从 pen 9 开始。

这是实质性补强：它不再只检查 `abort` 返回值和旧段未确认延续；也明确检查了生产函数最终的确认结果。

但第一组标准特征序列断言是测试代码自行按固定下标构造 `elems`，不是从 `build_segments()` 内部实际生成的 `elems` 读取或观察。第二组确实经过生产 `build_segments()`，但只断言最终 Segment 输出。测试没有加入“省略恢复笔 P5”的负对照，来证明生产路径中的恢复动作是该标准特征序列/分型结果的必要原因。

静态代码追踪确认，目标 SHA 的 `build_segments()` 在 `_reverse_confirm()` 返回 `abort` 后，确实执行 `elems.append(_FE(p.high, p.low, k, k))`，再调用 `_std_feature()` 和 `_feat_fractal()`。因此实现路径与用户方案 (a) 的意图一致；剩余问题是测试证据没有把该生产路径内部状态与手工构造的特征序列断言直接绑定。

**本项评价：部分补齐，不再描述为“完全没有结局 2 下游断言”；但尚未达到 CR-006 原定的直接生产路径观测/负对照关闭标准。**

### 3.2 Equality mirror

`test_cr006_para7_equality_is_not_a_break` 现已对两种边界情况分别执行正向与价格镜像：

- 后续反向笔终点恰等于第一笔结束位置；
- 后续同向笔终点恰等于第一笔开始位置。

源码断言 `_reverse_confirm()` 返回 `("undecided", None)`，并断言旧段未确认、终点仍为转折笔。

此前“等号测试缺向下镜像”的源码覆盖缺口已补入。由于本轮未运行测试，结论仅为**测试源码中存在这些断言**，不是声称运行时已通过。

### 3.3 Impact reproduction script

新增 `tests/reviews/assets/reproduce_cr006_impact.py`。静态检查脚本可确认：

- 对 `sample600`、日线和 30m 数据调用当前 `analyze()`；
- 将当前 after 指标、信号类别及线段明细与 `cr006-impact-summary.json` 中的 after 字段比较；
- 不匹配时返回非零退出码。

但脚本存在两个决定性限制：

1. 它只读取 `cr006-impact-summary.json` 并比较 after 字段；没有读取仓库中已有的 `cr006-impact-before.json`，也没有在修复前代码快照上重算 before。因此它不是完整的 before/after 独立复算。
2. 日线与 30m 输入分别来自 `data_cache/sz002466_qfq.csv` 和 `data_cache/sz002466_30m_sinaraw.csv`；目标 SHA 的 `.gitignore` 忽略整个 `data_cache/`，这两个输入不在提交中。仅凭干净 checkout 无法运行脚本。脚本也没有固化数据文件哈希或可验证的稳定获取步骤。

`CR-007-response.md` 记录的 MATCH 和 61/61 是实现方自报结果，不是审查方独立执行证据。不能据此关闭独立复算缺口。

### 3.4 CR-006 disposition

证据变化：

- **此前：** 结局 2 下游断言不足；等号边界没有向下镜像；真实数据影响没有独立复算。
- **现在：** 增加了 `build_segments()` 的最终段/确认位置断言；增加了独立标准特征序列断言；补入等号边界镜像测试；增加 after 结果核对脚本。
- **仍未解决：** 标准特征序列断言没有直接观察生产路径内部结果，也没有省略恢复笔的负对照；脚本不复算 before，且依赖未提交数据；本轮没有 reviewer-run 测试或目标 SHA CI 结果。

因此 CR-006 继续为 **Coverage Gap / Open**。这不是对当前实现提出新的已证实错误，也不否认本次测试补强的价值。

## 4. CR-003 and CR-007 carry-forward

目标提交没有修改 `chanview/engine.py`，也没有修改与 CR-003/CR-007 对应的实现规则。因此没有新代码证据推翻上一轮在精确代码 SHA `ac62ab4...` 上的结论：

- CR-003 继续保留 Verified，但这是沿用上一轮精确 SHA 的测试/代码证据；
- CR-007 继续保留 Verified，但这是沿用上一轮精确 SHA 的测试/代码证据。

本轮未在 `02f6663...` 上运行测试，不能将两项表述为本轮重新验证通过。

## 5. Tests and CI

Reviewer-run tests: **not run**。

本轮没有可用的目标 SHA CI 通过证据：

- 对 `02f6663...` 查询 push workflow runs：空列表；
- 查询该 SHA combined commit statuses：空列表。

因此，Opus 回复中所述 61/61 不能作为审查方或 CI 在目标 SHA 上的独立验证结果。

真实数据影响复算：**not run**。当前审查环境没有取得被 `.gitignore` 排除的日线与 30m 输入文件，且脚本本身不重算 before。

## 6. Required closure evidence

关闭 CR-006 前，建议补齐以下可客观复核证据：

1. 将结局 2 的生产路径实际标准特征序列/分型结果暴露给测试断言（例如受控 spy/test seam），并加入省略恢复笔时结果不同的负对照；保留正反方向。
2. 在精确目标 SHA 上由审查方独立运行定点测试和完整测试套件，或提供可检查的 GitHub Actions 运行记录，且明确 checkout 的代码 SHA。
3. 提供可识别、可复现的数据输入（纳入可审查资产，或提供稳定获取说明及 SHA-256）；脚本同时验证 before/after，而不只是 after。由审查方独立执行并记录。

## 7. Three-pass self-audit

### Pass A — Rule and scope

- 重读 `specs/chan108-v1.md` §5，区分第 71 课原文与用户确认的严格等号/方案 (a) 裁决。
- 没有将测试结构或 Opus 回复当作理论规则。
- 没有把 coverage gap 升级成已证实实现缺陷。

### Pass B — Code and execution

- 静态追踪 `_reverse_confirm()` 返回 abort 后，`build_segments()` 追加挂起笔并重算标准特征序列的路径。
- 检查新增测试真实断言，区分手工构造的 `_FE` 列表与生产函数最终 Segment 输出。
- 检查复算脚本的输入、读取的 JSON 和比较字段。
- 测试与真实数据脚本均未运行；目标 SHA 无 CI/status 记录。

### Pass C — Consistency and prior-conclusion audit

- 保持 CR-006 稳定 Finding ID；将等号镜像标记为源码已补，不再声称它仍缺失。
- 对新增结局 2 测试给予部分覆盖认可，同时保留其生产路径关联和负对照缺口。
- 不依据 Opus 自报的 61/61 或 MATCH 关闭 Finding。
- CR-003/CR-007 仅沿用上一轮 Verified 范围，没有冒称本轮重测。

## 8. Final conclusion

- **CR-003：Verified（沿用 `ac62ab4...` 的既有证据，本轮未重测）。**
- **CR-006：Coverage Gap / Open（部分测试补强已提交；生产路径直接观测/负对照、完整 before/after 数据复算及独立运行证据仍不足）。**
- **CR-007：Verified（沿用 `ac62ab4...` 的既有证据，本轮未重测）。**

本轮未修改产品代码、测试代码或规范。目标 SHA `02f6663...` 的新测试和复算资产已静态检查；测试未由审查方执行，真实数据未独立复算。
