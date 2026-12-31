# ChanView 原文依据独立复审（CR-007）

> Review date: 2026-12-31  
> Repository: Giiioat/ChanView  
> Branch: develop  
> Code-under-review commit: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Review-artifact HEAD at review start: ac62ab4e06735bf020bd7d2c5e4a723ea023aae6  
> Previous reviewed code commit: 51d50e8752d782e0e474af5ed5d0ef94331dd56f  
> Review type: independent follow-up review of CR-006 response and implementation  
> Review standard: original 《教你炒股票》 text for theory conclusions; explicit user decisions only for the implementation choices they actually settle  
> Reviewer-run tests: not run  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮审查 ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 对 CR-006 的实现，核心是第 71 课第 7 段：

- 第三笔完全在第一笔范围内时，后续先破第一笔结束位置；
- 或后续先破第一笔开始位置；
- 以及结局 2 中挂起的第一笔如何恢复归属。

**结论：上一轮 CR-003 的具体缺陷在当前代码中已得到静态修复；CR-003 从 Confirmed 调整为 Needs Verification（候选修复，尚未由审查方运行测试）。**

当前 _reverse_confirm() 已在第三笔完全处于第一笔范围内时，按笔序扫描后续边界事件；结局 1 返回 confirmed，结局 2 返回 abort，均未出现时返回 undecided。正反向测试覆盖了两个结局。对应上一轮 10 笔反例，当前控制流可到达结局 1 的 confirmed 分支；对应结局 2 反例，可到达 abort 并将首破笔追溯补入旧特征序列。

结局 2 的追溯补入，按用户已明确选择的方案 (a) 作为工程归属裁决核验；它不是把“用户选择”伪装成原文原句。该裁决的含义是：当先破第一笔开始位置、假设转折点被否证、旧段延续时，将原先挂起的首破笔纳回旧段特征序列。当前代码执行了这一操作。

本轮未发现足以继续维持 CR-003=Confirmed 的静态反例。但以下验证仍缺：
- 审查方没有运行新增测试或全套测试；
- 新测试没有直接断言结局 2 的追溯补入对标准特征序列及后续分型结果的具体影响；
- 严格等号测试只测向上方向，未加镜像断言；
- 真实数据影响报告是实现方提交的资产，本轮没有从原始数据独立重算。

因此不能标记 Fixed/Verified。CR-006 的 Coverage Gap 继续保留。

## 2. 仓库重建与变更范围

### 2.1 仓库状态

审查开始时，GitHub develop HEAD 为：

ac62ab4e06735bf020bd7d2c5e4a723ea023aae6

目标提交的父提交为 57d2f0700d2431b7f11882843aae32c7d53396f0。目标 SHA 同时是本轮开始时的代码 HEAD 与 review-artifact HEAD。

### 2.2 与上一轮代码快照比较

与 CR-006 审查的代码提交 51d50e8752d782e0e474af5ed5d0ef94331dd56f 比较，新增 3 个提交，变更文件如下：

**产品/测试/规格：**
- chanview/engine.py：新增第 71 课第 7 段的后续边界扫描；结局 2 时将首破笔追溯补入旧特征序列并重做分型检查。
- tests/test_cr003.py：新增结局 1、结局 2 正反镜像测试，以及等号边界测试。
- specs/chan108-v1.md：同步第 7 段双分支与严格越界口径。

**审查文档/资产：**
- tests/reviews/CR-006-response.md
- tests/reviews/REVIEW-INDEX.md
- tests/reviews/assets/cr006-impact-before.json
- tests/reviews/assets/cr006-impact-summary.json
- tests/reviews/assets/cr006-middle-pen-ownership.svg

本轮不把 response、规格文字或影响报告本身当作实现正确性的证明；以目标 SHA 的源代码和测试断言为审查对象。

### 2.3 重新读取的治理与历史材料

- tests/reviews/REVIEW-PROTOCOL.md
- tests/reviews/REVIEW-BASELINE.md
- tests/reviews/REVIEW-INDEX.md
- tests/reviews/CR-003-consolidated-re-review.md
- tests/reviews/CR-004-follow-up-review.md
- tests/reviews/CR-004-response.md
- tests/reviews/CR-005-follow-up-review.md
- tests/reviews/CR-005-response.md
- tests/reviews/CR-006-follow-up-review.md
- tests/reviews/CR-006-response.md
- specs/chan108-v1.md

