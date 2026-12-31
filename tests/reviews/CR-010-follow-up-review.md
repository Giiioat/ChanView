# ChanView 独立跟进复审（CR-010）

> Review date: 2026-12-31  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `02f6663aecd53d372b59d16af0a114d81ef26c52`  
> Review-artifact HEAD at review start: `02f6663aecd53d372b59d16af0a114d81ef26c52`  
> Previous reviewed code snapshot: `ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`  
> Review type: independent follow-up review  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮审查目标是 `develop` 最新代码提交 `02f6663aecd53d372b59d16af0a114d81ef26c52`。与上一轮 review 文档 HEAD `64ceac3dd6a148ac456611bd904bbe0401a41675` 比较，新增/修改仅三项：

- 新增 `tests/reviews/CR-007-response.md`；
- 新增 `tests/reviews/assets/reproduce_cr006_impact.py`；
- 修改 `tests/test_cr003.py`。

没有 `chanview/` 产品代码或 `specs/` 规范变更。核心状态机实现仍是上一轮已审查的代码；本轮主要检查 CR-006 的测试补强和影响复算资产是否真正弥补原缺口。

| Finding | Severity | 本轮结论 | 状态 |
|---|---:|---|---|
| CR-003 | P1 | 本轮没有改变其实现代码或既有证据范围。保留上一轮在 `ac62ab4` 上的验证结论；本轮未重新运行测试。 | Verified（沿用上一轮证据，非本轮重测） |
| CR-006 | P1 | 新增结局 2 结果断言和等号向下镜像；但结局 2 的特征序列断言与生产路径未完全直接绑定，且影响复算脚本依赖未随仓库提供的数据文件，也未独立重算 before/after。测试/复算证据仍不完整。 | **Coverage Gap / Open** |
| CR-007 | P1 | 本轮没有改变其实现代码或既有证据范围。保留上一轮在 `ac62ab4` 上的验证结论；本轮未重新运行测试。 | Verified（沿用上一轮证据，非本轮重测） |

本轮没有发现足以支持新增实现缺陷 Finding 的证据。CR-006 不因实现方回复中的 FIXED 声明而关闭。

## 2. Repository reconstruction and consulted evidence

已重新读取：

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-007-follow-up-review.md`
- `tests/reviews/CR-007-response.md`
- `tests/reviews/CR-006-follow-up-review.md`
- `tests/reviews/CR-006-response.md`
- `specs/chan108-v1.md`
- 目标 SHA 的 `chanview/engine.py`、`tests/test_cr003.py) 和本轮新增复算脚本及 JSON 资产。

提交边界核对：

- `64ceac3... → 02f6663...`：1 个提交；
- 变更文件只有上述三项；
- `chanview/engine.py`、`specs/chan108-v1.md` 均未变化；
- `develop` 与目标 SHA `02f6663...` 完全一致。

本轮编号使用 CR-010：此前 CR-008、CR-009 曾按用户要求从当前分支移除，编号不复用，以免把新一轮报告与 Git 历史中已使用过的编号混淆。

## 3. Rule and decision basis

### 3.1 Source-backed rules

《教你炒股票》第 71 课第 7 段明确区分第三笔完全处于第一笔范围内后的两种先后结果：

- 后续先破第一笔结束位置：新线段成立，旧线段被破坏；
- 后续先破第一笔开始位置：旧线段延续，新线段不出现。

第 71 课第 12 段要求假设转折点前后两个元素不做跨边界包含处理；转折点后的元素可按所属同一特征序列处理。

第 67 课规定标准特征序列的包含处理、分型及两种缺口情形；出现相应特征序列分型是线段结束的前提。

Sources:
- https://mychan.cn/yuanwen/71.html （第 7、12 段）
- https://blog.simonliu.cn/html/chanlun/read/jiaonichaogu/lesson-067/ （标准特征序列与分型）

### 3.2 Confirmed project decisions

以下是项目裁决，不伪称为原文逐字代码规则：

