# CR-038：扫描新鲜度窗口 + 真实夹具多级别回测基线（Opus 实现回复，非独立验证）

- Date: 2027-01-02
- Base: `adca530`（CR-037 提交；本轮拉取远端无 CR-038 新复审，朝最终目标推进功能闭环）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. 背景：朝最终目标的差距

`REVIEW-INDEX` 中仍开放待复审项为 BT-005（CR-037 已补证据）与 NEST-001（CR-037 已补矩阵+生产路径）。README「已知局限」列明：扫描仅为即时查询、无提醒闭环；真实验证范围有限。本轮关掉两个可离线验证的工程缺口：

1. 扫描告警无新鲜度：旧信号每次扫描都重复提醒（`alert` 恒为最新信号类型，与信号确认时间无关）。
2. 真实多级别回测无入库回归基线：已有的 5000 根真实 30m 夹具只用于结构/H2 测量，未冻结端到端回测结果，执行链漂移不会被测试捕获。

## 2. 扫描新鲜度窗口（`chanview/server.py`、`chanview/multilevel.py`）

- `level_posture().last_signal` 新增 `chart_idx/confirm_idx/chart_time/confirm_time/bars_since_confirm`（确认时刻距序列末尾的 bar 数），供调用方判断信号新鲜度。
- `scan_codes(..., fresh_bars=3)`：仅当最新信号在序列末尾 `fresh_bars` 根 bar 内确认时才置 `alert`；否则 `alert=None`，但保留 `alert_if_fresh`（信号-kind 映射的告警类型）、`signal_fresh`、`signal_age_bars` 供全量视图使用。
- `/api/scan?fresh_bars=N` 透传并在响应中回显 `fresh_bars`。
- 语义不变：扫描仍只读、永不交易；盘整背驰仍映射为 `pan_divergence_wait`（退出/等待，非买点，见 spec §10.3）。

## 3. 真实夹具多级别回测基线（`tests/test_v2.py`）

`test_cr038_tracked_fixture_multilevel_backtest_baseline`：读取入库真实夹具 `tests/reviews/assets/data/sz002466_30m_sinaraw.csv`（5000 根），取末 3500 根（2025-03-14~2026-12-29），`start=2025-12-01`，聚合 daily/weekly 后跑 `multilevel_backtest(profile="standard")`，冻结精确结果：

- `execution_axis/backbone=30m`，`bars_total_warm=3500`；
- `return=-0.5022878445`，`open_shares=16200`，`blocked_count=0`；
- 唯一成交：`BUY buy3 2026-06-24 10:30:00 @61.69 ×16200`（D2 正式联立）；
- `causal_events=10`，每条满足 `discovery_time >= chart_time`（无未来函数不变量）。

任一发现/执行链改动导致成交、价格、数量或收益漂移，测试即失败；预期结果变化需要显式更新基线并说明原因。

对照：同切片单级别 `run_generic`（30m）有 8 笔成交且 `prefix_audit` 全 True（见 CR-038 实现探查记录，非冻结断言，避免把单级别路径的偶然成交固化为标准）。

## 4. 验证

- 本地：`pytest -q` → 100 passed（新增 2 个 CR-038 用例）。
- 状态：BT-005/NEST-001 维持待独立复审；CR-038 为新增功能闭环，不自称 Verified，等待复审裁定。
