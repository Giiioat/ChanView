# ChanView 独立跟进审查（CR-039）

- Review ID：CR-039
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：f66ba50689e8f262ca3f8a712ddc09f45cd37071
- Code-under-review：f66ba50689e8f262ca3f8a712ddc09f45cd37071
- Review-artifact HEAD at review start：f66ba50689e8f262ca3f8a712ddc09f45cd37071
- Review type：CR-036 residual follow-up + CR-037/CR-038 independent review
- Reviewer product/source/test/spec changes：none

## 1. Scope and conclusion

本轮复核 CR-036 之后的两个产品提交：
- adca530a4e97b571f73fb7f58ef95755d0eebd87（CR-037：BT-005 API 透传证据、H2 精确冻结、NEST-001 全因子矩阵及生产分析器路径用例）；
- f66ba50689e8f262ca3f8a712ddc09f45cd37071（CR-038：扫描信号新鲜度、真实夹具多级别回测基线）。

此前 b3b8aa4、727659c 两笔为 Reviewer 文档提交，不计作产品实现进度。

结论：
1. BT-005：Fixed/Verified（限定范围）。CR-036 helper/CLI/单级 run_generic profile 测试，加上 CR-037 真实 HTTP handler 测试，覆盖 IPO 规则、元数据解析和单级/多级参数透传。API 测试 stub 了最终回测函数，因此证明的是 handler 参数透传，不是完整 API→真实数据→成交结果集成。
2. NEST-001：仍为 Coverage Gap / Needs Verification。CR-037 24 格双向 factorial 有效补强 helper 的极值来源、严格比较和确认时间组合；但生产分析器路径测试的负控制可能在候选信号价格筛选阶段就被排除，不能证明生产生成的跨界段/笔 provenance 触发后续 segment-break 分支。
3. CR-038 scan freshness：核心 scan_codes 函数 Fixed/Verified（限定范围）。测试验证陈旧信号不再触发 alert、fresh signal 触发 alert，并保留 alert_if_fresh 和年龄信息。HTTP /api/scan 参数解析/响应回显缺少 handler 级测试。
4. CR-038 tracked multilevel backtest baseline：作为回归基线有效，但不构成策略有效性证据。3500 根 30m 切片只有一笔 BUY、无 SELL，return -50.2288%，期末仍持有 16,200 股。单一标的/单一窗口不能证明策略有正期望或实盘价值。
5. 新增 PERF-001 P1 Coverage Gap：尚无多标的、多市场阶段、样本外、费用滑点敏感性与持仓/退出统计的策略验收基准。这是最终目标的验收缺口，不是对当前回测代码的确认缺陷。
6. 新增 SCAN-001 P2 Needs Verification：scan freshness 的公共 HTTP handler 参数透传缺少运行级测试；核心 scan_codes 行为已有测试，不将其误报为逻辑缺陷。

## 2. Repository reconstruction

- 目标 SHA 与本轮开始时 develop HEAD：f66ba50689e8f262ca3f8a712ddc09f45cd37071。
- 自 CR-036 code-under-review 3cffe0caeec4254f7c00c06b9383ab1dceb5d840 起，compare 显示 4 commits：两笔 Reviewer 文档提交，以及 CR-037、CR-038 两笔产品/测试提交。
- CR-037 response：tests/reviews/CR-037-response.md；CR-038 response：tests/reviews/CR-038-response.md。实现方报告的本地 98/100 passed 不作为独立证据。
- 重读 REVIEW-PROTOCOL、REVIEW-BASELINE、REVIEW-INDEX、CR-035、CR-036、CR-037 response、CR-038 response 与 specs/chan108-v1.md §11.5–§11.7、§12、§13。
- 检查 chanview/backtest.py、chanview/multilevel.py、chanview/server.py、tests/test_v2.py 与精确 SHA 的 workflow/job logs/JUnit artifact。
- 本轮未修改产品源码、测试、规格或配置。

## 3. BT-005 — IPO limit windows and public entrypoint metadata

这是交易所规则/回测工程规则，不是缠论理论规则。

- CR-036 test_cr036_bt005_ipo_windows_and_validation 覆盖主板 day1/5/6、创业板/科创板 day5/6、北交所 day1/2、ST 和非法上市日龄；limit_pct_for_code / resolve_limit_pct 核心分支已独立检查。
- CR-036 test_cr036_bt005_entrypoints_propagate_metadata 运行真实 run_generic，验证 ST 主板解析为 5%，主板 IPO day3 解析为无涨跌幅限制；并通过 CLI stub 断言单级/多级透传。
- CR-037 test_cr037_api_backtest_metadata_e2e_single_and_multilevel 构造真实 H.do_GET handler，发起单级和 multilevel URL 请求，断言 query 中 is_st / listing_trading_days / limit_pct 传给最终入口函数，并断言响应 profile 回显。非法 listing age=0 的请求由测试 stub 内调用真实 resolve_limit_pct，断言 HTTP 500 和明确错误。
- run_generic 实际 profile 包含 limit_pct、is_st、listing_trading_days 及 listing_age_assumption；multilevel_backtest 将元数据传入 run_generic；API summary 将 profile 放入响应。

