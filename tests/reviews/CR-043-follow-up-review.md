# ChanView 独立跟进审查（CR-043）

- Review ID：CR-043
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：f83ffa1f4db564e5755d3ab3e14d2df40c44401b
- Code-under-review：f83ffa1f4db564e5755d3ab3e14d2df40c44401b
- Review-artifact HEAD at review start：f83ffa1f4db564e5755d3ab3e14d2df40c44401b
- Review type：CR-041 / CR-042 independent follow-up
- Reviewer product/source/test/spec/config changes：none

## 1. Executive disposition

本轮核对 CR-041、CR-042 的实现与测试，范围为 PERF-002、NEST-001、PERF-001。

| Finding | 本轮结论 |
|---|---|
| PERF-002 | **Fixed/Verified（限定统计口径）**：总暴露现已计入开放仓位，新增测试覆盖主要边界 |
| NEST-001 | **Coverage Gap / Needs Verification，继续开放**：向下与向上、段内与跨界笔端点分支均有生产分析器路径证据；center/higher-center 生产触发边界仍缺 |
| PERF-001 | **Coverage Gap，继续开放**：多标的工具和首轮数据已建立，但只有两个标的、九笔闭合往返，且窗口重叠；不构成 OOS 验收 |
| PERF-003 | **P2 Confirmed**：多窗口 pooled expectancy 将重叠时间窗的交易直接相加，可能重复计数 |
| PERF-004 | **P2 Confirmed**：exposure_share 分母包含回测 start 之前的 warmup bars，和分子/实际回测区间不一致 |

没有因为测试通过而关闭 PERF-001 或 NEST-001。PERF-003/004 是本轮从新验证工具与指标调用路径中发现的两个独立统计问题。

## 2. Repository reconstruction

- 重新读取 GitHub develop branch，HEAD 为 f83ffa1f4db564e5755d3ab3e14d2df40c44401b。
- compare a8780953c7c63b0b078b695f65a9cd737e662b89...f83ffa1f4db564e5755d3ab3e14d2df40c44401b：4 commits ahead；产品/测试变更涉及 chanview/backtest.py、tests/test_v2.py、新增 tools/perf_validation.py、新增 600000 日线和30m夹具。CR-040/041/042 报告和索引变更另行识别为 review docs。
- 重读 REVIEW-PROTOCOL.md、REVIEW-BASELINE.md、REVIEW-INDEX.md、CR-040 报告、CR-041 response、CR-042 response，以及精确 SHA 的 specs/chan108-v1.md §11.5。
- NEST-001 适用 §11.5 用户冻结的项目规则：确认时刻因果窗口、严格突破、跨界段窗口内 K 线与笔端点重算、中枢延伸以全部构成段在父跨度内且末段确认时间判定。此处是项目冻结规则，不声称是原文逐字定理。
- Reviewer 未修改任何产品源码、测试、规格或配置。

## 3. PERF-002 — total exposure

### 3.1 Code and tests

精确 SHA：
- chanview/backtest.py:73 — compute_metrics；
- chanview/backtest.py:411-465 — causal_execute_events 调用与 bars_held；
- tests/test_v2.py:1785 — test_cr041_perf002_open_position_exposure_contract。

实现现将：
- closed_exposure_bars 统计已闭合往返的 exec-bar 差；
- open_exposure_bars 统计末笔开放 BUY 到最后执行 bar 的差；
- exposure_bars 统计两者之和；
- avg_holding_bars 保持仅针对已闭合往返；
- 末 bar 或开放 BUY 的 exec_bar 不可知时，将开放暴露和总暴露标为 None，而非伪造为零。

测试覆盖：
1. 仅 BUY 后持有到末 bar：79；
2. 已闭合 10 bars + 开放 79 bars：总计 89；
3. 零闭合交易但开放仓位：9；
4. 缺少 bars_held 时开放/总暴露为 None；
5. 只有闭合往返时 open exposure 为 0。

### 3.2 Disposition

**PERF-002 Fixed/Verified（限定于 exec_bar 差值和给定 bars_held 的统计合同）**。新测试覆盖 CR-040 指出的反例；精确 SHA 全量 CI 108 passed，JUnit 无 failures/errors/skips。此结论不证明所有组合资金权重、部分成交或多仓位模型的暴露统计——当前执行器是单仓位模型。

## 4. NEST-001 — production branch evidence