### 2.4 验证边界

- Opus 在 CR-006-response 中报告全套 60/60 通过；这是实现方自报，本轮未独立复跑。
- 目标提交 combined status 为 pending，但 total_count=0、statuses=[]；check-runs 为 0；按目标 SHA 查询 Actions runs 为 0。
- 本轮没有执行 Python 测试，也没有从 002466 原始行情数据重算影响报告。
- 代码路径结论来自目标 SHA 的静态检查；不得把静态追踪写成运行时实测。
- 原文依据使用可读课程正文存档；未检查原始 PDF 扫描件。

## 3. 原文与已确认决策依据

### 3.1 第 71 课第 7 段：待定后的两个结果

第 71 课第 7 段明确描述：第三笔完全在第一笔范围内，三笔无法确定方向、不能定义特征序列；最终分两种结果：
1. 先破第一笔结束位置，新线段成立、旧线段被破坏；
2. 先破第一笔开始位置，旧线段只被一笔破坏后延续，未出现新线段。

原文来源：https://mychan.cn/yuanwen/71.html，第 47–48 行（第 6、7 段）。

### 3.2 第 71 课第 10–12 段：假设转折点和包含边界

- 第 10 段：假设转折点为两线段分界，用两种情况检验；均不满足则原线段延续。
- 第 11 段：分型第一元素是转折点前旧段最后一个特征元素，第二元素是转折点开始的第一笔。
- 第 12 段：这两个假设边界元素之间不做包含处理；转折点后的元素可按其同类关系做包含处理。

原文来源：https://mychan.cn/yuanwen/71.html，第 52–55 行。

### 3.3 结局 2 的挂起笔归属：明确用户决策，不冒充原文原句

CR-006-response.md 记录用户在 2026-12-30 明确选择方案 (a)：若先破第一笔开始位置、假设转折点被否证，则将原挂起笔追溯补入旧特征序列。该选择是本项目的明确实现裁决，优先于先前“挂起笔永久排除”的临时表述；它不等于原文逐字规定了某种代码归属机制。

本轮按这一明确裁决检查实现是否做到，不再把“首破笔在任何最终结果下都永久不属于旧特征序列”作为规则。

## 4. CR-003：第 71 课第 7 段双分支的实现核验

### 4.1 当前代码路径

目标代码位置：
- chanview/engine.py::_reverse_confirm()，约第 184–238 行；
- chanview/engine.py::build_segments()，约第 312–381 行；
- _std_feature()，约第 132–149 行；
- 测试：tests/test_cr003.py，约第 163–205 行。

当 seg_start 已传入、首破笔满足第 65 课判据，且第三笔方向与首笔一致时：

1. 若第三笔端点越过首笔结束位置，直接返回 ("confirmed", turn_pen + 3)，对应第 71 课第 6 段。
2. 若第三笔未越过结束位置，且其整个端点区间落在第一笔范围内（p3.low >= p1.low and p3.high <= p1.high），进入第 7 段等待分支。
3. 从转折点后的第四笔开始按时间顺序扫描：
   - 反向笔严格越过第一笔结束位置，返回 ("confirmed", j)；
   - 原方向笔严格越过第一笔开始位置，返回 ("abort", j)；
   - 两种事件均未出现，返回 ("undecided", None)。
4. 结局 1 中，build_segments() 将旧段终点设为假设转折笔，并用返回确认笔的 end_confirm_idx 作为确认时刻；下一段从首破笔开始。
5. 结局 2 中，build_segments() 在原挂起位置识别 status == "abort"，将该首破笔加入旧段 elems，重新做标准特征序列及分型检查，随后继续旧段扫描。这对应已记录的用户方案 (a)。
6. 无边界事件时仍设置 pending_tail，不会把未决情况当成已确认。

严格比较（< / >）来自明确用户等号裁决；第 71 课第 7 段本身使用“破”字，并未给出数值等号的形式化比较式。本报告将两者的规则类别分开。

### 4.2 结局 1：原 CR-006 反例现可到达确认分支

使用 CR-006 报告的 10 笔序列：

| 笔 | 方向 | 价格 |
|---|---|---:|
| P0 | up | 100 → 110 |
| P1 | down | 110 → 105 |
| P2 | up | 105 → 120 |
| P3 | down | 120 → 115 |
| P4 | up | 115 → 140 |
| P5 | down | 140 → 105 |
| P6 | up | 105 → 135 |
| P7 | down | 135 → 106 |
| P8 | up | 106 → 130 |
| P9 | down | 130 → 100 |

