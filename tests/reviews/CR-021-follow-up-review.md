# ChanView 独立跟进审查（CR-021）

- Review ID：CR-021
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- develop HEAD at review start：`4dd4e6b4eb17b0712cf859e44f8d274b5d846080`
- Code-under-review：`fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`
- Prior reviewed product-code snapshot：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review-artifact HEAD at review start：`4dd4e6b4eb17b0712cf859e44f8d274b5d846080`
- Review type：CR-020 independent follow-up review + exact-SHA Actions verification
- Product/source-code changes by Reviewer：none

## 1. Scope and conclusion

本轮依照 `tests/reviews/REVIEW-PROTOCOL.md` 独立复核 Opus 对 CR-020 的回复和提交。

**结论：BT-001、BT-002 的修复经代码与精确 SHA CI 验证成立；NEST-001 仍不能关闭；T+1 取消语义仍是待用户确认的工程决策。**

- **BT-001 — Fixed/Verified at `fd9b1d1`（限定范围）**：PAN→TREND 升级只产生一次，新增多前缀测试通过。
- **BT-002 — Fixed/Verified at `fd9b1d1`（限定范围）**：`run_generic(multilevel=True)` 正确把 profile 以关键字传入；D2 formal-linkage 事件能进入 `run_generic` 返回的 `causal_events`，并传给 executor。
- **NEST-001 — Coverage Gap / Needs Verification，保持开放**：新增实现覆盖了部分反例，但尚未证明细级别段跨越父级时间跨度边界时的极值归属，也没有覆盖中枢延伸的边界情形。新增规范条款属于 Opus 写入的工程口径，不能自动视为用户已经确认的理论规则。
- **T+1 — Open Question，保持开放**：代码和测试验证了“下一根执行K线尝试、同日卖单取消”的行为；但取消而非顺延是 Opus 新增的工程裁决，当前证据中没有用户对该裁决的明确确认。

本轮没有修改产品源码、测试代码或规范。Review Index 的重复/错位记录会在本轮更新时一并清理；不修改既有不可变报告。

## 2. Repository reconstruction and governing evidence

### 2.1 Commit boundary

GitHub commit search 返回的最新 `develop` HEAD 为：

- `4dd4e6b4eb17b0712cf859e44f8d274b5d846080` — `docs(review): backfill CR-020 CI run 52992698415 evidence`。
- 该 HEAD 只回填 `CR-020-response.md` 和 `REVIEW-INDEX.md` 中的提交 SHA / Actions run 证据，是 review-documentation commit。
- 最新产品/测试/规范提交为 `fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`，父提交为 `9a86d28be02c10ac251e9a3ea878306524c1b367`。
- 与 CR-020 审查的产品代码快照 `4a0313455f983798a56e4155a6497bcddbea203d` 相比，`fd9b1d1` 修改：
  - `chanview/backtest.py`
  - `chanview/multilevel.py`
  - `specs/chan108-v1.md`
  - `tests/test_v2.py`
  - 新增 `tests/reviews/CR-020-response.md)

### 2.2 Documents re-read

本轮重新读取：

- `tests/reviews/REVIEW-PROTOCOL.md`（§§1–12）
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `specs/chan108-v1.md`（重点 §11.5、§11.6）
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-017-follow-up-review.md`
- `tests/reviews/CR-019-follow-up-review.md`
- `tests/reviews/CR-020-functional-backtest-review.md`
- `tests/reviews/CR-020-response.md`
- 精确目标 SHA 下的 `chanview/backtest.py`、`chanview/multilevel.py`、`chanview/models.py`、`chanview/engine.py`、`chanview/signals.py`、`tests/test_v2.py` 和 Actions workflow。

规则分类继续遵守 protocol：规范/原文支持的规则、已确认项目决策、工程假设和开放问题必须分开。尤其是 CR-020 response 中新增的 §11.5 否证时间窗与 §11.6 订单有效期，虽已写入当前文件，但其“工程口径”属性不能被改写成缠论原文结论，也不能仅因实现方提交规范变更就推定用户已批准。

## 3. BT-001 — PAN→TREND duplicate event

