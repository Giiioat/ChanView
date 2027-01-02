# ChanView 独立跟进审查（CR-034）

- Review ID：CR-034
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- Code-under-review：7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- Prior reviewed product-code snapshot：63211f9b1d1db52414fc0e1367fc2f58df9b735b
- Review-artifact HEAD at review start：7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- Review type：CR-033 response independent follow-up + CR-032 gate verification
- Reviewer product/source/test/spec changes：none

## 1. Scope and conclusion

本轮按 Review Protocol 重新构建仓库状态，复核 CR-033 回复和精确 SHA 代码，重点检查：

1. CR-032 的 UI-001 修复；
2. API-001 的真实 handler/cache fallback 验收矩阵；
3. NEST-001 §11.5 用户冻结规则的新增组合测试；
4. 新增涨跌停自动识别和点时复权辅助函数；
5. H2 多样本差异测量是否遵守 CR-025 的隔离裁决；
6. 精确 SHA GitHub Actions。

**结论：UI-001 与 API-001 在本轮声明范围内已独立验证；NEST-001 继续保持 Coverage Gap；新增 BT-005（P2）确认：自动涨跌停表对主板新股前五个交易日的规则错误，且 CLI/API 多级别入口无法传入 ST/上市交易日元数据。**

本轮没有修改产品源码、测试、规格或配置文件。仅允许新增本轮不可变审查报告并更新 REVIEW-INDEX。

## 2. Repository reconstruction

### 2.1 Commit boundary

GitHub develop 当前 HEAD 为 7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f。

与上一轮已审产品代码快照 63211f9b1d1db52414fc0e1367fc2f58df9b735b 比较，前进 3 个提交；其中产品/测试改动在最新提交 7ef73d2。比较涉及：

- 产品：chanview/backtest.py、chanview/cli.py、chanview/server.py、static/app.js
- 测试：tests/test_v2.py
- 审查文档：CR-032、CR-033 response、REVIEW-INDEX

前两项文档提交没有当作产品实现进展。精确目标代码为完整 SHA 7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f。

### 2.2 Governing evidence re-read

重新读取：

- tests/reviews/REVIEW-PROTOCOL.md §§1–12
- tests/reviews/REVIEW-BASELINE.md
- tests/reviews/REVIEW-INDEX.md
- specs/chan108-v1.md，重点 §§9、10.3、11.1、11.5、11.6、11.7、12
- tests/reviews/CR-021-follow-up-review.md、CR-021-response.md
- tests/reviews/CR-022-freeze-11-5.md 至 CR-027-minute-validation.md
- tests/reviews/CR-028-follow-up-review.md
- tests/reviews/CR-029-multilevel-1m-data-availability.md
- tests/reviews/CR-030-response.md
- tests/reviews/CR-031-follow-up-review.md
- tests/reviews/CR-032-empty-window-review.md
- tests/reviews/CR-033-response.md

规则治理沿用用户已冻结的 CR-022 §11.5、CR-023 §11.6 DEFER、CR-024 骨干轴多级别回测、CR-025 H2 隔离、CR-026 周线盘整底背驰 opt-in 和 CR-027 30m 真实数据基准。不得把实现注释或临时测量结果升级为缠论原文结论。

## 3. Findings summary

| Finding | Severity | Status at this SHA | Confidence |
|---|---:|---|---|
| UI-001 — 请求失败后旧周期图残留 | P2 | **Fixed / Verified（限定范围）** | High |
| API-001 — /api/multi 细周期缺失无诊断 | P1 | **Fixed / Verified（诊断路径限定范围）** | High |
| NEST-001 — §11.5 因果否证边界 | P1 | **Coverage Gap / Needs Verification，保持开放** | Medium |
| BT-005 — auto 涨跌停对主板 IPO 首五日错误，且公开入口缺少状态元数据 | P2 | **Confirmed** | High |