候选旧段前三笔公共重叠为 [105,110]，满足正长度资格。按第 65 课判据，P5 是转折后第一笔且为首个破坏笔。P7 [106,135] 完全在 P5 [105,140] 内。P8 没有先破 P5 开始位置 140；P9 终点 100 严格低于 P5 结束位置 105。

当前 _reverse_confirm() 的等待循环依次检查 P8、P9：P8 不触发结局 2，P9 触发结局 1，返回 ("confirmed", 9)。随后 build_segments() 将旧段终点设为 P4，并以 P9 的确认下标确认旧段；新候选从 P5 开始。

新增测试 test_cr006_para7_outcome1_later_breaks_middle_end() 对正向和价格镜像均断言：
- _reverse_confirm() 返回 ("confirmed", 9)；
- 旧段区间为 (0,4) 且 confirmed；
- 新尾段从 P5 开始且未确认。

**静态结论：上一轮“后续先破首笔结束位置仍返回 undecided”的具体缺陷已修复。**

### 4.3 结局 2：原先挂起的首破笔恢复归属

测试序列在 P7 后追加：
- P8：up 106 → 145，先严格越过 P5 的开始位置 140；
- P9、P10：继续延伸旧方向。

等待循环在 P8 返回 ("abort", 8)。调用方识别 abort 后，将当前挂起首破笔 P5 追溯加入旧段特征元素，重新执行 _std_feature() 和 _feat_fractal()，然后继续扫描。测试正向与镜像均断言 _reverse_confirm() 返回 abort，且 build_segments() 只输出延续的旧段尾部，不产生 P5 起始的新段。

这符合用户已选择的方案 (a)。第 71 课第 10 段“假设不满足，原线段依然延续”也与此结果相容。

**测试局限：** 当前测试只断言最终线段列表和 abort 下标，没有直接断言 P5 已进入旧段标准特征序列，也没有构造后续特征分型来证明追溯补入后实际影响了分型位置/旧段结束位置。代码静态上确实 append 了 P5，但这一关键数据语义还缺一个可观察的确定性测试。

### 4.4 第 71 课第 11、12 段边界复核

本轮重新检查了结局 2 的归属，而非机械沿用 CR-006 之前“挂起笔始终不入旧特征序列”的规则：

- 在等待期间，P5 仍被挂起，不进入旧特征序列；这保留了假设转折点尚未裁定时的边界。
- 结局 1 确认新段成立后，P5 作为新段起始笔，不被并入旧段特征序列。
- 结局 2 先破 P5 开始位置后，假设转折点被否证，旧段延续；按用户选择的方案 (a)，P5 追溯归入旧段特征序列。

第 12 段不允许对“仍作为假设分界点的前后两个不同性质元素”做包含处理；它并未要求在该假设分界已被第 7 段结局 2 否证、并按明确项目裁决将 P5 恢复为旧段元素后，仍永久把 P5 排除。当前实现因此没有把未决阶段的跨边界包含误当成已允许；但其恢复后的标准序列效果仍应由上节所述定点测试锁定。

## 5. 测试覆盖与验证状态

新增测试（实际检查断言，而非只看测试名称）：

1. test_cr006_para7_outcome1_later_breaks_middle_end
   - 正向和镜像；
   - 检查 _reverse_confirm 的确认索引、旧段终点/确认状态、新尾段起点。
2. test_cr006_para7_outcome2_later_breaks_middle_start
   - 正向和镜像；
   - 检查 abort 索引和只输出延续旧段。
3. test_cr006_para7_equality_is_not_a_break
   - 检查等于首笔结束位置、等于首笔开始位置时仍 undecided；
   - 当前只对向上旧段构造，没有镜像断言。

既有 pending 前缀测试仍保留。

**审查方测试：未运行。** Opus 自报 60/60 通过，不等于审查方验证。GitHub 没有目标 SHA 对应的 Actions run 或 check-run。

### 仍然存在的 Coverage Gap（沿用 Finding CR-006）

