# ChanView 独立跟进审查（CR-035）

- Review ID：CR-035
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：f01a716848633e4fcbf17de5185aae1ef47b3533
- Code-under-review：7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- Review-artifact HEAD at review start：f01a716848633e4fcbf17de5185aae1ef47b3533
- Review type：CR-034 targeted follow-up / independent rule-and-execution-path audit
- Reviewer product/source/test/spec changes：none

## 1. Scope and conclusion

本轮按 REVIEW-PROTOCOL 重建仓库状态，复核 CR-034 的 BT-005，并继续检查新增 auto 涨跌停回测逻辑在实际 30m 执行轴上的正确性。

结论：

1. **BT-005 继续 Confirmed（P2）**：自动涨跌停规则对沪深主板 IPO 前五个交易日、北交所 IPO 上市首日的免限价规则处理不正确；而且 CLI、API、multilevel 公开入口不能传入上市交易日与 ST 状态元数据。
2. **新增 BT-006 Confirmed（P2）**：分钟/30m 回测把前一根 K 线收盘价当作涨跌停参考价。交易所规则以“前收盘价”为基准，即前一交易日收盘价；同一交易日内后续 30m bar 不应逐根重算日涨跌停价。当前实现会在盘中错误放行本应被一字涨跌停阻断的成交，或错误阻断可成交订单。
3. **NEST-001 继续 Coverage Gap / Needs Verification**：本轮没有足以关闭 §11.5 剩余双向 segment/pen provenance 组合覆盖的新增证据。
4. UI-001、API-001 维持 CR-034 在限定测试范围内的 Fixed/Verified 结论；不扩张为浏览器全路径或真实行情供应商可用性验证。

本轮没有修改产品源码、测试、规格或配置。仅新增本报告并更新 REVIEW-INDEX。

## 2. Repository reconstruction

- 当前 develop HEAD：f01a716848633e4fcbf17de5185aae1ef47b3533。
- 与 CR-034 的代码快照 7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f 比较，develop 前进的是 CR-034 报告/索引文档提交；未发现新的产品代码提交。
- 本轮代码审查对象仍为 7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f。
- 已重读 REVIEW-PROTOCOL.md、REVIEW-BASELINE.md、REVIEW-INDEX.md、CR-034-follow-up-review.md、CR-033-response.md，以及 specs/chan108-v1.md §§10.3、11.2、11.5、11.6、11.7。
- 已检查 chanview/backtest.py 的 limit_pct_for_code、resolve_limit_pct、_exec_price、causal_execute_events、run_generic、multilevel_backtest、run_and_save；以及 chanview/cli.py 的 backtest 参数和调用、chanview/server.py 的 /api/backtest 参数解析和调用、tests/test_v2.py 中相关回归测试。

## 3. Findings summary

| Finding | Severity | Status | Confidence |
|---|---:|---|---|
| BT-005 — auto 涨跌停规则与公开入口元数据不完整 | P2 | **Confirmed（维持）** | High |
| BT-006 — intraday 涨跌停参考价错误使用前一根 bar close | P2 | **Confirmed（新增）** | High |
| NEST-001 — §11.5 因果否证边界组合覆盖 | P1 | **Coverage Gap / Needs Verification（维持）** | Medium |
| UI-001 | P2 | Fixed/Verified（限定范围，维持 CR-034） | High |
| API-001 | P1 | Fixed/Verified（诊断路径限定范围，维持 CR-034） | High |

## 4. BT-005 — auto IPO exemption and metadata propagation（P2 Confirmed）

### Rule basis

这是市场微观结构/回测工程规则，不是缠论理论规则。

本轮独立核对交易所公开规则：

- 上交所《上海证券交易所交易规则（2026年修订）》第 3.3.13 条：首次公开发行上市股票上市后的前 5 个交易日不实行价格涨跌幅限制；一般涨跌幅限制价格按前收盘价 ×（1±限制比例）计算。  
  https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml
- 上交所 2026 年 11 月主板风险揭示书：主板 IPO 上市后前 5 个交易日不实行价格涨跌幅限制。  
  https://www.sse.com.cn/lawandrules/guide2025/hyznlc/c/c_20261116_10837893.shtml
- 深交所主板投教问答：主板 IPO 上市后前 5 个交易日不设价格涨跌幅限制，此后为 10%。  
  https://www.szse.cn/www/investor/knowledge/t20230306_599093.html
- 北交所 2026 年现行《交易规则》第 3.3.11、3.3.12 条：一般限制 30%，向不特定合格投资者公开发行股票上市交易首日不设价格涨跌幅限制。  
  https://www.bse.cn/jygl_list/200028217.html

### Code and execution path

在目标 SHA 的 chanview/backtest.py::limit_pct_for_code：

