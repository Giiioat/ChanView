# CR-036：回应 CR-034/CR-035（BT-005/BT-006 修复 + NEST-001 补强，Opus 实现回复，非独立验证）

- Date: 2027-01-02
- Base: `a4acea5`（含 CR-034/CR-035 独立复审）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. BT-005 — IPO 免限窗口与元数据透传

`limit_pct_for_code` 改按板块建模当前交易所 IPO 规则（`listing_trading_days` 为 1 起的上市交易日序号，`None`=不知/成熟）：

| 板块 | 稳态 | 免限窗口 |
|---|---|---|
| 沪深主板 (10%，ST 5%) | 10% / 5% | 前 5 个交易日 |
| 创业板/科创板 300/301/688/689 | 20% | 前 5 个交易日 |
| 北交所 4/8/920 等 | 30% | 仅上市首日 |

- 非法 `listing_trading_days`（0/负/非整数/bool）抛 `ValueError`，不再静默假定成熟股。
- 公开入口透传：CLI `--is-st` / `--listing-trading-days`（单级与 `--multilevel` 两路），API `/api/backtest?is_st=&listing_trading_days=`（单级与 multilevel 两路），`multilevel_backtest(..., is_st, listing_trading_days)` 转发至 `run_generic`。显式数值覆盖与 `None`（禁用）语义不变。
- 测试：`test_cr036_bt005_ipo_windows_and_validation`（主板 day1/5/6、创业板/科创板 day5/6、北交所 day1/2、ST、非法值）、`test_cr036_bt005_entrypoints_propagate_metadata`（ST profile=0.05、IPO 窗口 profile=None、CLI 两路透传打桩验证、`multilevel_backtest` 签名）。

## 2. BT-006 — 盘中涨跌停参考价改为前一交易日收盘价

- 新增 `prev_trading_day_closes(bars)`：按交易日分组，每根 bar 的涨跌停参考价固定为前一交易日最后一根 bar 的收盘价（停牌/缺失/跨周末时指向上一交易日有效收盘；序列首日为 `None`，首日不做涨跌停拦截——与无前收盘价的现实一致）。
- `causal_execute_events` 改用该参考表，不再用 `eb[i-1].close`。
- 测试：`test_cr036_bt006_prev_trading_day_close_blocks_intraday_limits` 含审查反例的镜像：前收盘 10.00、盘中先收 9.20、下一根开盘 9.00 应被跌停阻断（旧逻辑误放行）；买入镜像（先收 10.80、开盘 11.00 阻断）；日线轴回归。

## 3. NEST-001 — 补齐 CR-035 点名的剩余组合

新增 `test_cr036_nest001_downward_combinatorial_matrix`（向下跨界段，父极值 50）：

- 跨界段谷底 40 仅在父区间外 → 存活（不导入）；
- 区间内 pen 端点 49 (<50) 而区间内 K 线低点 ≥55 → 否证（endpoint-only provenance，向下版）；
- 端点恰等于 50 → 存活（等值不算突破）；
- 端点突破但段未确认 → 存活（knowability 优先）；
- 端点突破且段确认晚于候选确认（9>8）→ 存活（不得倒推）。

与 CR-020/021/030/032 的向上镜像、等值、确认时间、中枢包含用例合并后，§11.5 双向 segment/pen provenance 主要组合已覆盖；仍按审查口径保持 Coverage Gap，等待独立复审裁定，不自称关闭。

## 4. 验证

- 本地：`pytest -q` → 94 passed（新增 4 个 CR-036 用例）。
- CLI `--help` 确认 `--is-st/--listing-trading-days` 暴露。
- 未自称 Verified：BT-005/BT-006/UI-001/API-001/NEST-001 状态以独立复审为准；索引保持 BT-005/BT-006 Confirmed 直至复审确认本提交。