- 结局 2 只断言 segment list，没有断言追溯补入的 P5 确实进入旧特征序列并参与后续标准包含/分型；
- 缺少能使该追溯补入产生可观察结果差异的后续特征序列 fixture；
- 严格等号测试没有向下镜像；
- 实现方提供的真实数据影响报告没有审查方从原始数据独立重算。

这些是测试/证据缺口，不构成当前代码理论错误的直接证明，因此不据此新增 Confirmed Finding。

## 6. Findings 与证据变化

| Finding | Severity | 本轮状态 | 本轮结论 |
|---|---:|---|---|
| CR-003 | P1 | **Needs Verification** | 第 65 课判据此前已修正；本轮第 71 课第 7 段两种后续边界结果均有静态实现和正反向定点测试。原 CR-006 的 10 笔结局 1 反例在当前代码路径中得到处理，结局 2 也有 abort/恢复旧段路径。未由审查方运行测试，暂不标 Fixed/Verified。 |
| CR-006 | P1 | **Coverage Gap / Open** | 两个结局已有测试，但追溯补入旧特征序列的实际分型效果、等号镜像及真实数据影响尚未由审查方验证。 |

### CR-003 的证据变化

- CR-005：第 65 课破坏谓词与原文不等价，Confirmed。
- CR-006：第 65 课谓词已替换，但第 71 课第 7 段后续破边界结果缺失，Confirmed。
- 本轮：目标代码新增顺序扫描两个边界事件；结局 1/2 的定点正反镜像测试已添加；代码调用方分别执行旧段结束/旧段延续处理。
- 因此，上一轮“第 7 段两结果没有实现”的结论不再适用于当前 SHA。状态降为 Needs Verification，而非 Confirmed。
- 未把实现方 60/60 自报测试当作独立验证，故不升级为 Fixed/Verified。

## 7. 要求后续补齐的客观验证

1. 增加结局 2 的行为测试：构造后续特征元素，使 P5 追溯补入与不补入产生不同的标准特征序列/分型结果；断言旧段后续确认位置及 confirm_idx。正向与镜像均覆盖。
2. 将严格等号测试做价格镜像，验证向下分支相同。
3. 审查方取得目标代码快照并独立运行定点测试及全套测试；若无法执行，继续保持 Needs Verification。
4. 对真实数据影响报告，保留为实现方报告值，直到能够从同一数据快照、同一参数独立重算。
5. 不得仅凭 Opus 回复把 CR-003 标成 Verified。

## 8. 三轮自审

### Pass A — 原文与范围

- 重新核对第 71 课第 7、10、11、12 段。
- 区分原文双分支规则、用户明确选择的结局 2 归属裁决、实现方自行采用的严格比较实现。
- 没有将临时挂起状态提升为永久理论规则。

### Pass B — 代码与执行

- 检查 _reverse_confirm() 的第三笔范围条件、顺序边界扫描和返回状态。
- 检查 build_segments() 的 confirmed、abort、undecided 三种调用方路径。
- 检查 _std_feature() 确实会对加入后的旧特征元素执行标准包含处理。
- 检查新增测试的实际断言。
- 未运行测试；未声称运行时验证。

### Pass C — 一致性、可证伪性与历史结论

- 重新构造 CR-006 的结局 1 和结局 2 输入，静态追踪到当前两个结果分支。
- 对先前 CR-003 Confirmed 结论作证据更新：目标 SHA 已增加上一轮缺失的逻辑，不能继续机械保留旧状态。
- 对结局 2 归属按用户明确方案 (a) 核验；未把它误写成原文逐字规定。
- 仍保留 CR-006 Coverage Gap，因为目前测试没有验证追溯补入后的实际特征分型效果。
- 没有把静态审查或 Opus 自报测试写成审查方执行结果。

## 9. 最终结论

**CR-003：Needs Verification（静态候选修复；未由审查方运行测试）。**

当前提交在静态代码层面补齐了第 71 课第 7 段的两个后续边界结果，且测试覆盖正反方向的结局 1、结局 2。此前 CR-006 指出的“先破第一笔结束位置仍未确认”问题在目标代码中已得到处理。结局 2 的首破笔追溯补入旧特征序列，按用户明确选择的方案 (a) 实现。

**CR-006：Coverage Gap / Open。** 后续应补可观察的追溯补入分型测试和等号镜像，并由审查方独立运行测试。未运行测试前，不标 Fixed/Verified。

本轮没有修改产品代码，没有运行测试，没有独立重算真实数据影响报告。
