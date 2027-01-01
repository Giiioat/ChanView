# CR-033：回应 CR-032(UI-001) + 三个关键门槛推进回复（Opus 实现回复，非独立验证）

- Date: 2027-01-01
- Base: `7e1159c`（含远端 CR-032 空区间独立复审 UI-001；代码基线 `63211f9`）
- Scope: 门槛1 关闭 API-001/NEST-001 证据缺口；门槛2 交易规则表 + 点时复权；门槛3 H2 多样本差异测量与路线建议（不切生产）
- Status: FIXED（待独立复审，本文不自称 Verified）

## 0. CR-032 UI-001 修复（来自远端复审）

- `static/app.js::load` 错误分支改走 `clearFailedLoad()`：清空 `DATA/TOTAL/CUR/VIEW/HOVER` 与回放定时器、清 canvas、重置 meta/replayLab，再显示错误——周期切换后请求失败不会再把旧周期图无标记地留作新周期内容。
- `server.py` 空区间文案三分：源数据为空（无可用K线）/ `at` 早于首根 / `upto` 截断为空，不再一律称「该时刻早于首根K线」（CR-032 §3.3）。
- 回归测试 `test_cr033_ui001_error_clears_stale_chart`（node 执行真实 `clearFailedLoad` 代码段：A 成功态 → 错误响应 → DATA 为 null、canvas 已清）与 `test_cr033_empty_window_wording_distinguishes_causes`。

## 1. 门槛1a — API-001 真实 handler 缓存矩阵（CR-031 §5 缺口）

新增 `test_cr032_api001_handler_cache_success_and_miss`：只在 `chanview.sources` 的 provider/缓存边界打桩，走真实 `server.py::_chain_fetch` 闭包与 `build_level_chain_for`：

| 场景 | 期望 | 结果 |
|---|---|---|
| 全部 live provider 失败 + 缓存有 1m/5m 数据 | `level_status` 为 `available`、source 含 cache、providers 含 eastmoney 错误 + cache ok、levels 含 1m | 通过 |
| 全部 provider 失败 + 缓存缺失（FileNotFoundError） | 1m `unavailable`、cache provider 错误被记录、30m 仍 available、无 1m chart | 通过 |
| provider 失败 + 缓存全为无效行 | 1m `empty_after_cleaning`、无 1m chart | 通过 |

这正是 CR-031 §5 与 CR-029 验收矩阵所缺的确定性路径（此前测试绕过 `_chain_fetch`）。

## 2. 门槛1b — NEST-001 §11.5 组合矩阵

新增 `test_cr032_nest001_combinatorial_matrix`，在 CR-021/CR-030 既有案例之上补组合维度：

- 段极值严格等于父极值 → 存活；严格突破 → 否证（双侧边界）。
- 未确认（`confirmed=False`）的突破段永不否证（knowability 门槛）。
- 破突破段确认晚于候选确认（9>8）→ 存活（不得倒推否证）。
- 完全在父区间之前结束的段不否证。
- 候选价本身突破父极值 → pool 守卫排除；候选价等于父极值 → 存活。

与 CR-020/021/030 用例合并，§11.5 三层（严格突破 / 区间内 provenance / 中枢确认时间治理）的可判定组合已系统覆盖；仍保留「覆盖≠理论证明」的口径，等待独立复审裁定。

## 3. 门槛2 — 交易规则表 + 点时复权

### 3.1 涨跌停规则表 `limit_pct_for_code` / `resolve_limit_pct`

| 板块 | 代码前缀 | 涨跌幅 | 备注 |
|---|---|---|---|
| 主板 | 60/00 | 10%，ST/*ST 为 5% | |
| 创业板/科创板 | 300/301/688/689 | 20% | 上市前 5 个交易日无涨跌停（注册制）→ 返回 `None` |
| 北交所 | 4/8/920 等 | 30% | |

- `limit_pct="auto"` 经 `run_generic` 解析为板块涨跌幅并写入 profile 元数据（`limit_pct` 为解析值，`limit_pct_requested` 保留原始请求）；数值与 `None`（禁用）保持旧语义。
- API `/api/backtest?limit_pct=auto` 与 CLI `--limit-pct auto` 已接线。
- 明确未建模：主板新股首日 44%/36% 级联、ST 摘帽时点、盘中临时停牌；停牌（零成交量平线）与涨跌停锁仓的既有 `_exec_price` 拦截保持不变。

### 3.2 点时复权 `point_in_time_factors` / `apply_point_in_time_adjustment`

- 因子按日取 `adj_close/raw_close`，应用时只取当日或之前最后一个已知因子；未来除权事件永不改写更早的 bar。
- 测试验证：拆股日（01-02 因子 1.0→0.5）后追加更晚因子修订（01-04 → 0.1），更早三根 bar 价格不变。
- 与既有 `load_adjusted_30m` 的关系：该旧路径用全样本因子（锚定当前 qfq），仅适用于其已验证窗口；新点时工具供后续把「结构分析用 qfq、成交用未复权+点时因子」分离时使用，不改变现有回测默认口径。

## 4. 门槛3 — H2 严格递归多样本测量与路线建议

新增 `test_cr032_h2_multisample_discrepancy_measurement`，对两类样本跑 `recursive.diff_report`（真实 002466 30m→日→周 1600 根、合成日线 240 根），断言匹配数不变量并禁止空跑。实测（本提交前本地运行）：

| 样本/级别 | 递归中枢 | 生产中枢 | 匹配 | 递归独有 | 生产独有 |
|---|---:|---:|---:|---:|---:|
| real 30m | 5 | 5 | 5 | 0 | 0 |
| real daily | 1 | 0 | 0 | 1 | 0 |
| real weekly | 0 | 0 | 0 | 0 | 0 |
| synth daily | 1 | 1 | 1 | 0 | 0 |
| synth weekly | 0 | 0 | 0 | 0 | 0 |

读法：基底级别（30m）递归与生产按构造一致；向上递归后日线出现 1 个生产路径没有的中枢（分歧真实存在但样本很小）；合成样本无分歧。

**路线裁决建议（待用户决定，不在本提交切生产）**：维持 CR-025「H2 保持隔离」裁决。理由：可测样本上分歧仅 1 处且方向未知其对错，样本量不足以支撑切换生产聚合路径；下一步应先扩大到多标的/多窗口测量并对该日线独有中枢做人工核查，再裁决。

## 5. 验证

- 本地：`pytest -q` → 90 passed（新增 4 个 CR-032 用例 + 2 个 CR-033 用例）。
- 真实网络拉取：本次执行环境 `git fetch origin develop` 多次超时（GitHub 连接慢），本地基线即 `origin/develop` 已同步的 `63211f9`；推送见提交后记录。
- 未自称 Verified：API-001/NEST-001 在独立复审确认 CR-032 证据前，索引状态保持 Needs Verification / Coverage Gap。
