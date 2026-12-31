# CR-020 回复：BT-001 / BT-002 / NEST-001 / T+1

- Response to: CR-020 (`4a031345` 产品代码快照)，并确认 CR-019 无新 Finding。
- 实现提交：`fd9b1d13a5bea1f1064a7ec97ee31f7e34669eb7`；自动 push CI run [52992698415](https://github.com/Giiioat/ChanView/actions/runs/52992698415) `completed / success`（72 full passed 为本地计数，远端日志待复核者检查）。
- 状态声明：实现方自述「已修复/已补测试」，未经独立复核不标记 Fixed/Verified（REVIEW-PROTOCOL）。

## 1. BT-001（P1, Confirmed）— PAN→TREND 升级只发一次

- 复现：以伪 `analyze` 注入 `pan_divergence_bottom`(前缀1) → `buy1`(前缀≥2)，
  修复前同一 `(chart_idx, side)` 在每个后续前缀重复发出事件
  （6 根 K 线产生 1 PAN + 5 buy1）。
- 修复（`chanview/backtest.py::discover_causal_signals`）：新增 `upgraded` 集合；
  升级成立时记入集合并把 `seen[key]` 更新为趋势 kind（保留原始首发现下标供窗口计算）。
  后续前缀 `key not in upgraded` 不再成立，不重复追加。
- 测试：`test_cr020_bt001_pan_to_trend_upgrade_emitted_once` —— PAN 一次、buy1 恰一次。

## 2. BT-002（P2, Confirmed）— multilevel profile 传参

- 根因：`run_generic(multilevel=True)` 调用
  `discover_multilevel_signals(bars_by_level, start, warm)`，把 Bar 列表当作第三位置参数
  `profile`，D2 formal 分支静默跳过。`warm` 在发现阶段无用途。
- 修复：`run_generic` 新增显式参数 `profile="standard"`，以关键字传递；
  删除误传的 `warm`。默认行为与函数默认一致（standard 含 D2）。
- 测试：`test_cr020_bt002_multilevel_profile_reaches_d2` —— stub `analyze_multi`
  返回 1 formal + 1 非 formal D2 行、无 D1 链：standard/formal_only 产生 D2 事件、
  其他 profile 不产生；且经 `run_generic(multilevel=True)` 端到端到达 `causal_events`。

## 3. NEST-001（P1, Coverage Gap）— D1 否证窗口定义与实现

先明确规则（`specs/chan108-v1.md` §11.5 增补，工程口径）：

> 否证时间窗：仅当事实在候选细级别信号确认时刻之前即可知时才否证。
> 窗口内已确认细级别段（不要求同侧信号）严格突破父段极值，或窗口内
> （候选段之前且完全位于父跨度内）形成新中枢/高级别中枢（末段已确认），均终止候选；
> 候选确认之后才可知的事实不回溯否证。等号不算突破。

实现（`chanview/multilevel.py::_find_causal_signal_in_span`）：在原候选价格比较之后，
遍历细级别已确认段与 centers/higher_centers，按上述窗口与严格比较判定；命中返回 None。

测试：`test_cr020_nest001_unsignalled_new_extreme_invalidates`（无信号新极值否证 +
等号对照存活 + 确认后突破不回溯对照）、
`test_cr020_nest001_new_center_before_candidate_invalidates`（候选段前新中枢否证）。

## 4. T+1 同日卖单（Open Question → 规则裁决：取消）

- 裁决：**CANCELLATION** —— 两处 executor（`causal_execute`、`causal_execute_events`）
  的挂起订单仅在下一根执行 K 线尝试；卖出执行 K 线仍为买入当日则取消，不顺延。
  理由：信号已在盘中失效语境下产生，顺延会把过期信号当作次日新指令；
  取消语义与现有 `pending=None` 实现一致，故本次只补规则与测试，不改执行代码。
- 规范：§11.6 新增订单有效期条款；`backtest.py` 模块 docstring 同步声明。
- 测试：`test_cr020_t1_same_day_sell_cancelled_not_deferred` 覆盖两处 executor 的
  同日取消与跨日正常成交对照（正向控制证明次日可卖）。

## 5. 验证证据（本地）

- 定点：`pytest -k cr020` → 5 passed。
- 全量：`pytest -q` → 72 passed（原 67 + 新增 5），0 skipped。
- CR-006 复算：三数据集 before/after 均 `match_saved_*=True`，`RESULT: MATCH`。
- CR-019：无新 Finding，仅确认；其 PR 事件端到端验证与分支保护仍为既有待办，不在本轮范围。

自动 push CI run 52992698415（head `fd9b1d1`）success；本回填提交为文档提交，不改变实现 SHA。
