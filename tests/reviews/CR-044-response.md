# CR-044：修复 PERF-003/004（整合 CR-043 其他股票数据 + rebase 冲突）

- Date: 2027-01-02
- Base: `c4506fa`（含 CR-043 独立复审：PERF-002 Fixed/Verified；NEST-001/PERF-001 保持开放；新确认 PERF-003、PERF-004）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. PERF-003 — 重叠窗口 pooled 重复计数

`tools/perf_validation.py` 新增稳定交易身份去重：

- 每格由生产 `run_generic` 交易列表配对出往返（单仓位 BUY→SELL，pnl 与 `compute_metrics` 同公式）；
- 往返身份键 = (code, period, buy time/exec_bar, buy signal/signal_bar/confirm_bar, sell time/exec_bar, sell signal/signal_bar/confirm_bar)；同一 fixture 上重叠窗口执行的同一笔往返键相同；
- `summarize`  headline 改为唯一往返数/唯一总 pnl/唯一 pooled expectancy；每格求和保留在 `window_observations` 并单独标注；无 `round_trips` 的旧 stub dict 回落旧求和且 `unique_pooled_available=False`；
- 回归测试 `test_cr044_perf003_overlapping_cells_deduped_pooling`：相同往返两格只计 1 次（duplicates_removed=1），不同卖出时间计 2 次，legacy dict 标记不可用。

14 格实测（去重后）：window observations 9 笔/−1,143,539，**unique 6 笔/−585,223，pooled expectancy ≈ −97,537，duplicates_removed=3**。此前 CR-042/043 的 pooled −127,060 为窗口重叠口径，已 superseded。结论不变：insufficient — strategy validity NOT established；PERF-001 继续开放。

## 2. PERF-004 — exposure_share 分母含 warmup

统一为活跃窗口分母：

- `compute_metrics(..., active_bars=None)` 新增参数；`exposure_share = total / active_bars`，缺省回落 `bars_held`（兼容直接调用方）；
- 新增显式命名字段 `exposure_share_full_history`（分母全历史）、`active_bars`、`full_history_bars`；
- `causal_execute_events` 传 `active_bars=len(eb)-start_i`，`bars_held=len(eb)` 人仍锚定绝对 exec_bar 坐标计算开放仓位暴露（PERF-002 合同不变）；
- 回归测试 `test_cr044_perf004_exposure_share_active_window_denominator`：CR-043 例子（100 bars、active 50、暴露 39 → 0.78 vs 全历史 0.39），以及执行器层同活跃窗口不同 warmup（50/200）下 `exposure_share`/`exposure_bars` 不变。

## 3. 其他股票数据（CR-043 用户问题并入）

盘点发现本地原仅 002466、600000 两只。用项目免 Key 数据源实测拉取并入仓 7 份 fixture（覆盖创业板 300750、科创板 688981、深市 000001 日线+30m、沪市 600519/601398、002594；见 CR-043-response §2 溯源表），perf 格 6→14。新增日线格及 000001 30m 格均为零闭合交易，去重后总闭合仍仅 6 笔唯一往返，均来自 002466/600000 30m 格。

## 4. 未关闭项

- NEST-001：CR-043 确认四种 segment 生产案例齐备，仅剩 center/higher-center 延伸分支生产路径案例，本轮未做。
- PERF-001：非重叠 OOS、足够唯一闭合往返、滑点敏感性与前向证据仍缺；当前唯一期望为负。

## 5. 验证

- 本地：`pytest -q` → 110 passed（新增 2 个 CR-044 用例）。
- `python tools/perf_validation.py` → 14 格，unique 6 笔/pooled ≈ −97,537/duplicates_removed=3（见 §1）。