### 4.1 New evidence

CR-041：
- tests/test_v2.py:1805 的 test_cr041_nest_production_straddling_penonly_case；
- 真实跟踪 30m fixture 经生产 aggregate_bars 和 analyze 生成父段、细段、笔和信号；
- 向下父段 low=27.2；候选价 31.5 通过价格池；跨界细段起点在父跨度外；
- 窗口内 bar low=36.53，不突破父 low；窗口内 pen endpoint low=24.86，严格突破；等值 24.86 不否证。

CR-042：
- tests/test_v2.py:1859 和 1899 分别为向上段内和向上跨界 pen-only 镜像；
- 通过价格反射 p'=100-p 对真实 tracked 30m bars 变换，再运行生产 aggregate_bars 和 analyze，不是手工构造 Analysis；
- 段内案例父段 high=72.8，窗口内 bar high=65.39，不突破；pen endpoint high=75.56，严格突破；等值阈值存活；
- 跨界案例窗口内 bar high=63.47，不突破；pen endpoint high=75.14，严格突破；等值阈值存活。

这些测试提供了四种 segment 分支生产分析器路径：down/up × fully-contained/straddling-pen-only。向上两例是由真实行情数值反射生成的合成镜像，不是第二标的自然发生的向上行情样本；它们证明方向对称性路径，但不应表述为独立自然行情复现。

### 4.2 Remaining gap

_find_causal_signal_in_span（chanview/multilevel.py:71-170）的 center/higher-center 分支仍未有真实 K 线经生产分析器自然生成、并明确触发否证/等值或晚确认负控制的独立用例。CR-037 helper factorial 不能替代生产路径证据。

**NEST-001 继续保持 Coverage Gap / Needs Verification**。已完成 segment-break 证据面，不应重复要求相同的四种 segment 案例；下一步聚焦 center/higher-center 延伸分支，至少包含：
- 全部构成段均在父跨度内且末段确认不晚于候选确认 → 否证；
- 末段确认晚于候选确认 → 不追溯否证；
- 构成段跨父跨度边界 → 不误用；
- 延伸段终点/确认边界与候选相等的项目规则场景。

## 5. PERF-001 — multi-symbol harness

### 5.1 What is now established

tools/perf_validation.py 新增可复跑工具，使用 tracked fixtures 运行生产 run_generic；包含 002466 和 600000 两个标的、30m 与 daily、多个 start window，记录闭合交易数、expectancy、回撤、暴露、买入持有基准收益、blocked count 和 slippage 参数。

CR-042 首轮数据报告：
- 6 cells；
- 9 closed round trips；
- pooled expectancy 约 -127,060；
- 其中日线两个 cells 均为零闭合交易；
- 结论为 insufficient closed round trips，明确不宣称策略有效。

这些数据对发现策略当前表现偏弱有参考价值，但 9 笔闭合往返过少；两个标的也不足以代表市场横截面。相同标的的多个窗口重叠，且尚无明确锁定的调参期/样本外期、成本敏感性矩阵、跨市场阶段和模拟盘前向记录。

**PERF-001 继续为 P1 Coverage Gap**。多标的 harness 是基础设施进展，不是策略验收完成。

### 5.2 PERF-003 P2 Confirmed — overlapping windows pooled twice

Code:
- tools/perf_validation.py:30-37 defines DEFAULT_CELLS;
- tools/perf_validation.py:65-76 sums every cell's closed_trades and total_pnl into one pooled expectancy;
- tools/perf_validation.py:79-95 runs each cell independently with its own start time;
- chanview/backtest.py run_generic runs execution from start_i to the end of the same full bar history.

Concrete overlapping cells:
- 002466 30m start index 1000 and 3000: the first cell runs from index 1000 to the end; the second runs from index 3000 to the same end.
- 600000 30m start index 2500 and 4000: same overlap pattern.

Therefore trades in the common tail may appear in both cells and are summed twice by summarize. The docstring correctly says windows are not independent, but the pooled total and pooled expectancy still aggregate them as if each cell's trade list were disjoint. This can inflate the apparent number of observations and distort pooled expectancy; the reported 9 closed trades is not necessarily 9 unique round trips.