**Severity：P1**  
**Prior status：Confirmed at `4a031345`**  
**Current disposition：Fixed/Verified at `fd9b1d1`，限定为重复事件问题**

### Rule and execution path

`discover_causal_signals()` 按 `(chart_idx, side)` 去重；文档字符串明确允许 PAN 信号在有限窗口内升级为 TREND 信号。升级只应在同一 key 上发生一次，之后的前缀不能反复生成同一趋势事件。

### Code evidence

目标 SHA 的 `chanview/backtest.py::discover_causal_signals`：

1. 新增 `upgraded` 集合，记录已消费 PAN→TREND 升级的 key；
2. 升级条件增加 `key not in upgraded`；
3. 升级发生时执行 `upgraded.add(key)`，并将 `seen[key]` 更新为当前 TREND kind，同时保留原始 `prev_idx` 供窗口计算；
4. 后续前缀看到相同 TREND kind 时，既不再满足 PAN 前态，也不再满足未消费条件，因此不会重复 append。

这解决了 CR-020 所指出的“seen 始终保留 PAN，导致后续每个前缀重复发出 TREND”的状态机问题。

### Test evidence

新增 `test_cr020_bt001_pan_to_trend_upgrade_emitted_once`：

- 前缀 1 注入 PAN；
- 后续前缀持续返回同一 key 的 buy1；
- 断言事件序列恰为 PAN 一次、buy1 一次；
- 断言 buy1 事件数量为 1。

该测试直接验证事件生成器的多前缀去重，不单独模拟真实行情分析器；其断言与本 Finding 的状态机缺陷相对应。

### Disposition

**Fixed/Verified at `fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`。** 验证范围仅为 PAN→TREND 同 key 重复事件；不代表所有信号去重、回测交易策略均已审查。

## 4. BT-002 — multilevel profile positional argument

**Severity：P2**  
**Prior status：Confirmed at `4a031345`**  
**Current disposition：Fixed/Verified at `fd9b1d1`，限定为 D2 事件漏生成问题**

### Rule and execution path

`discover_multilevel_signals(bars_by_level, start_time, profile="standard", **_kw)` 的第三个位置参数是 profile。旧调用把 `warm`（Bar 列表）作为第三个位置参数，导致 profile 不等于 `standard` / `formal_only`，D2 formal-linkage 分支静默不执行。

### Code evidence

目标 SHA 的 `chanview/backtest.py::run_generic`：

- 函数签名新增末尾参数 `profile="standard"`，不改变此前参数的相对位置；
- multilevel 分支改为 `discover_multilevel_signals(bars_by_level, start, profile=profile)`；
- 不再把与发现阶段无关的 `warm` 列表传入 profile。

`discover_multilevel_signals` 的 D2 分支仍仅在 profile 为 `standard` 或 `formal_only` 时收集 formal rows；现在默认调用会正确进入该分支。

### Test evidence

新增 `test_cr020_bt002_multilevel_profile_reaches_d2`：

- stub `analyze_multi` 返回一个 formal 和一个非-formal D2 row；
- 验证 standard / formal_only 会生成 D2 事件，其他 profile 不生成；
- 再经 `run_generic(multilevel=True)` 调用，断言 D2 事件出现在返回的 `causal_events`。

`run_generic` 的生产路径随后把 `events` 传入 `causal_execute_events`。测试没有声称真实行情下已产生一笔实际成交；它验证的是原 Finding 所针对的 D2 事件生成与调用链传递。

### Disposition

**Fixed/Verified at `fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`。** 验证范围限于 profile 传递及 D2 formal event 进入 run_generic/executor 路径。

## 5. NEST-001 — D1 invalidation window

**Severity：P1**  
**Prior status：Coverage Gap / Needs Verification at `4a031345`**  
**Current disposition：Coverage Gap / Needs Verification，保持开放**

### New implementation

目标 SHA 的 `chanview/multilevel.py::_find_causal_signal_in_span` 在原有候选信号价格筛选后，新增：