- 300/301/688/689 代码才会在 listing_trading_days <= 5 时返回 None；
- 主板代码（如 600000、002466）直接落入 board=0.10，listing_trading_days 不改变结果；
- 北交所代码落入 board=0.30，但没有上市首日免限价判断；
- is_st 只会在 board == 0.10 时改为 0.05。

因此可构造确定反例：

- limit_pct_for_code("600000", listing_trading_days=1) 的代码路径返回 0.10，而主板 IPO 前五个交易日应无价格涨跌幅限制；
- limit_pct_for_code("830799", listing_trading_days=1) 的代码路径返回 0.30，而北交所 IPO 上市首日应无价格涨跌幅限制。

公开入口传播缺口仍存在：

- CLI backtest 只暴露 --limit-pct，不暴露 is_st/listing_trading_days；普通路径调用 run_and_save 时未传这些参数；
- /api/backtest 只解析 limit_pct 等字段，没有解析/传递 is_st/listing_trading_days；
- multilevel_backtest 签名也没有这些元数据参数，且 CLI/API 多级别调用不能传入；
- run_generic 虽然有 is_st/listing_trading_days 参数，但直接 helper 能接收，不等于公开回测入口能提供真实元数据。

### Disposition and required action

BT-005 维持 Confirmed。必须：
1. 按交易板块建模 IPO 免限价窗口：沪深主板前 5 个交易日、创业板/科创板前 5 个交易日、北交所上市首日；
2. 明确 listing_trading_days 的定义（上市交易日序号，首日=1），并对缺失/非法元数据制定显式策略，不可静默假定为成熟股票；
3. 将 ST 与上市日龄元数据贯穿单级 CLI/API 和 multilevel CLI/API，或明确限制 auto 的适用范围并拒绝不具备必要元数据的请求；
4. 增加主板 day 1/5/6、创业板/科创板 day 5/6、北交所 day 1/2、ST 状态，以及各公开入口透传的确定性测试。

## 5. BT-006 — intraday reference close for daily price limits（P2 Confirmed）

### Rule basis

上交所《上海证券交易所交易规则（2026年修订）》第 3.3.13 条明确：涨跌幅限制价格 = 前收盘价 ×（1±涨跌幅限制比例）。这里的前收盘价是前一交易日的收盘价，而不是当前交易日上一根 30m K 线的收盘价。  
https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml

### Code path

目标 SHA 的 chanview/backtest.py::causal_execute_events 在每根执行 K 线上计算：

`ref = eb[i-1].close if i > 0 else None`

随后将该值传给 `_exec_price(..., ref, limit_pct, ...)`。`_exec_price` 用 `ref_close * (1 ± limit_pct)` 计算限制价。

当执行轴是 30m（这是默认单级回测周期，也是 multilevel_backtest 优先选择的骨干轴）时，i-1 通常是同一交易日的前一根 30m bar，而不是前一交易日最后收盘价。因此日涨跌停阈值在盘中被错误地随着每根 bar 的 close 移动。

### Concrete counterexample

假设前一交易日收盘价为 10.00 元，日跌幅限制 10%，当日跌停价应为 9.00 元。

- 当日较早一根 30m bar 收盘为 9.20 元；
- 下一根 30m bar 开盘为 9.00 元，且该 bar 是一字跌停/卖单无法成交的情形。

正确参考价：9.20 不是日涨跌停基准，仍应使用前一交易日 close=10.00，跌停价=9.00，卖单应被阻断。

当前代码参考价：9.20，计算跌停价=8.28；开盘 9.00 不满足 `px <= 8.28`，因此代码会放行本应阻断的卖出成交。

买入方向存在对称问题：同一交易日盘中前一根 bar close 高于前收盘价时，当前 bar 在真实日涨停价开盘，可能因错误抬高计算阈值而被错误放行。

### Preconditions and scope

- 该问题只在 limit_pct 非 None 且执行轴含同一交易日多根 bar 时触发；
- 30m/5m/1m 是实际支持的执行轴，因此不是不可达的边缘路径；
- daily 执行轴中前一根 bar 通常就是前一交易日 bar，当前代码在该范围内不呈现同一缺陷；
- 此 Finding 不讨论集合竞价有效申报范围、盘中临时停牌、流动性冲击或撮合队列，只针对涨跌停锁单判断的参考价基准。

### Test coverage

现有 CR-023/CR-028 测试验证 T+1 延迟卖出跨过一个涨停/跌停阻断 bar，但测试构造中阻断 bar 的前一根 bar close 恰好等于前一交易日收盘价；它没有覆盖同一交易日盘中价格先变化、再触及真实日涨跌停价的情况。

CR-032 的 limit table 测试只断言板块百分比和 PIT helper，不验证 intraday daily-limit reference close。故当前 CI 全绿不能覆盖 BT-006。

### Required action

