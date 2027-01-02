# CR-043：其他股票测试数据盘点与扩充（PERF-001 标的池）

- Date: 2027-01-02
- Base: `f83ffa1`（CR-042 提交）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 1. 盘点结论

盘点前本地只有 2 只股票：`002466`、`600000`。通过项目自带免 Key 数据源
（腾讯/东方财富/新浪，`chanview/sources.py`）实测拉取，均可返回。

## 2. 新增并入仓的 tracked fixtures（`tests/reviews/assets/data/`）

| 文件 | 标的/板块 | 周期/复权 | 行数 | 区间 | 来源 |
|---|---|---|---|---|---|
| `sz300750_qfq.csv` | 宁德时代（创业板 20%） | daily qfq | 640 | 2024-05-17~2026-12-31 | tencent-qfq-daily |
| `sh688981_qfq.csv` | 中芯国际（科创板 20%） | daily qfq | 640 | 2024-05-09~2026-12-31 | tencent-qfq-daily |
| `sz000001_qfq.csv` | 平安银行（深主板 10%） | daily qfq | 640 | 2024-05-17~2026-12-31 | tencent-qfq-daily |
| `sz000001_30m_sinaraw.csv` | 平安银行 | 30m raw | 5000 | 2024-06-07~2026-12-31 | sina-raw-30m |
| `sh600519_qfq.csv` | 贵州茅台（沪主板） | daily qfq | 640 | 2024-05-17~2026-12-31 | tencent-qfq-daily |
| `sh601398_qfq.csv` | 工商银行（沪主板） | daily qfq | 640 | 2024-05-17~2026-12-31 | tencent-qfq-daily |
| `sz002594_qfq.csv` | 比亚迪（深主板） | daily qfq | 640 | 2024-05-17~2026-12-31 | tencent-qfq-daily |

取数日期 2027-01-02，`save_cache` 落盘后复制入仓，可离线复跑。
每份均经生产 `analyze()` 烟测（pens/segs/centers/signals 计数见本地运行记录）。

未采纳：ETF `510300` 30m 数据源返回空；`300750` 30m sina 拉取 SSL 失败（daily 已足够）。

## 3. PERF 验收格扩充与实测（14 格）

`tools/perf_validation.py` 默认格由 6 增至 14（新增 6 只日线格 + 平安银行 30m 格，
300750 两个 start）。首轮实跑：

- 14 格合计仅 9 笔闭合往返，全部来自原 002466/600000 30m 格；
- 新增日线格（300750×2、688981、000001 daily、600519、601398、002594）与 000001 30m 格均为 **0 笔闭合交易**；
- pooled expectancy 仍 ≈ −127,060，结论不变：insufficient — strategy validity NOT established。

意义：标的池已横跨创业板/科创板/沪深主板与银行/医药无关行业，但当前默认策略在日线周期上对新标的几乎不触发信号（见 §4），样本量问题未被新标的解决。

## 4. 信号稀疏性观察（供后续讨论，非本轮裁定）

日线 `analyze()` 对新标的的信号总数为 1~5，30m 000001 为 6；默认可执行买卖信号更少。
若后续要让 PERF-001 获得足够闭合往返，需讨论：信号集口径（`buy_kinds/sell_kinds` profile）、
周期选择（30m 触发较多）、或把验收定位为「信号事件研究」而非仅往返交易。
以上属策略口径决策，本轮只扩充数据与如实记录，不改默认信号集。

## 5. 验证

- `pytest -q -k cr042`：harness 汇总语义 + 新 fixture 存在性断言通过。
- `python tools/perf_validation.py`：14 格实测如 §3。