证据边界：CR-037 API 测试 stub 了 run_generic 和 multilevel_backtest，所以它是 handler 级参数解析/透传测试，不是 API 端到端真实行情和成交集成测试。真实 resolver 与 run_generic profile 已由 CR-036 测试覆盖，静态调用链显示 multilevel 继续透传。该组合证据足以关闭 CR-036 原先的 API 参数未经过 handler 测试缺口，但不能声称完整交易 API 已做真实行情集成验收。

listing_trading_days=None 且 limit_pct=auto 时仍按成熟股票常态限制处理，但 profile 明确回显 unknown_assumed_mature。这避免静默误读；它仍是显式工程假设，不代表上市日龄数据源已接入。

Disposition：BT-005 Fixed/Verified（限定范围）。Evidence delta：CR-036 时 API 仅静态追踪；CR-037 新增真实 handler 调用测试，证明参数解析、单级/多级透传及错误路径。保留真实数据/完整回测集成未覆盖的范围限制。

## 4. NEST-001 — §11.5 bidirectional provenance and production path

test_cr037_nest001_full_bidirectional_factorial 覆盖 provenance（窗口内 K 线极值、窗口内 pen endpoint-only、仅窗口外极值、等值）× knowability（确认不晚于候选、未确认、晚于候选）× direction（up/down），共 24 格，按 §11.5 严格不等式与确认时刻规则断言。

复核 _find_causal_signal_in_span：
- 候选信号必须 chart time 位于父跨度；
- 候选先按同侧信号价格是否突破父极值筛选；
- 对完全位于窗口内的已确认段使用整段 high/low；
- 对跨界段只重算窗口内 K 线高低和窗口内笔端点；
- 只有段确认时刻不晚于候选确认时刻，且严格突破父极值才否证；
- 等号不否证；未确认或晚确认不追溯否证；
- center/higher-center 另按全部构成段位于父跨度内及末段确认时刻判断。

Remaining gap：test_cr037_production_path_nest001_real_analyzer_provenance 确实通过生产 analyze() 生成日/周级 segments、pens、signals，而非手工构造 Analysis。但其 negative control 把 parent extreme 从 lax 值收紧到真实 weekly segment extreme；候选可能在函数前半段的 best_price > parent_extreme_price 价格池筛选处即被排除。测试没有证明生产生成的跨界 segment/pen provenance 走到了后半段“已确认段在窗口内新极值”否证分支。因此不能把该用例描述为生产路径 provenance 分支已验证。

此外，factorial 是 helper 级人工构造 fixtures；它不等同于由真实 K 线生成对应 24 类结构。center/higher-center 延伸仍需生产路径和正负控制证明。§11.5 规则覆盖有所增加，但尚不足以关闭 Finding。

Disposition：NEST-001 保持 Coverage Gap / Needs Verification。下一轮需要让生产 analyzer 生成满足前置条件的跨界段，并证明：候选通过初始价格池筛选；生产段整段极值在窗口外；窗口内 K 线/笔端点出现严格突破或不突破；仅候选确认前可知时否证；up/down 镜像及 equality/unconfirmed/late-confirm negative controls；中枢/高级别中枢延伸边界独立覆盖。

## 5. SCAN-001 — freshness-gated alert

level_posture 新增 last signal chart/confirm indices and times 及 bars_since_confirm。scan_codes(..., fresh_bars=3) 将最新信号映射到 alert_if_fresh，计算 age，仅当 0 <= age <= max(0, int(fresh_bars)) 时设置 alert；并保留 signal_fresh 与 signal_age_bars。

test_cr038_scan_alert_freshness_window 调用真实 scan_codes，使用确定性 bars，验证 age>0 且阈值=0 时 stale signal 无 alert，阈值达到 age 时 fresh alert 生效，并检查 confirm_time 和 age 字段。/api/scan 解析 fresh_bars、传给 scan_codes 并在响应回显阈值。

证据边界：测试没有调用 H.do_GET 的 /api/scan；handler query parsing/response echo 仅静态追踪。没有复现 scan_codes 逻辑缺陷。SCAN-001 P2 Needs Verification 是窄范围公共 handler 覆盖缺口，不是已确认实现错误。建议增加真实 handler 测试，覆盖默认阈值、显式阈值、stale/fresh 响应和非法输入策略。

阈值是 inclusive（age <= fresh_bars）：fresh_bars=3 接受 age 0、1、2、3（按索引年龄计为当前 bar 加前三根）。这是当前代码语义；没有发现足以证明错误的理论/产品定义。若“3根内”指包括当前共三根，则应先澄清合同再改比较。

## 6. PERF-001 — final-goal strategy validation gap

