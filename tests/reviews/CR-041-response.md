# CR-041：响应 CR-040（PERF-002 总暴露合同 + NEST 跨界仅笔端点生产案例）

- Date: 2027-01-02
- Base: `594acfd`（含 CR-040 独立复审：SCAN-001 Fixed/Verified；NEST downward segment 分支已确认）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. PERF-002 — 总暴露统计合同（P2 Confirmed 修复）

`compute_metrics` 暴露口径重定义并写入 docstring：

- `exposure_bars` = **总持仓暴露** = 已闭合往返持有 bar + 未平仓末仓持有 bar（entry `exec_bar` → 末根执行 bar 下标 `bars_held-1`），计数约定为 `exit-entry`；
- 新增分量字段 `closed_exposure_bars`、`open_exposure_bars`，三者可加总核对；
- `avg_holding_bars` 保持已闭合往返专用，不与总暴露混淆；
- 末根下标未知（未传 `bars_held`）或缺 `exec_bar` 时，开放暴露与总暴露为 `None`（不静默按 0 计），已闭合分量仍可读；无任何持仓且无闭合往返时总暴露为 `None`。

测试 `test_cr041_perf002_open_position_exposure_contract` 覆盖 CR-040 §5.2 要求的四类场景：仅开仓持有至结束（79 bars）、闭合+开放叠加（10+79=89）、零闭合但有开放仓位（9 bars 不丢失）、未知末 bar 时总暴露为 None 而闭合分量保留；CR-040 既有期望同步更新为新合同（89 / 0.89）。

## 2. NEST-001 — 跨界段仅笔端点突破（生产路径新增案例）

在已跟踪夹具的不同切片 `sz002466_30m_sinaraw.csv[250:2250]` 上找到并冻结第二个生产案例 `test_cr041_nest_production_straddling_penonly_case`：

- 父段与 CR-040 相同（日线向下，2024-11-13~2025-04-18，low=27.2），候选通过价格池（最小 buy 候选 31.5 ≥ 27.2）；
- 否证段为真实 30m 引擎段 #7：起点 2024-11-11（跨界，span 外），终点 2024-12-09，确认 2024-12-13 ≤ 候选确认 2025-03-10；
- 该段区间内 **K 线 low 最小 36.53（不突破）**，但区间内笔端点最小 **24.86 < 27.2**——仅 pen-endpoint provenance 构成突破，验证窗口内重算逻辑（整段 low 24.7 不被导入）；
- 等值阈值 24.86 时候选存活（严格突破语义复核）。

全量扫描记录：对已跟踪夹具多窗口与 sample/随机合成数据分类搜索，本类（池通过+段分支否证）命中主要集中于上述父段的两个切片形态；向上镜像与 center/higher-center 延伸的生产自然案例仍未找到，继续开放并由 CR-037 矩阵覆盖。NEST-001 状态以独立复审裁定为准。

## 3. 验证

- 本地：`pytest -q` → 105 passed（新增 2 个 CR-041 用例，更新 1 处 CR-040 期望）。
- SCAN-001 已由 CR-040 标 Fixed/Verified，本轮未改动。PERF-001 多标的/样本外验收仍开放。