- 等号不算“破”，必须严格越过；
- 第 71 课第 7 段结局 2 中，假设转折点被否证后，将此前挂起的首破笔追溯补入旧特征序列，采用用户裁决 (a)。

目标 SHA 的 `specs/chan108-v1.md` §5 已记录上述口径。

## 4. CR-006 evidence delta

### 4.1 Outcome-2 downstream test

新增测试：`test_cr006_para7_outcome2_restored_pen_observable_effect`。

实际断言包括：

- `_reverse_confirm(...)` 在结局 2 返回 `("abort", 8)`；
- `build_segments()` 输出旧段 `(0, 8, direction, confirmed=True, confirm_idx=119)`；
- 后续尾段从 pen 9 开始；
- 正向和价格镜像方向均有断言。

这比旧测试仅检查 abort 和未确认尾段有实质进步。目标 SHA 的 `build_segments()` 在 abort 分支中确实把挂起笔追加到 `elems`，随后重新执行 `_std_feature()` 与 `_feat_fractal()`；调用路径与用户裁决 (a) 的代码意图一致。

但测试中单独检查标准特征序列的部分，是测试自行从固定 pen 下标 `(1, 3, 5, 7, 9, 11)` 构造 `_FE` 列表后调用 `_std_feature()`。这证明了“给定包含 pen 5 的元素列表时，标准化结果及分型位置为何”，但不是从 `build_segments()` 生产路径直接观测其内部 `elems`。测试也没有显式构造“不恢复 pen 5”的对照断言，以证明该用例对恢复行为具有区分力。

因此，本轮确认新增了有价值的端到端结果断言和独立的特征序列计算断言；但不能把两者表述为已经直接观测到生产路径内部标准特征序列的完整测试。建议后续通过可观测测试 seam/spy，或一个能证明省略 pen 5 时结果不同的负对照，把“恢复首破笔 → 标准特征序列 → 分型 → confirm_idx”的证据链闭合。

### 4.2 Equality mirror test

`test_cr006_para7_equality_is_not_a_break` 现已覆盖：

- 后续反向笔终点恰等于第一笔结束位置；
- 后续同向笔终点恰等于第一笔开始位置；
- 上述两种情形的正向及价格镜像方向；
- `_reverse_confirm()` 返回 `undecided`，旧段保持未确认且终点仍为转折笔。

静态检查确认该测试断言覆盖了此前缺少的向下镜像。测试没有由本审查方运行，故仅确认测试源码中存在这些断言，不宣称本轮运行通过。

### 4.3 Real-data impact reproduction script

新增脚本 `tests/reviews/assets/reproduce_cr006_impact.py`：

- 使用当前代码的 `analyze()` 重算 sample600、日线和 30m 数据；
- 将重算的 after 指标及完整线段明细与 `cr006-impact-summary.json` 中保存的 after 结果比较；
- 对不匹配返回非零退出码。

脚本有两项实质限制：

1. 日线和 30m 输入分别来自 `data_cache/sz002466_qfq.csv`、`data_cache/sz002466_30m_sinaraw.csv`。仓库 `.gitignore` 明确忽略整个 `data_cache/`；两个文件不在目标提交中。因此干净 checkout 不能仅凭仓库内容运行该脚本，必须另外提供数据文件。
2. 脚本只读取 `cr006-impact-summary.json` 并重算/比较 after 结果；没有读取 `cr006-impact-before.json`，也没有在旧代码快照上重算 before 结果。因此它能核对当前 after 输出是否匹配保存的 after 资产，但不能单独复现完整 before/after 差异。数据文件身份/哈希也没有固化在脚本或 manifest 中。

实现方在回复中自报脚本本机运行 MATCH；这是实现方证据，不是审查方独立复算。本轮未取得被忽略的数据文件，未执行该脚本。故原 CR-006 中“真实数据影响报告尚未由审查方独立复算”的缺口仍然存在。

### 4.4 CR-006 disposition

证据变化：

