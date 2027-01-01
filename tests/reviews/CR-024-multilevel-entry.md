# CR-024：多级别回测入口（骨干轴执行）

- Date: 2027-01-01
- Decision maker: 用户（项目负责人），经对话确认
- Scope: `chanview/backtest.py`、`chanview/cli.py`、`chanview/server.py`、`specs/chan108-v1.md` §11.7

## 裁决

用户选择「开放入口：骨干轴（30m）下一根开盘成交」：

- CLI：`backtest --multilevel [--profile standard|formal_only|other]`
- API：`/api/backtest?multilevel=1&profile=...`
- 级别链复用 `build_level_chain_for`（单一骨干序列聚合粗级别、细级别定位级）。
- 执行轴为骨干轴（30m 优先，其次 5m、daily），与
  `discover_multilevel_signals` 的 discovery 锚点一致；不使用最细级别轴成交。
- 未带 `--multilevel`/`multilevel=1` 时保持原单级别行为。

## 实现

- 新增 `backtest.multilevel_backtest()` 统一助手：注入式 `bars_by_level`/
  `chain_fn`，默认走 `build_level_chain_for`，内部调用
  `run_generic(multilevel=True, bars=backbone, exec_bars=backbone)`。
- `run_generic` 输出增补 `multilevel_profile`（含 `profile` 子键）。
- CLI 与 `/api/backtest` 在多级别模式返回
  `execution_axis/backbone/level_sources/levels` 元数据。

## 测试

- 新增 `test_cr024_multilevel_backtest_backbone_axis_and_entrypoints`：
  骨干轴成交、`--multilevel` 标志存在、API 处理器多级别路由。
- 本地全量：75 passed（`chanview` conda 环境 pytest）。

## 状态边界

- 实现 pending independent review，不自标 Verified。
