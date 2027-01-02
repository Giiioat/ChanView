# CR-042：推进剩余开放项（NEST 向上镜像生产案例 + PERF 多标的验收工具）

- Date: 2027-01-02
- Base: `1b14280`（CR-041 提交）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. NEST-001 — 向上镜像生产路径案例（CR-040 §4.3 剩余项）

方法：对已跟踪真实 30m K 线做价格反射 `p' = 100 - p`（open/close 互换、high/low 互换），再经生产 `aggregate_bars` + `analyze` 生成日线父段与 30m 细级别。这是真实行情数值经生产路径产生的案例，不是手造 Analysis 对象；原向下案例（CR-040/CR-041）未被改动，镜像方向独立复核严格突破与等值存活语义。

新增两个冻结测试：

- `test_cr042_nest_production_upward_mirror_inside_case`（切片 `[500:2500]`）：向上父段 2024-11-13~2025-04-18，high=72.8（=100−27.2）、low=55.42；候选 `pan_divergence_top` @66.23 通过价格池（≤72.8），chart 2025-04-01 15:00、confirm 2025-04-07 10:30；真实阈值否证、等值 75.56 存活。否证段 #0（down，2024-12-09 起，confirm 2024-12-23 ≤ 候选确认）：区间内 bar high 最大 65.39（不破），区间内笔端点最大 75.56 > 72.8。
- `test_cr042_nest_production_upward_mirror_straddling_penonly_case`（切片 `[250:2250]`）：同父段；候选 @68.5，confirm 2025-03-10 14:00；真实阈值否证、等值 75.14 存活。否证段 #7 跨界（起点 2024-11-11 15:00 < 父跨度起点），区间内 bar high 最大 63.47（不破），笔端点 75.14 突破。

覆盖状态（待独立复审裁定）：向下 inside、向下跨界 pen-only、向上 inside、向上跨界 pen-only 四个生产案例齐备；center/higher-center 延伸分支的生产路径自然案例仍未找到（CR-037 的 24 格因子矩阵覆盖逻辑面），NEST-001 因此仍保持开放。

## 2. PERF-001 — 多标的验收工具与首轮实测（证据不足，不宣称有效）

新增 `tools/perf_validation.py`：对跟踪夹具运行生产 `run_generic`，输出每格闭合往返数、expectancy、回撤、暴露（PERF-002 合同）、收益 vs 买入持有基准、blocked 数，并汇总 pooled expectancy（零闭合为 None）与结论语。同一标的不同 start 为同历史窗口切片，不是独立样本；工具记录 start 与滑点，样本外纪律由调用方选择调参后窗口保证。

第二标的 fixtures：`sh600000_qfq.csv`（641 根日线，2024-05-15~2026-12-30）与 `sh600000_30m_qfq.csv`（5000 根，2024-06-05 起）由本地缓存复制进 `tests/reviews/assets/data/` 并入仓，使验收可在 CI/复审环境复跑。

首轮实测（slippage=0，6 格）：

| code | period | start | trades | closed | return% | bench% | expectancy |
|---|---|---|---|---|---|---|---|
| 002466 | 30m | 2024-12-09 | 8 | 4 | -36.15 | -18.16 | -90,385 |
| 002466 | 30m | 2025-12-18 | 8 | 4 | -47.12 | -42.03 | -117,802 |
| 600000 | 30m | 2025-09-15 | 2 | 1 | -31.08 | -13.41 | -310,789 |
| 600000 | 30m | 2026-07-01 | 0 | 0 | 0.00 | 36.95 | None |
| 002466 | daily | 2025-03-12 | 0 | 0 | 0.00 | -4.92 | None |
| 600000 | daily | 2025-03-12 | 0 | 0 | 0.00 | 26.48 | None |

合计 9 笔闭合往返，pooled expectancy ≈ -127,060；日线周期两标的零信号。结论按工具语义为 **insufficient closed round trips — strategy validity NOT established**：负期望且样本过小，PERF-001 继续开放，后续需更多只数/阶段、滑点敏感性与前向模拟盘证据。工具与测试已就位（`test_cr042_perf001_validation_harness_summary_and_cells` 覆盖汇总语义与跟踪 fixture 存在性，真实格由工具本地运行）。

## 3. 验证

- 本地：`pytest -q` → 108 passed（新增 3 个 CR-042 用例）。
- `python tools/perf_validation.py` → 6 格实测如上，输出 `results/perf_validation.json`（results/ 为 gitignore 目录，结果数值已转录本文）。

## 4. 回答“为何还有开放项”

- NEST-001 是证据完备性问题：复审要求每个分支都有生产路径案例，缺口逐项补齐即逐项关闭，不涉及规则争议。
- PERF-001 是策略验收问题：只能由样本外多标的实测数据关闭；当前数据反而 shows 负期望，强行关闭即虚假通过。