BT-001、BT-002、BT-003、BT-004 维持此前已验证范围；本轮未发现改动重开这些 Finding 的证据。T+1 规则治理已由 CR-023 用户裁决冻结为 DEFER，不再是 Open Question。

## 4. UI-001 — Fixed / Verified at 7ef73d2（限定范围）

### Prior finding

CR-032 确认：static/app.js::load 收到 JSON error 时只更新 info 文本并 return，旧 DATA、canvas、meta 和 replay 状态继续留在页面。周期切换后可能显示旧周期图。

### Code evidence

目标 SHA 中：

- load() 的 d.error 分支调用 clearFailedLoad(d.error) 后 return；
- clearFailedLoad() 将 DATA/TOTAL/CUR/VIEW/HOVER 清空，停止回放 timer，清除 canvas，并重置 meta/replay 状态后显示错误。

### Test evidence

tests/test_v2.py::test_cr033_ui001_error_clears_stale_chart：

- 读取并执行 static/app.js 中真实的 clearFailedLoad 函数体；
- 用 Node 最小 DOM stub 构造旧图已加载状态；
- 断言错误处理后 DATA 等状态为 null/0、canvas 被清除、错误及“旧图已清除”提示出现；
- 同时静态断言 load() 的 error 分支确实调用该函数。

这不是完整浏览器端到端测试，但直接验证了本 Finding 的状态清理函数和调用接线。**UI-001 可在上述限定范围标记 Fixed / Verified。** 不声称已覆盖所有异步竞态或所有浏览器行为。

## 5. API-001 — Fixed / Verified（诊断路径限定范围）

### Prior finding and acceptance criteria

CR-029 的 API-001 是可观测性缺陷：细周期定位级失败或清洗后为空时，/api/multi 静默省略该级别，未说明 provider、cache 或 cleaning 状态。真实供应商 1m 是否可用是另一问题，不应与诊断缺陷混为一谈。

### Code and test evidence

本轮新增 test_cr032_api001_handler_cache_success_and_miss。它保留真实 server.py handler、_chain_fetch 闭包和 build_level_chain_for，只在 provider/cache 边界打桩，覆盖：

1. live provider 失败、cache 有数据：响应标记 1m/5m available，记录 provider error 与 cache ok，并返回 1m level；
2. live provider 失败、cache miss：1m 标记 unavailable，记录 FileNotFoundError，30m 骨干仍可用，1m 不进入 levels；
3. live provider 失败、cache 仅含无效行：1m 标记 empty_after_cleaning，且不伪造 1m 图表。

生产路径的 _chain_fetch 会把 provider diagnostics 与 cache fallback 结果交给 build_level_chain_for；handler 将 level_status 写入 /api/multi payload。前端对缺失级别显示状态、错误、原始/清洗数量及 provider 尝试，而不是静默跳过。

测试通过了真实 handler 和 cache fallback 闭包，不是只对一个注入的 chain tuple 做断言。因此 CR-031 所指出的 cache-success/cache-miss 关键缺口已补齐。

### Disposition

**API-001 Fixed / Verified at 7ef73d2，限定于失败/缓存/清洗状态诊断及 handler 响应。** 这不证明外部 provider 当前一定能返回 1m 数据；真实行情供应商可用性仍是环境相关问题，不属于本 Finding 已验证的范围。

## 6. NEST-001 — remains Coverage Gap / Needs Verification

### Frozen rule

CR-022 用户冻结的 §11.5 规则要求：

- 仅在候选确认时刻之前已可知的事实可以否证候选；
- 窗口内已确认细级别段严格突破父极值才否证，等号不算；
- 跨越父跨度边界的段不得导入跨度外极值，窗口内极值需由窗口内 K 线高低与窗口内笔端点重算；
- 新中枢/高级别中枢（含延伸）要求全部构成段在父跨度内，并以末段确认时刻不晚于候选确认时刻作为否证条件，包括延伸结束段等于候选段的情形。

### Implementation inspected

chanview/multilevel.py::_find_causal_signal_in_span：