1. 遍历已确认细级别段；
2. 要求该段时间跨度与父段时间跨度有交集；
3. 要求该段确认时刻不晚于候选信号确认时刻；
4. 对向上线段检查 `seg.high > parent_extreme_price`，对向下线段检查 `seg.low < parent_extreme_price`；
5. 遍历 `centers` 和 `higher_centers`，对候选段之前且时间上完整位于父跨度内、末段已确认的中枢返回否证。

### Added tests

- `test_cr020_nest001_unsignalled_new_extreme_invalidates`：无同侧信号的已确认细级别段突破父极值时否证；等号对照不否证；候选确认之后才确认的突破不回溯否证。
- `test_cr020_nest001_new_center_before_candidate_invalidates`：候选段之前、父跨度内已形成的新中枢否证候选。

这些测试覆盖了 CR-020 所要求的两类主要反例，但不足以关闭全部边界。

### Remaining gap A — partial overlap is treated as a window-contained segment

规范 §11.5 的新增文字要求检查“窗口内已确认细级别段”。代码却只排除完全位于父跨度之外的段：

```python
if st_t is None or en_t is None or en_t < start_time or st_t > end_time:
    continue
```

因此，只要细级别段与父跨度有交集，即使该段起点早于父跨度或终点晚于父跨度，仍会使用整个 `seg.high/seg.low` 判断是否突破父极值。

`Segment` 只保存整段的 `peak_price/trough_price`，没有记录该极值发生的具体时间。若一个跨边界段的极值发生在父跨度之外，当前实现仍可能把该跨度外的极值当作窗口内突破，错误排除候选。新增测试中的 segment 都完整落在父跨度内，没有覆盖该情况。

这至少是一个明确的边界覆盖缺口；在提供极值位置溯源或严格限定完整段时间范围前，不应把 NEST-001 标为已解决。

### Remaining gap B — center extension boundary

规范 §11.5 原有总则提到“新中枢/中枢扩展”否证；新增规则补充了新中枢/高级别中枢的时间窗口，但当前测试只覆盖一个普通 `Center`。实现使用 `c.seg_end >= cand_seg` 直接跳过候选段之后结束的 center/higher-center，再检查其确认时间。没有测试证明：当中心延伸或高级别中心的确认时间早于候选信号最终确认时，索引边界与确认时间的组合是否符合所选规则。

此处暂不把潜在反例提升为独立 Confirmed defect，因为新增工程规则对“候选段之前”的边界限定仍需用户/项目确认；但它足以说明 NEST-001 尚未达到可关闭标准。

### Rule governance

Opus 在本次提交中新增了 §11.5 的“否证时间窗”定义，并将其标为“CR-020 工程口径”。这是实现方提出并写入仓库的工程规则，不是原文引文，也没有在本轮证据中找到用户对该定义的明确批准。依 protocol §§1–3，不得仅凭实现方修改规范就把它提升为用户确认的项目裁决或原文规则。

### Disposition

**NEST-001 保持 Coverage Gap / Needs Verification。** 下一轮至少需要：
1. 明确跨越父跨度边界的细级别段，极值位置如何参与否证；
2. 为 center extension / higher center 增加在候选确认时刻前后分界的测试；
3. 由用户确认新增否证时间窗是否作为项目工程口径冻结；
4. 再在精确 SHA 上运行针对性和全量测试。

## 6. T+1 order expiry — Open Question

**Prior status：Open Question in CR-020**  
**Current disposition：Open Question，尚待用户确认**

Opus 在 `specs/chan108-v1.md` §11.6 增加：挂起订单仅在下一根执行 K 线尝试；卖出执行 K 线仍为买入当日则取消、不顺延；买入订单同样不跨越下一根 K 线保留。

目标 SHA 中两处 executor 的现有逻辑都在一次执行尝试后清空 pending。新增 `test_cr020_t1_same_day_sell_cancelled_not_deferred` 对 `causal_execute_events` 和 `causal_execute` 都测试了同日取消，并以次日新信号作为正常成交正向对照。该测试在精确 SHA 的全量 suite 中执行并通过。