CR-038 adds a deterministic regression baseline over tracked sz002466_30m_sinaraw.csv:
- 3500-bar 30m backbone slice;
- daily and weekly aggregated from that slice;
- one BUY buy3 at 61.69, quantity 16,200;
- no SELL fill, 16,200 shares remain open;
- return -0.5022878445 (about -50.23%);
- 10 causal events, each with discovery time not earlier than chart time.

This is useful for detecting code/result drift. It is not a strategy-performance acceptance test: one ticker, one period, one entry, no closed round trip, and no out-of-sample or regime-separated evaluation. It cannot establish positive expectancy, robustness, or live suitability. The negative return is not by itself a code defect; it demonstrates why a regression fixture must not be presented as a profitability claim.

PERF-001 P1 Coverage Gap is opened as a final-goal acceptance gap. Required next evidence:
- multiple liquid symbols across board types and different market regimes;
- separated development and untouched out-of-sample periods;
- daily/30m/5m/1m data availability and alignment audit;
- trade count, closed trades, win/loss distribution, expectancy, drawdown, exposure and holding-time metrics;
- fees, slippage, T+1, suspensions, limit-up/down and missing bars;
- benchmark and buy/hold comparison;
- sensitivity and robustness checks, avoiding parameter fitting to the frozen fixture;
- paper-trading forward test before any claim of live effectiveness.

## 7. H2 and scope

CR-037 freezes exact H2 recursive-vs-production discrepancy counts on tracked 30m and synthetic daily fixtures. This is a regression record for the isolated prototype only. It does not approve wiring H2 into production; CR-025 isolation decision remains governing. No new production defect was identified in this narrow review.

CR-038 baseline is not used to mark any Chan theory structure correct. A matching fixed output can preserve a wrong algorithm; theoretical correctness still requires source-backed and boundary-discriminating evidence.

## 8. Exact-SHA Actions evidence

- Workflow：ChanView Review Tests
- Run ID：53309138048
- Event：push
- Head SHA：f66ba50689e8f262ca3f8a712ddc09f45cd37071
- Jobs：test 165092102444 completed/success；cr006-reproduce 165092102770 completed/success。
- Reviewer independently inspected job logs. Both jobs checked out the exact SHA and printed requested/checked-out SHA equality.
- focused command：python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py → 33 passed；
- full command：python -m pytest -q --junitxml=results-full.xml → 100 passed。
- Artifact chanview-review-test-results, ID 18470092032, independently downloaded and inspected：focused 33 tests、full 100 tests；both 0 failures、0 errors、0 skipped。
- CR-006 job ran python3 tests/reviews/assets/reproduce_cr006_impact.py；logs show data hashes match and RESULT: MATCH。
- Reviewer did not run local pytest. CI is remote GitHub-hosted evidence.
- This suite result does not close NEST-001 or PERF-001 by itself.

## 9. Three-pass self-audit

Pass A — Rule and scope:
- BT-005 is exchange-rule/backtest engineering, not Chan theory.
- NEST-001 is judged against frozen spec §11.5; helper factorial coverage is not promoted to full production-path proof.
- SCAN-001 is a handler-level coverage gap, not an asserted logic defect.
- PERF-001 is final-goal strategy acceptance coverage, not a claim that code is wrong.
- H2 remains isolated under CR-025.

Pass B — Code and execution:
- Traced limit helper → resolver → run_generic/multilevel → CLI/API and inspected actual assertions.
- Traced NEST candidate filtering, straddling segment recomputation, confirmation gating, and center extension checks; distinguished test-generated production objects from actual production-path branch coverage.
- Traced level_posture → scan_codes → /api/scan and inspected the scan test's real assertions.
- Inspected multilevel baseline exact assertions, workflow steps/logs, and JUnit artifact.
- No Reviewer-local pytest was run.

Pass C — Consistency, falsifiability, and prior-conclusion audit:
- BT-005 evidence delta: CR-036 API handler test gap is closed by CR-037 handler-level test; scope remains bounded because downstream backtest functions are stubbed.
- NEST-001 remains open because the production-path negative control does not isolate the provenance invalidation branch.
- CR-038 freshness implementation is verified at function scope; HTTP handler test gap is explicitly retained.
- The one-trade negative backtest result is treated as regression evidence only, not profitability proof.
- No earlier finding was silently split, renamed, or closed without evidence.

## 10. Conclusion and next actions

1. BT-005 may be marked Fixed/Verified within the tested helper + CLI/API parameter-propagation scope.
2. Opus should add a production-analyzer NEST-001 case whose candidate survives initial price-pool filtering, then is invalidated specifically by a pre-confirmation, in-span segment/pen endpoint break; add mirrored and negative controls plus center-extension boundary tests.
3. Add /api/scan real-handler coverage for fresh_bars and define whether invalid/negative values are rejected or clamped.
4. Keep the CR-038 30m fixture as a regression baseline, but build a separate multi-symbol, out-of-sample strategy validation suite before claiming the final trading goal is reached.
5. Do not wire H2 into production without a new user decision.
6. No product/source/test/spec/config files were modified by Reviewer.
