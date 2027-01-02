# ChanView 独立跟进审查（CR-040）

- Review ID：CR-040
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：a8780953c7c63b0b078b695f65a9cd737e662b89
- Code-under-review：a8780953c7c63b0b078b695f65a9cd737e662b89
- Review-artifact HEAD at review start：a8780953c7c63b0b078b695f65a9cd737e662b89
- Review type：CR-039 follow-up / independent review of CR-040 response
- Reviewer product/source/test/spec/config changes：none

## 1. Scope and conclusion

本轮独立审查 CR-040 产品提交，重点核对：
- SCAN-001：`/api/scan` 对 `fresh_bars` 的 handler 合同；
- NEST-001：真实分析器对象是否确实触发 §11.5 已确认细段否证分支；
- PERF-001：新回测统计指标的计算语义及最终策略验收缺口。

结论：
1. **SCAN-001：Fixed/Verified（限定范围）**。真实 `H.do_GET` handler 测试覆盖默认/显式阈值、响应回显、fresh alert 以及负数/非整数输入返回 400。函数入口另有非法类型测试。没有发现本轮改动导致的 handler 合同缺陷；这不代表扫描数据源或信号理论正确性已验收。
2. **NEST-001：Coverage Gap / Needs Verification，保持开放，但证据显著增强**。CR-040 用真实跟踪夹具和生产 `analyze()` 产出的 segments/pens/signals，构造了候选通过初始价格池、随后被确认细段严格突破否证的向下案例，并验证等值不否证。分支隔离逻辑成立；仍缺向上方向的生产路径镜像、跨界 pen-endpoint-only 生产案例，以及 center/higher-center 延伸的生产触发边界，不能关闭整个 Finding。
3. **PERF-001：Coverage Gap 保持开放**。新增指标提高了回测结果可解释性，但单标的单窗口基线并未变成多标的、样本外或前向策略验收。
4. **新增 PERF-002 P2 Confirmed**：`compute_metrics` 的 `exposure_bars/exposure_share` 只累计已闭合 BUY→SELL 往返；最后仍持有的 open position 不计入总暴露。字段没有标注为“closed-trade exposure”，因此会低估组合实际持仓暴露。要求实现方明确指标合同，并增加开放仓位计入总暴露的回归测试。

## 2. Repository reconstruction and scope

- 从 GitHub branch API 重新解析 `develop` HEAD，确认 SHA 为 `a8780953c7c63b0b078b695f65a9cd737e662b89`。
- Compare `f66ba50689e8f262ca3f8a712ddc09f45cd37071...a8780953c7c63b0b078b695f65a9cd737e662b89`：3 commits ahead；变更文件为 `chanview/backtest.py`、`chanview/server.py`、`tests/test_v2.py` 及 CR-039/CR-040 review docs、index。产品行为变化集中在前述两个模块和测试文件；review docs 单独识别，不计作产品功能。
- 重读 `REVIEW-PROTOCOL.md`、`REVIEW-BASELINE.md`、`REVIEW-INDEX.md`、CR-039 报告、CR-040 response，以及精确 SHA 的 `specs/chan108-v1.md` §11.5。
- 代码审查绑定到上述精确 SHA。未修改产品源码、测试、规格或配置。
- 本轮未运行 Reviewer-local pytest。

## 3. SCAN-001 — /api/scan handler contract

### 3.1 Contract and code path

本项属于 API 输入校验/工程合同，不是缠论理论判断。

精确 SHA 的 `chanview/server.py`：
- `_validate_fresh_bars` 只接受非负 int，明确拒绝 bool、float、string、负数；
- `scan_codes` 在处理代码列表前调用 validator；
- `H.do_GET` 的 `/api/scan` 分支将 query 参数转为 int，再验证 `fresh_bars`；解析异常返回 HTTP 400 和明确错误；
- 正常路径把阈值传入 `scan_codes`，响应回显 `fresh_bars`。

### 3.2 Test assertions inspected

`test_cr040_scan_handler_fresh_bars_contract` 使用真实 `H.do_GET`：
- 默认请求断言 HTTP 200、`fresh_bars == 3` 和 signal age；
- 显式阈值设为该信号 age，断言 `signal_fresh is True` 且 `alert == alert_if_fresh`；
- `fresh_bars=-1`、`abc`、`1.5` 均断言 HTTP 400；
- 函数入口对 -1、1.5、"3"、True、None 断言抛出 ValueError。

测试将 `_bars_for` 替换为确定性 sample bars，因此覆盖的是 handler 参数解析、传递和响应合同，不覆盖真实行情 provider、缓存新鲜度或完整市场信号的真实性。

### 3.3 Disposition

**SCAN-001 Fixed/Verified（限定范围）**。