- 原结论：结局 2 下游效果断言缺失、等号边界无向下镜像、真实数据影响报告未独立复算。
- 新证据：增加结局 2 最终线段结果断言、标准特征序列独立构造断言、等号镜像测试，以及 after 结果核对脚本。
- 仍未解决：生产路径内部标准特征序列没有被直接观测/负对照；本轮没有运行测试；复算脚本依赖未提交的数据文件，且不重算 before 结果。

因此 CR-006 维持 **Coverage Gap / Open**。这不表示发现了新的实现错误，也不否认新增测试带来的覆盖改进。

客观关闭条件：

1. 对结局 2 增加能直接关联生产路径首破笔恢复、标准特征序列、分型和 `confirm_idx` 的断言，最好附省略恢复笔时结果不同的负对照；
2. 在目标 SHA 上由审查方独立运行定点测试和完整测试套件；
3. 提供可识别且可复现的数据输入（文件或稳定获取说明及哈希），并让脚本同时核验 before/after 资产；由审查方独立执行并记录结果。

## 5. CR-003 and CR-007 carry-forward

本轮变更没有触及 `chanview/engine.py` 或相关规范，因此没有新的代码证据推翻上一轮结论：

- CR-003 仍保留上一轮在 `ac62ab4...` 精确代码快照上的 Verified 结论；
- CR-007 仍保留上一轮在 `ac62ab4...` 精确代码快照上的 Verified 结论。

注意：这两个状态沿用上一轮已核验的精确 SHA 和 Actions 证据；本轮没有在 `02f6663...` 上重新执行测试，不能把它们写成“本轮重新验证通过”。

## 6. Tests and CI

Reviewer-run tests: **not run**.

尝试在本地克隆仓库并运行 `python -m pytest -q`，但执行环境无法解析 `github.com`（DNS/network unavailable），克隆未成功，因此没有本地测试结果。

目标 SHA 的 GitHub Actions 核验：

- 查询 `02f6663...` 的 push workflow runs：空列表；
- 查询该 SHA 的 combined commit statuses：空列表。

因此没有本轮可引用的 CI 成功记录，也没有证据支持“61/61 通过”是审查方或 CI 在目标 SHA 上的实际结果。该数字仅见于 Opus 回复，按守则不作为独立验证。

## 7. Three-pass self-audit

### Pass A — Rule and scope

- 重新核对第 67 课、第 71 课第 7/12 段和目标 SHA 的规范 §5。
- 区分原文规则与用户裁决 (a)、严格等号口径。
- 没有把用户裁决说成原文逐字规定。

### Pass B — Code and execution

- 静态追踪 `_reverse_confirm()` 的 outcome-2 abort 路径及 `build_segments()` 中挂起笔恢复后的特征序列处理。
- 逐项检查新增测试的真实断言，而不是只根据测试名或 Opus 描述判断。
- 检查复算脚本读取的输入和 JSON 比对范围。
- 测试未运行，真实数据脚本未运行；这些限制已明确记录。

### Pass C — Consistency and prior-conclusion audit

- 沿用稳定 Finding ID CR-006，没有将覆盖缺口改写成实现缺陷。
- 对已补的等号镜像与结局 2 输出断言给予明确认可，没有继续声称这些测试不存在。
- 没有因 Opus 自报 61/61 或 MATCH 而标记 Verified。
- CR-003/CR-007 的旧 Verified 状态限定在上一轮目标 SHA，不冒称本轮重测。

## 8. Final conclusion

- **CR-003：Verified（沿用上一轮 ac62ab4 证据，本轮未重测）。**
- **CR-006：Coverage Gap / Open（部分测试补强已提交，生产路径直接观测和真实数据独立复算仍未闭合）。**
- **CR-007：Verified（沿用上一轮 ac62ab4 证据，本轮未重测）。**

本轮没有修改产品代码、测试代码或规范；只新增本审查报告并更新 Review Index。CR-006 不关闭，等待上述客观证据补齐。
