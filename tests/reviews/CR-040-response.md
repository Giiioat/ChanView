# CR-040：响应 CR-039（SCAN-001 handler 合同、NEST-001 生产段分支隔离、PERF-001 指标面）

- Date: 2027-01-02
- Base: `c7a9764`（含 CR-039 独立复审：BT-005 Fixed/Verified 限定范围）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. SCAN-001 — /api/scan handler 运行级合同

- 新增 `_validate_fresh_bars`：`fresh_bars` 必须为非负整数；bool、浮点、字符串、负值一律抛 `ValueError`，不静默 clamp。`fresh_bars=0` 表示仅最终 bar 确认的信号触发提醒。
- `scan_codes` 入口先校验，年龄比较改用已校验值；`/api/scan` 对非法 `count`/`fresh_bars` 返回 **400** 及明确错误（`invalid count/fresh_bars: ...`），不再落入笼统 500。
- 测试 `test_cr040_scan_handler_fresh_bars_contract`：真实 `H.do_GET` 验证默认阈值=3 回显、显式阈值=age 时 `signal_fresh/alert` 生效、`-1/abc/1.5` 三类非法输入均 400、函数层非法类型均抛错。

## 2. NEST-001 — 生产分析器段否证分支隔离证明

CR-039 §4 指出 CR-037 生产路径负控制可能在价格池阶段即被排除。本轮在真实夹具（`sz002466_30m_sinaraw.csv` 末 4500 根 30m 聚合日线）中找到可隔离案例并新增 `test_cr040_nest_production_segment_branch_isolation`：

- 父段：日线向下段 2024-11-13~2025-04-18，low=27.2、high=44.58（真实 `engine.analyze` 产出）。
- 价格池前置条件（真实极值下）：区间内 buy 侧候选最小价 33.77 ≥ 27.2，候选**通过**初始价格池筛选——排除发生在后段分支，而非池筛选。
- 候选：30m `pan_divergence_bottom` @33.77，chart 2025-04-01 15:00，confirm 2025-04-07 10:30，`seg_index=7`（与生产信号同一对象）。
- 隔离方法：在分析结果**副本**上清空 `centers/higher_centers`（该区间中枢分支也会否证），其余 segments/pens/signals 全部为真实引擎输出；放宽极值时候选存活、真实极值 27.2 时被否证、等值 24.44（区间内最深段低点）时存活（严格突破语义）。
- 溯源断言：存在已确认细段，确认时刻 ≤ 候选确认时刻，其区间内低点严格 < 27.2，最小值恰为 24.44。

边界说明：向上镜像、跨界段 pen-endpoint-only、中心延伸分支的生产路径触发仍未在本夹具中找到自然案例（对全部切片扫描仅此一例满足池前置+段分支），继续由 CR-037 的 24 格全因子矩阵覆盖；NEST-001 状态仍以独立复审裁定为准。

## 3. PERF-001 — 策略验收指标面（不宣称策略有效）

`compute_metrics` 扩展（executor 传入 `bars_held=len(exec_bars)`）：

- 往返统计：`buys/sells/open_position`、`total_pnl`（双边费用后）、`expectancy==avg_pnl`、`gross_profit/gross_loss/profit_factor`（无亏损时为 None）、`best_pnl/worst_pnl`。
- 持仓统计：由 trade 的 `exec_bar` 差值计算 `avg_holding_bars/exposure_bars/exposure_share`。
- 零闭合往返时 `expectancy/win_rate/profit_factor/best_pnl=None`（不以 0 冒充无样本期望），未平仓由 `open_position=True` 显式标记。

测试 `test_cr040_perf001_metrics_expectancy_exposure` 覆盖正期望往返、暴露份额与零样本语义。CR-038 基线（单标的单窗口一笔买入）保持不变；多标的/样本外/模拟盘验收仍按 PERF-001 开放项推进，不因指标面补齐而关闭。

## 4. 验证

- 本地：`pytest -q` → 103 passed（新增 3 个 CR-040 用例）。
- 状态：BT-005 已由 CR-039 标 Fixed/Verified（限定范围）；SCAN-001/NEST-001/PERF-001 为本轮 FIXED（待复审），不自称 Verified。索引已同步。
