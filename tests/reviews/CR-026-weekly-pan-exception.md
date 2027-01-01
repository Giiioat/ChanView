# CR-026：周线盘整背驰例外配置化（opt-in，默认关闭）

- Date: 2027-01-01
- Decision maker: 用户（项目负责人），经对话确认
- Scope: `chanview/backtest.py`、`chanview/cli.py`、`chanview/server.py`、`specs/chan108-v1.md` §10.3

## 裁决

用户选择「先定周线盘整背驰例外配置化」：

- 新增显式配置 `weekly_pan_bottom_as_buy`（默认 `False`）。
- 仅当开启且信号级别为 `weekly` 时，`pan_divergence_bottom` 分类为 `buy`；
  其余级别与默认行为不变（退出/等待 `wait`）。

## 实现

- 谓词 `_pan_bottom_is_buy(level, flag)`：`flag and level == "weekly"`。
- 单级别：`discover_causal_signals(..., weekly_pan_bottom_as_buy, level)` 分类。
- 多级别 D2：`discover_multilevel_signals` 仅在谓词成立时纳入周线盘整底背驰为买入事件；
  D1 causal_nesting 路径未改动。
- 执行器防御：`causal_execute_events` 中 `kind in PAN_BOTTOM and cat=="buy"` 不再被当作退出卖出。
- 透传：`run_generic` / `multilevel_backtest` 参数与输出字段
  `weekly_pan_bottom_as_buy`（含 `profile` 子键）；CLI `--weekly-pan-bottom-as-buy`；
  API `/api/backtest?weekly_pan_bottom_as_buy=1`。

## 测试

- 新增 `test_cr026_weekly_pan_bottom_as_buy_opt_in`：谓词门控、单级别分类、
  执行器买入/不买入对照、多级别 D2 纳入对照、`run_generic` 元数据。
- 本地全量：77 passed（`chanview` conda 环境 pytest）。

## 状态边界

- 实现 pending independent review，不自标 Verified。