因此可以确认：**当前实现行为与“CANCELLATION”提案一致**。但“取消而非延期”是订单生命周期工程决策，不是缠论原文结论；Opus 将其写入 §11.6 不等于用户已明确批准。除非用户确认，否则继续把该语义登记为 Open Question，不将其标记为已解决。

## 7. Exact-SHA Actions evidence

### Run identity

- Workflow：`ChanView Review Tests`
- Run ID：`52992698415`
- URL：https://github.com/Giiioat/ChanView/actions/runs/52992698415
- Event：`push`
- Head / requested commit：`fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`
- Status / conclusion：`completed / success`
- Test job ID：`164079046689`
- CR-006 job ID：`164079046211`

Reviewer 独立读取两个 job 的步骤与原始日志。两者均显示 checkout ref 为完整 SHA，随后打印 requested SHA 与 checked-out SHA 完全相同，SHA assertion 成功。

### Test job

实际执行：

```bash
python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py
# 33 passed in 0.42s

python -m pytest -q --junitxml=results-full.xml
# 72 passed in 2.50s
```

新增 CR-020 五项测试包含在 72 项全量 suite 中。CI 没有单独执行 `pytest -k cr020`；实现方报告的本地“5 passed”本轮未由 Reviewer 本地复现。JUnit artifact 已上传，但本轮没有下载并独立解析该 artifact，因此不报告 JUnit 内部计数。

### CR-006 reproduction job

实际执行：

```bash
python3 tests/reviews/assets/reproduce_cr006_impact.py
```

日志确认两份 pinned CSV 的 SHA-256 检查均为 true；sample600、daily、30m 的 BEFORE 与 AFTER 资产匹配；最终输出：

```
RESULT: MATCH
```

该结果只验证该脚本在该精确 SHA / Actions 环境中的固定数据复算，不扩展为其他 Finding 或理论正确性的证明。

### Local execution limitation

Reviewer 本地未运行 pytest。本轮通过 GitHub API 获取精确 commit 文件、diff、Actions run metadata、job steps 和原始日志完成独立核验；没有把 Opus 的本地测试报告冒充 Reviewer 执行结果。

## 8. Three-pass self-audit

### Pass A — Rule and scope

- 重新读取 protocol、baseline、index、chan108-v1 §11.5/§11.6、CR-020 报告和实现方回复。
- BT-001/BT-002 以既有代码契约和函数签名为依据。
- NEST-001 的新增窗口规则标记为实现方新增工程口径，没有冒充原文。
- T+1 的取消/顺延保持 Open Question，未把 Opus 裁决当作用户决定。

### Pass B — Code and execution

- 检查 `discover_causal_signals`、`run_generic`、`discover_multilevel_signals`、`_find_causal_signal_in_span`、两个 executor 及其新增测试。
- 核对测试断言本身，不以测试名称代替覆盖分析。
- 检查 exact-SHA checkout、SHA assertion、pytest 实际命令和日志结果。
- 未在 Reviewer 本地运行 pytest；未下载 JUnit artifact。

### Pass C — Consistency, falsifiability, and prior-conclusion audit

- BT-001/BT-002 有新代码和新测试，故按证据更新状态；未扩大到整个回测系统的正确性。
- NEST-001 的新增测试不能覆盖跨边界 segment 极值归属和中心延伸边界，故保持 Coverage Gap。
- T+1 的实现行为与 cancellation 提案一致，但工程决策批准权仍属于用户，故保持 Open Question。
- 没有修改 CR-001～CR-007 的既有状态，也没有把 CI 通过当作理论正确性证明。

## 9. Conclusion and next actions

本轮可关闭 BT-001、BT-002 的原始 Finding 范围。NEST-001 继续开放，T+1 继续等待用户确认。Review Index 将记录这些证据差异和状态，不修改旧 CR 报告。

下一步：
1. 实现方补充 NEST-001 的跨父跨度边界和 center-extension 测试；
2. 用户确认 §11.5 新增否证窗口是否冻结为工程规则；
3. 用户确认 T+1 同日卖单采用 CANCELLATION 还是 DEFER；
4. 后续代码提交到达后，在新 SHA 上独立复核。