Evidence delta：CR-039 时 handler 只有静态追踪；CR-040 新增真实 handler 调用和明确的合法/非法输入断言。没有将该结论扩张为实时扫描系统端到端验收。

## 4. NEST-001 — production segment-break branch isolation

### 4.1 Governing rule

按 `specs/chan108-v1.md` §11.5（用户冻结的项目规则）：
- 只有候选细级别信号确认时刻之前已可知的事实，才可否证候选；
- 窗口内已确认细级别段严格突破父段极值时否证；
- 等值不算突破；
- 跨界段不能导入父跨度外极值，窗口内极值需按窗口内 K 线与笔端点重算；
- center/higher-center 另按全部构成段位于父跨度内、末段确认时间判断。

以上是冻结的项目合同；本报告不将其描述为原文逐字定理。

### 4.2 Production-path evidence

`test_cr040_nest_production_segment_branch_isolation`：
- 读取 tracked fixture `tests/reviews/assets/data/sz002466_30m_sinaraw.csv` 末 4500 根 30m bars；
- 用生产 `aggregate_bars` 生成日线，并用生产 `analyze()` 分析日线与 30m；
- 父段为真实日线向下段，跨度 2024-11-13 至 2025-04-18，low=27.2、high=44.58；
- 真实区间 buy-side 候选最小价为 33.77，满足 33.77 >= 27.2，因此候选通过初始价格池筛选；
- 候选是生产信号对象 `pan_divergence_bottom`，chart time 2025-04-01 15:00，confirm time 2025-04-07 10:30；
- 测试在 Analysis 浅副本中清空 centers/higher_centers，其余真实 segments/pens/signals 保留，以隔离 segment 分支；
- 将 parent extreme 放宽到 2.72 时候选存活；使用真实父段 low=27.2 时函数返回 None；将阈值设为 24.44（段分支窗口内 breaker low）时候选存活，符合严格不等式；
- 测试还独立检查至少一个 confirmed segment 的 confirm time 不晚于候选 confirm time，且其 in-span low 严格低于 27.2，最小值为 24.44。

由于候选已通过初始价格池，center/higher-center 被清空，而真实函数在 segment loop 后没有其他可导致该返回值的分支，这组控制足以把本例的否证归因到生产 segment-break 分支。CR-039 对 CR-037 旧 negative control 的疑虑在这个具体向下案例中已解决。

### 4.3 Remaining coverage

仍未覆盖：
- 向上方向的生产分析器镜像；
- 跨界段仅由窗口内 pen endpoint（而非窗口内标准 K 线极值）构成突破的生产自然案例；
- center/higher-center 延伸分支在生产分析器对象上的独立触发与负控制。

CR-037 24 格 helper factorial 是有价值的逻辑矩阵，但不等于上述每一种结构都由真实 K 线经生产分析器生成。

### 4.4 Disposition

**NEST-001 保持 Coverage Gap / Needs Verification**，但记录 evidence delta：新增一个通过价格池且明确触发 segment-break 分支的真实生产路径向下案例。下一步只需针对剩余边界补证，不应重复已经证明的向下段案例。

## 5. PERF-001 / PERF-002 — backtest metrics

### 5.1 PERF-001 remains open

CR-040 新增 expectancy、profit factor、盈亏分布、open_position 和 holding/exposure 字段，改善了回测输出；零闭合往返时 expectancy/win_rate 等返回 None，避免将无样本误报为零期望。

但现有 CR-038 基线仍然是单标的、单窗口且只有一笔买入、没有闭合卖出。新增统计字段并未提供多标的、多市场阶段、样本外、成本敏感性、基准比较或模拟盘前向证据。

**PERF-001 继续为 P1 Coverage Gap**。后续必须建立独立于开发/调参样本的 OOS 数据集，覆盖多标的和不同市场阶段，并记录闭合交易数、期望、回撤、暴露、持有时间、费用滑点、T+1、停牌/涨跌停/缺失数据及 benchmark；在模拟盘前向验证前不宣称策略有效。

### 5.2 PERF-002 — open-position exposure omitted

代码路径：
- `compute_metrics` 在遇到 BUY 时设置 `entry`；
- 只有遇到 SELL 且 entry 非空时，才将 `exec_bar` 差加入 `hold_bars`；
- 返回的 `exposure_bars` 是 `sum(hold_bars)`，`exposure_share` 是该和除以 bars_held；
- 函数结束时若仍有未匹配 BUY，只通过 `open_position=True` 暴露状态，没有将该仓位从 entry.exec_bar 持有到回测末尾的区间加入 exposure。