**PERF-003 P2 Confirmed**. Required correction:
1. Either make cells non-overlapping partitions with explicit end bounds, or deduplicate trades by stable identity (symbol, period, signal/confirm/execution identity) before pooling;
2. If overlapping windows are retained as regime slices, do not publish pooled expectancy/trade count as unique aggregate; label them as window-observations and report per-cell results separately;
3. Add a regression fixture with two overlapping starts that proves a common-tail trade is not counted twice in unique pooled statistics.

### 5.3 PERF-004 P2 Confirmed — exposure_share denominator includes warmup

Code:
- chanview/backtest.py:411-465: causal_execute_events starts the equity loop at start_i, appending equity only for bars from start_i through the end, but calls compute_metrics(..., bars_held=len(eb));
- compute_metrics at chanview/backtest.py:73-130 computes exposure_share = total_exposure / bars_held.

Thus numerator is exposure generated only during the active backtest window, while denominator is the entire supplied bar history including pre-start warmup bars. Example: 100 total bars, start_i=50, BUY at index 60 and held to final index 99. Exposure is 39 bars; actual active evaluation window has 50 bars, so exposure share should use 39/50=0.78 under the current interval convention, but code reports 39/100=0.39. The same issue affects every run_generic/multilevel_backtest path using the executor, not just the validation tool.

**PERF-004 P2 Confirmed**. Required correction:
- define denominator as active execution/equity bars (len(equity) or len(eb)-start_i) and ensure exposure numerator uses the same interval convention;
- preserve a separately named full-history denominator only if that metric is also useful;
- add a regression where start_i > 0, compare identical trade schedule with different warmup lengths, and assert exposure_share remains invariant when active window is unchanged.

## 6. Exact-SHA CI evidence

- Actions run：53312316300；head SHA f83ffa1f4db564e5755d3ab3e14d2df40c44401b。
- test job 165102043887：success；cr006-reproduce job 165102043516：success。
- Logs independently inspected:
  - both jobs checked out exact SHA and printed requested/checked-out equality;
  - focused suite: 33 passed;
  - full suite: 108 passed in 2.78s;
  - CR-006 reproduction: all pinned input hashes match; sample600/daily/30m before/after snapshots match; RESULT: MATCH.
- Artifact chanview-review-test-results ID 18472645087 downloaded and both JUnit XML files inspected:
  - focused: 33 tests, 0 failures, 0 errors, 0 skipped;
  - full: 108 tests, 0 failures, 0 errors, 0 skipped.
- Reviewer-local pytest：not run. CI evidence is independently inspected remote execution, not local execution.

## 7. Three-pass self-audit

### Pass A — rules and scope
- NEST uses frozen project §11.5 rules, not claims about verbatim original theory.
- PERF-002 is a metric contract, not a trading-rule issue.
- PERF-001 remains strategy-validation coverage, not a defect claim.
- PERF-003 and PERF-004 are metric aggregation/denominator defects supported by exact code paths and concrete overlap/start-window counterexamples.

### Pass B — code and evidence
- Rechecked exact SHA compute_metrics, causal_execute_events, run_generic, NEST helper, production-path tests, and perf harness.
- Inspected Actions job steps/logs and downloaded/parsed JUnit artifacts.
- Did not execute local pytest or the six-cell perf harness independently; CR-042's six-cell numerical results remain implementer-reported, not reviewer-reproduced.

### Pass C — prior-conclusion audit
- PERF-002: CR-040 Confirmed is superseded by CR-041 implementation; CR-043 independently verifies the new contract and tests.
- NEST-001: segment provenance evidence now covers both directions and both contained/straddling pen-only patterns; center/higher-center gap remains, so no premature closure.
- PERF-001: multi-symbol tooling advances evidence collection but overlapping windows invalidate naïve pooled totals; no strategy-validity claim.
- New PERF-003/004 are distinct from PERF-001: they are concrete defects in reported pooled statistics and exposure share.
- No earlier CR-040/CR-039 conclusion needs withdrawal.

## 8. Required next actions

1. Opus fixes PERF-003 pooled overlap accounting and PERF-004 active-window exposure denominator, with focused regression tests.
2. NEST-001 adds production analyzer center/higher-center branch tests and negative controls; then Reviewer can reassess closure.
3. PERF-001 replaces overlapping aggregate cells with non-overlapping OOS windows and expands symbols/market regimes; adds nonzero slippage sensitivity and paper-forward evidence before any validity claim.
4. Reviewer independently rechecks the exact next product SHA and updates this immutable report series/index only; no product code is changed by Reviewer.