- 对部分跨界段以窗口内 K 线 high/low 与窗口内笔端点重算极值；
- 对完全处于窗口内的段使用 segment high/low；
- 只考虑已确认且确认时间不晚于候选确认时间的段；
- 遍历普通 centers 和 higher_centers，并检查首末构成段的父跨度包含及末段确认时间。

### Test coverage inspected

既有测试与 CR-033 提交合并后覆盖：

- 向上/向下极值边界及等号/严格突破；
- 向上跨界段跨度外高点不导入；
- 向下跨界段跨度外低点不导入；
- 窗口内 K 线极值和窗口内 pen endpoint-only 极值；
- 未确认段、候选确认后才确认的突破、完全在父跨度外的段；
- 普通 center 的完整包含、部分越界和晚确认；
- higher-center extension 结束段等于候选段、确认时间早于/晚于候选确认。

新增组合矩阵加强了边界，但并未覆盖所有双向组合与所有 segment/pen provenance 组合；例如向下跨界段的 pen-endpoint-only 极值与多个边界条件组合仍缺少直接对照。当前实现看起来遵循冻结规则，但测试集尚不足以证明所有组合。

### Disposition

**NEST-001 保持 Coverage Gap / Needs Verification。** 不将“组合矩阵通过”解释为理论正确性证明，也不因规则已冻结就关闭实现验证。

## 7. BT-005 — auto limit table incomplete / incorrect for IPO windows（P2 Confirmed）

### Rule basis

This is a market-microstructure/backtest engineering rule, not a Chan-theory rule.

The current official exchange materials state:

- Shanghai Stock Exchange 2026 main-board risk disclosure: main-board IPO shares have no price-limit restriction during the first five trading days after listing; steady-state main-board limit is 10%.
  https://www.sse.com.cn/lawandrules/guide2025/hyznlc/c/c_20261116_10837893.shtml
- Shenzhen Stock Exchange investor education: main-board IPO shares have no price-limit restriction during the first five trading days, then 10%.
  https://www.szse.cn/www/investor/knowledge/t20230308_599141.html
- Beijing Stock Exchange investor education: 30% limit generally, but no limit on the first listing trading day.
  https://www.bse.cn/qt/200025234.html

### Code evidence

chanview/backtest.py::limit_pct_for_code applies listing_trading_days <= 5 only to prefixes 300/301/688/689 (ChiNext/STAR). Main-board codes fall through to 10% regardless of listing age. The function docstring explicitly says main-board IPOs keep the 44%/36% first-day cascade, which is stale against current post-registration exchange rules.

Concrete deterministic counterexample from the branch logic:

- limit_pct_for_code("600000", listing_trading_days=1) returns 0.10;
- limit_pct_for_code("002466", listing_trading_days=3) returns 0.10.

Both are main-board code shapes, for which the official exchange rules state the first five trading days after IPO listing have no price-limit restriction. Beijing listing-day exemption is also not represented in the helper.

### Public entrypoint limitation

run_generic accepts is_st and listing_trading_days, but:

- CLI backtest --limit-pct auto exposes no flags for either field and calls run_and_save without them;
- /api/backtest does not parse/pass either field;
- multilevel_backtest has no corresponding parameters and therefore cannot forward them.

Consequently the advertised auto mode cannot correctly select the main-board IPO exemption, and public CLI/API/multilevel paths cannot supply ST or listing-age metadata. The unit test calls limit_pct_for_code directly for selected growth/STAR examples, but it does not cover main-board IPO days or public-entrypoint propagation.

### Impact and required verification

When limit_pct="auto" is used for a main-board IPO within its first five trading days, the executor may incorrectly block a fill at a computed 10% limit. This changes backtest trades and results. Required repair/acceptance:

1. Model the applicable IPO no-limit window for main-board and Beijing Board as well as ChiNext/STAR, according to the intended historical rule set;
2. provide trustworthy listing-date/trading-day and ST status inputs through single-level CLI/API and multilevel paths, or clearly scope auto mode to steady-state securities and remove unsupported claims;
3. add helper and end-to-end CLI/API/multilevel tests for main-board IPO day 1/5/6, ChiNext/STAR day 5/6, Beijing listing day 1/day 2, and ST cases;
4. retain explicit numeric override and None semantics.