现有测试本身给出可复现反例：第三笔 BUY 在 exec_bar=20，bars_held=100，且没有后续 SELL；断言 `open_position is True`，但 exposure_bars 仍为 10、exposure_share 仍为 0.1，仅计入前一笔已闭合交易。若该未平仓仓位持续到回测结束，组合实际暴露必然高于此值。零闭合往返但有 open position 时，exposure_share 也可能是 None。

**PERF-002 P2 Confirmed**：字段名是整体 exposure，而非 closed-trade exposure；当前计算漏掉未平仓持有区间，可能低估策略持仓暴露。要求实现方明确字段合同，并至少新增：
1. 一笔 BUY 后一直持有到最后一根 bar：exposure_bars/share 应计入开放仓位；
2. 一笔闭合往返后再开仓并持有至结束：闭合与开放区间均计入；
3. 没有闭合往返但存在开放仓位：总暴露不能因无 SELL 而丢失；
4. 明确 entry bar / final bar 的区间计数约定，避免 off-by-one。

不要把 avg_holding_bars（已闭合交易平均持有期）与 total exposure（包含开放仓位的组合暴露）混为一谈；如果实现方有意只计算已闭合交易，应将字段命名为 closed-trade exposure 并另提供总暴露。

## 6. Exact-SHA CI evidence and execution limits

- Workflow run：53310120054，event push，head SHA `a8780953c7c63b0b078b695f65a9cd737e662b89`，completed/success。
- Jobs：`test` 165095155277 success；`cr006-reproduce` 165095155459 success。
- 已检查 job steps：test job 的 Verify requested commit、focused tests、full test suite、artifact upload 均 completed/success；CR-006 job 的 Verify requested commit 与 reproduction step 均 completed/success。
- 已检查精确 SHA 的 workflow 定义：checkout 使用 `inputs.commit || github.sha`、`fetch-depth: 0`，并执行 `git rev-parse HEAD` 与 requested SHA 相等断言。
- Artifact `chanview-review-test-results` ID 18470129788 存在且未过期；本轮未取得/检查 XML 内容，因此不报告独立核验的测试总数、失败数或 skip 数。
- Reviewer-local pytest：**not run**。
- CI 运行成功是精确提交上的远程执行证据；由于本轮未检查 JUnit XML，报告不复述 Opus 本地的 103 passed 作为 Reviewer 自己验证的数量。
- CR-006 job 成功，但本轮没有检查其完整 stdout/hash 内容；不把 job success 扩张成新的 CR-006 影响复算结论。

## 7. Three-pass self-audit

### Pass A — Rule and scope
- SCAN-001 是 API 参数合同，不是理论问题。
- NEST-001 按冻结的 §11.5 项目规则判断，区分 helper factorial 与真实生产路径。
- PERF-001 是策略验收覆盖缺口，不是策略亏损本身的代码缺陷。
- PERF-002 是统计字段的语义/实现缺陷，不将工程指标误作缠论规则。

### Pass B — Code and execution
- 检查精确 SHA 的 server handler、validator、scan_codes 和实际测试断言。
- 检查 `_find_causal_signal_in_span` 完整候选池、segment、center 分支，以及 CR-040 真实夹具用例的前置条件和负控制。
- 检查 `compute_metrics` 与 executor 传入的 bars_held，并以测试中未平仓 BUY 的数据构成暴露漏计反例。
- 检查 exact-SHA Actions run/job step 状态和 workflow SHA assertion。未本地执行 pytest，未检查 JUnit XML 内容。

### Pass C — Consistency, falsifiability, prior-conclusion audit
- SCAN-001：从 handler 静态追踪升级为真实 handler 测试，足以关闭原窄范围缺口；不扩张到实时 provider。
- NEST-001：CR-039 对旧生产负控制的疑虑由 CR-040 新案例解决，但剩余方向/中心/pen-only 边界仍未覆盖，故不关闭整个 Finding。
- PERF-001：新增指标不等于样本外策略验证，保持开放。
- PERF-002：反例直接来自新增测试所用 trade 序列，若开放仓位被有意排除，必须在字段合同/命名上明确；当前整体 exposure 命名不支持该解释。
- 未发现需要撤回的 CR-039 结论；无产品源码或测试修改。

## 8. Conclusion and next actions

1. SCAN-001：Fixed/Verified（限定 handler contract scope）。
2. NEST-001：继续开放；优先补向上生产镜像和 center/higher-center 延伸生产路径边界，不重复已证明的向下 segment branch。
3. PERF-001：继续建立多标的、样本外、不同市场阶段和模拟盘验收基准。
4. PERF-002：Opus 修正/明确 open-position exposure 统计合同，并提供上述回归测试。
5. Reviewer 只维护本报告和 REVIEW-INDEX；未修改产品源码、测试、规格或配置。
