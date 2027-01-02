# CR-037：BT-005 API 端到端回显、H2 精确冻结、NEST-001 全因子矩阵（Opus 实现回复，非独立验证）

- Date: 2027-01-02
- Base: `3cffe0c`（BT-005/BT-006 修复提交）
- Note: 基线含 CR-036 独立复审（BT-006 Fixed/Verified; BT-005 Needs Verification 仅剩 API 运行级证据+unknown-age 提示; NEST-001 需生产路径集成测试）。本回复逐项补齐三项残余证据。

## 1. BT-005 API 端到端证据补全（CR-034 §7/CR-035 §4 传播要求）

CR-036 已接线 CLI/API/multilevel 的 `is_st`/`listing_trading_days`，但测试只覆盖函数层与 CLI。本轮补真实 handler 端到端：

- `run_generic` profile 元数据新增 `is_st`、`listing_trading_days` 回显字段；
- `/api/backtest` 响应 summary 白名单新增 `profile`，调用方能从 HTTP 响应直接确认解析后的涨跌幅与元数据，而不必信任请求已被接受；
- `listing_trading_days=None` 且 `limit_pct=auto` 时 profile 新增 `listing_age_assumption=unknown_assumed_mature`，避免未知日龄被误读为已确认成熟（CR-036 §3）；
- 测试 `test_cr037_api_backtest_metadata_e2e_single_and_multilevel`：真实 handler 解析 query → 单级与 multilevel 两路均透传至回测入口且 `profile` 回显一致；`listing_trading_days=0` 经真实解析器返回 500 + 明确错误（非法上市日龄不静默按成熟股处理）。

## 2. H2 精确差异冻结（CR-034 §8）

新增 `test_cr037_h2_exact_discrepancy_freeze`：把 CR-033 记录的实测计数冻结为精确断言（此前只有不变量断言），任一递归/生产计数漂移都会使测试失败：

| 样本/级别 | 递归 | 生产 | 匹配 | 递归独有 | 生产独有 |
|---|---:|---:|---:|---:|---:|
| real(1600) 30m | 5 | 5 | 5 | 0 | 0 |
| real-1600 daily | 1 | 0 | 0 | 1 | 0 |
| real weekly | 0 | 0 | 0 | 0 | 0 |
| synth daily | 1 | 1 | 1 | 0 | 0 |

（完整字段含 higher/units/segments，见测试。）H2 仍按 CR-025 隔离，不切生产；冻结计数仅作回归基线，不代表算法裁决。

## 3. NEST-001 全因子双向矩阵（CR-035 §6）

新增 `test_cr037_nest001_full_bidirectional_factorial`：provenance {区间内 bar 极值、pen 端点-only、仅区间外极值、等值} × knowability {确认≤候选、未确认、确认晚于候选} × direction {up,down} 共 24 格，期望矩阵统一断言（仅 `ok` 且 provenance 为真实区间内突破时否证，其余存活）。至此 §11.5 的 segment/pen provenance × 确认时间 × 双向组合已穷举覆盖；仍保持 Coverage Gap 口径，等待独立复审裁定关闭。

## 4. 验证

- 本地：`pytest -q` → 98 passed（新增 4 个 CR-037 用例）。
- 状态：BT-005/BT-006 维持 FIXED（待独立复审）；NEST-001 保持开放。索引已同步。