**BT-005 is Confirmed P2.** This Finding is based on current exchange rule sources and a direct code-path mismatch, not on a Chan-theory interpretation.

## 8. Other CR-033 gate review

### Point-in-time adjustment helpers

point_in_time_factors and apply_point_in_time_adjustment are standalone helpers. They are not wired into the default execution-price path, consistent with the response's statement that this submission does not change default backtest adjustment behavior. Their existence must not be described as proof that current default backtests already use point-in-time execution prices. The test covers later factor-date extension, but not a vendor's historical adjusted-series restatement/provenance. This remains a documented limitation, not a newly confirmed production defect in this round.

### H2 measurement

The new test runs recursive.diff_report on the pinned 002466 30m-derived sample and synthetic daily sample and checks report invariants/non-vacuity. It does not assert exact measured counts or preserve a machine-readable measurement artifact. CR-025 explicitly keeps H2 isolated from production signals and APIs; no production integration was found in the inspected changes. The isolation decision is respected. The measured figures remain implementer-reported observations, not independently frozen algorithmic conclusions.

## 9. Exact-SHA Actions evidence

- Workflow: ChanView Review Tests
- Run ID: 53160215324
- Event: push
- Head SHA: 7ef73d233c3fc04d97e8e0a57ee6c45c4c5f1c5f
- Status/conclusion: completed / success
- Test job: 164618855624 — completed/success
- CR-006 job: 164618855521 — completed/success

Reviewer independently inspected both job logs:

- Both jobs checked out the exact requested full SHA and printed the matching git rev-parse HEAD.
- Focused command:
  python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py
  → **33 passed in 0.40s**.
- Full command:
  python -m pytest -q --junitxml=results-full.xml
  → **90 passed in 3.08s**.
- CR-006 reproduction command executed; pinned fixture hashes and before/after results matched; final output **RESULT: MATCH**.

Reviewer did not run local pytest. This round's test evidence is exact-SHA remote CI, independently inspected from job logs. The suite passing verifies the checked-in tests, not untested trading-rule cases or all theoretical combinations.

## 10. Three-pass self-audit

### Pass A — Rule and scope
- CR-022/023/024/025/026/027 user decisions re-read and applied.
- BT-005 categorized as market/backtest rule correctness, not Chan theory.
- Official exchange rule pages checked; stale first-day cascade claim not accepted.
- NEST-001 remains a coverage gap, not a confirmed theory violation.

### Pass B — Code and execution
- Re-traced clearFailedLoad → load error branch, actual /api/multi handler/cache fallback, level diagnostics, _find_causal_signal_in_span, limit resolver, run_generic, CLI, API and multilevel call paths.
- Inspected actual test assertions and exact-SHA Actions job logs.
- No reviewer-local pytest or browser session was run.

### Pass C — Consistency and falsifiability
- UI-001/API-001 status changes are supported by new tests and exact-SHA CI.
- NEST-001 remains open because remaining combination coverage is not complete.
- BT-005 has a concrete helper counterexample and current official rule mismatch.
- BT-003 remains verified under the user-frozen DEFER rule; no stale CANCELLATION status carried forward.
- H2 remains isolated; PIT helper is not misrepresented as default production behavior.

## 11. Conclusion and next actions

1. Mark UI-001 Fixed/Verified at 7ef73d2 within the tested stale-chart clearing scope.
2. Mark API-001 Fixed/Verified at 7ef73d2 within the per-level diagnostics/cache fallback scope; live provider availability remains separately unverified.
3. Keep NEST-001 Coverage Gap / Needs Verification.
4. Add BT-005 Confirmed P2 to the living index and request an implementation response with IPO-window and metadata propagation fixes.
5. Do not change product code as Reviewer.