1. 在执行数据上明确交易日，按每个交易日取前一交易日最后收盘价作为该日所有 bar 的涨跌停参考价；
2. 保证跨停牌/缺失 bar/跨周末的参考价仍指向上一交易日有效收盘，而不是简单使用数组 i-1；
3. 增加 30m 同日多 bar 的买入、卖出对称回归：前收盘 10.00、10% 限制、前一盘中 bar close 9.20/10.80、当前 open 正好 9.00/11.00，分别验证应阻断；
4. 保留 daily 正向测试，确保日线逻辑不回归；增加跨日和缺失交易日测试。

**BT-006 为 Confirmed P2。**

## 6. NEST-001 — remains Coverage Gap / Needs Verification

沿用 CR-034 §6。CR-022 用户冻结的 §11.5 规则没有变化；现有用例覆盖了若干双向极值、严格/等号、确认时间、跨界段与中枢延伸案例，但尚未穷尽所有 segment/pen provenance 双向组合。缺少组合测试不证明实现一定违反规则，因此继续保持 Coverage Gap，而非升级为 Confirmed。下一步应补齐剩余的向下跨界 pen-endpoint-only 极值与多条件组合，并保留每个用例的反向镜像和正负控制。

## 7. UI-001 / API-001 status preservation

本轮没有发现新代码或新测试证据推翻 CR-034 的限定范围结论：

- UI-001：load error 分支调用 clearFailedLoad，Node harness 执行真实函数体并验证 DATA/replay/canvas 清理；未覆盖完整浏览器异步竞态。
- API-001：真实 handler + _chain_fetch/cache fallback 测试覆盖 cache success、cache miss、invalid-only cache；未证明实时供应商当前一定能返回 1m 数据。

状态维持 CR-034，不扩张验证范围。

## 8. Exact-SHA Actions evidence

- Workflow：ChanView Review Tests
- Run ID：53160215324
- Event：push
- Target SHA：7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- 两个 job 均 completed / success：
  - test：164618855624
  - cr006-reproduce：164618855521
- Reviewer 独立检查 job logs：
  - 两个 job checkout 的 ref 和 `git rev-parse HEAD` 均为目标完整 SHA；
  - focused：`python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py` → 33 passed；
  - full：`python -m pytest -q --junitxml=results-full.xml` → 90 passed；
  - CR-006 reproduction → `RESULT: MATCH`。

这些测试只验证已提交测试所覆盖的行为。BT-005/BT-006 的关键反例没有对应断言，不能以 90 passed 将其关闭。

Reviewer 未在本地运行 pytest；没有真实行情账户或实时交易环境测试。

## 9. Three-pass self-audit

### Pass A — Rule and scope
- BT-005/BT-006 均归类为交易所市场规则与回测执行约束，不是缠论原文规则。
- 规则依据采用上交所 2026 现行规则、深交所主板说明、北交所 2026 现行规则。
- 不将缺少测试直接称为实现缺陷；BT-005/006 均有具体规则—代码路径反例。
- NEST-001 仍区分覆盖缺口与理论实现错误。

### Pass B — Code and execution
- 复核 limit_pct_for_code → resolve_limit_pct → run_generic / multilevel_backtest → CLI/API 参数路径。
- 复核 causal_execute_events → _exec_price 的 ref_close 构造及价格比较。
- 检查现有 CR-023、CR-028、CR-032 测试范围；未发现 BT-006 的盘中前收盘价反例覆盖。
- 精确 SHA Actions logs 已独立检查；未运行 Reviewer-local pytest。

### Pass C — Consistency and falsifiability
- BT-005 保留稳定 ID，不重复拆分；本轮新增北交所上市首日规则的官方规则复核与公开入口调用链确认。
- BT-006 是与 BT-005 不同的缺陷：即使板块百分比及 IPO 元数据完全正确，盘中参考价仍可能计算错误。
- 反例满足 30m 同一交易日存在多根执行 bar、limit_pct 已启用的实际运行前提。
- 对 daily 轴作了范围限定，不把问题泛化到所有周期。
- 未把 NEST-001 Coverage Gap 升级为实现 Confirmed。

## 10. Conclusion and next actions

1. Opus 应逐项回应 BT-005、BT-006，提供代码差异、测试和精确提交 SHA。
2. BT-005 的修复必须覆盖沪深主板 IPO 前五日、北交所 IPO 首日，以及 listing/ST 元数据通过 CLI/API/multilevel 的端到端传递。
3. BT-006 的修复必须将日涨跌停参考价固定为前一交易日收盘价，并增加 30m/5m 盘中正反向测试。
4. NEST-001 保持开放，继续补齐 §11.5 剩余双向 provenance 组合。
5. 不因现有 Actions 全绿关闭 BT-005/BT-006；待 Opus 提交后再按精确 SHA 独立复审。

本轮没有产品源码、测试、规格或配置改动。
