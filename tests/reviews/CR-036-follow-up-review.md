# ChanView 独立跟进审查（CR-036）

- Review ID：CR-036
- 日期：2027-01-02
- Reviewer：ChatGPT（独立审查）
- Branch：develop
- develop HEAD at review start：`3cffe0caeec4254f7c00c06b9383ab1dceb5d840`
- Code-under-review：`3cffe0caeec4254f7c00c06b9383ab1dceb5d840`
- Review-artifact HEAD at review start：`3cffe0caeec4254f7c00c06b9383ab1dceb5d840`
- Review type：CR-034/CR-035 implementation follow-up and independent verification
- Reviewer product/source/test/spec changes：none

## 1. Scope and conclusion

本轮复核 Opus 对 BT-005、BT-006 的修复，以及 NEST-001 新增向下组合测试。重新读取 REVIEW-PROTOCOL、REVIEW-BASELINE、REVIEW-INDEX、CR-035、CR-036-response、specs/chan108-v1.md §§11.5–11.7，并检查目标 SHA 的 backtest.py、cli.py、server.py、multilevel.py、models.py、tests/test_v2.py 与 Actions workflow/artifact。

结论：

1. **BT-006：Fixed/Verified（限定范围）**。执行轴每根 bar 现在使用前一交易日最后收盘价；同日参考价固定。新增测试包含盘中跌停卖出、涨停买入镜像及日线回归。目标 SHA 的 Actions 全量测试报告 94 passed、0 failures、0 errors、0 skipped。未验证真实交易所撮合、特殊价格申报区间或非标准时间序列。
2. **BT-005：原有主要逻辑已修复，但公开 API 入口仍缺独立运行级回归证据，状态为 Needs Verification（不标 Verified）**。板块 IPO 免限窗口、非法上市日龄校验、CLI 单级/多级透传及 multilevel helper 传递均已检查；但新增测试函数声称覆盖 API，实际没有调用 `/api/backtest` handler。server.py 的单级/多级传递目前只有静态调用链证据。
3. **NEST-001：仍为 Coverage Gap / Needs Verification**。新增向下跨界、笔端点、等号、未确认、晚确认组合测试已存在，且测试构造的 segment span 与 pen provenance 可对应；但它只直接调用内部 helper，尚未证明真实生产构造路径在所有双向组合下都生成正确 provenance 并得到正确否证结果。不能据此关闭。
4. UI-001、API-001 维持 CR-034 的限定范围结论，本轮未重新扩张验证范围。

## 2. Repository reconstruction

- 目标 SHA 与本轮开始时 develop HEAD 均为 `3cffe0caeec4254f7c00c06b9383ab1dceb5d840`。
- 该提交的父提交为 `a4acea5b8e495a75ef55879298f2aa519ccf5478`；提交包含 `chanview/backtest.py`、`chanview/cli.py`、`chanview/server.py`、`tests/test_v2.py` 与 CR-036 response/index 文档变更。
- Opus response：`tests/reviews/CR-036-response.md`。其 94 passed 是实现方报告；Reviewer 独立检查 Actions 结果后确认相同全量测试数。
- 未修改源码、测试、规格或配置；本报告及 REVIEW-INDEX 为唯一审查文档改动。

## 3. BT-005 — IPO windows and metadata propagation

### Evidence

`chanview/backtest.py::limit_pct_for_code` 现按主板、创业板/科创板、北交所分支处理：
- 主板及创业板/科创板：上市交易日 1–5 返回 None；
- 北交所：上市交易日 1 返回 None；
- ST 仅将主板常态 10% 改为 5%；
- listing_trading_days 为 bool、非整数、0 或负数时抛 ValueError。

`resolve_limit_pct` 将元数据传给 helper；`run_generic` 解析 auto 时使用该元数据；`multilevel_backtest` 将 is_st/listing_trading_days 继续传入 run_generic。CLI 单级与多级调用均传递两个参数。server.py 的 /api/backtest 也解析并传递两个参数，单级和多级分支均已静态追踪。

新增 `test_cr036_bt005_ipo_windows_and_validation` 覆盖主板 day1/5/6、创业板/科创板 day5/6、北交所 day1/2、ST 与非法输入。新增 `test_cr036_bt005_entrypoints_propagate_metadata` 实际断言 CLI 单级/多级参数透传，并检查 multilevel_backtest 签名及 run_generic profile。

### Residual evidence gap

`test_cr036_bt005_entrypoints_propagate_metadata` 的注释提到 API handler，但测试正文没有构造或调用 `/api/backtest` handler，也没有断言 query 参数在 handler 内到达 run_generic/multilevel_backtest。因此，API 入口只完成静态代码追踪，没有运行级测试证据。

此外，`listing_trading_days=None` 当前明确采用常态板块限制。该策略已写在 docstring，但调用者若启用 auto 而实际上市日龄未知，系统仍会按成熟股票计算；本轮不把它升级为新缺陷，因为当前规则并未要求 unknown 必须拒绝，但应在产品/API 层明确提示此假设，避免把未知误认为已确认成熟。

### Disposition

BT-005 不再维持原先“IPO 免限价 helper 完全错误”的整体结论；该部分已有代码和测试证据。Finding 保持 **Needs Verification**，仅剩 API handler 的运行级透传证据，以及 unknown listing age 的产品语义提示待确认。要求增加单级和 multilevel API handler 测试，分别验证 is_st 与 listing_trading_days 到达最终回测调用。

## 4. BT-006 — previous trading-day close

### Evidence chain

- Rule basis：CR-035 已引用上交所 2026 规则第 3.3.13 条，日涨跌幅价格以“前收盘价”为基准；这里不是同一交易日上一根盘中 bar 的 close。
- Code：`prev_trading_day_closes(bars)` 按日期变化时保存前一交易日最后一根 bar 的 close，并为同日每根 bar 返回固定参考价；`causal_execute_events` 在调用 `_exec_price` 时使用该参考数组，不再使用 `eb[i-1].close`。
- Tests：`test_cr036_bt006_prev_trading_day_close_blocks_intraday_limits` 断言参考序列跨同日 bars 固定，覆盖跌停卖出、涨停买入镜像和日线回归。
- CI：Actions run `53304875435`，event=push，head SHA 精确等于目标 SHA。test job 与 cr006-reproduce job 均 completed/success。下载并检查 artifact `chanview-review-test-results`（ID `18468386851`）中的 JUnit XML：focused 33 tests、full 94 tests，均 0 failures、0 errors、0 skipped。

### Scope limitation

该 helper 假设 bars 已按时间排序，且以 `time[:10]` 识别交易日。常规生产链经过排序清洗，当前调用链满足预期；本轮没有验证外部直接调用者传入乱序 bars、跨时区时间字符串或盘中异常停牌数据。也没有真实撮合/实盘验证。

### Disposition

**BT-006 Fixed/Verified（限定范围）**。保留上述输入有序及市场微观结构边界，不扩张为完整交易所撮合模型已验证。

## 5. NEST-001 — downward provenance matrix

新增 `test_cr036_nest001_downward_combinatorial_matrix`，直接调用 `_find_causal_signal_in_span`，覆盖：
- 跨界段谷底仅在父跨度外：候选存活；
- 跨界段窗口内 pen endpoint 严格跌破父极值、窗口内 bars 未跌破：候选被否证；
- endpoint 等于父极值：候选存活；
- 段未确认：候选存活；
- 段确认晚于候选确认：候选存活。

复核 Segment/Pen dataclass 字段映射后，新增 fixture 的 segment chart span、pen index 范围及 pen endpoint chart indices 可形成跨界结构；没有发现先前可能误判的字段错位问题。

但测试仍然是人工构造 Analysis/Segment/Pen 后直接调用 helper；它没有从真实 K 线经生产分析器生成相应段/笔，再验证来源归属、确认时间与最终 nesting 链。它也没有覆盖所有跨界位置（段起点跨界、段终点跨界、双端跨界）、重复端点、同一窗口内多笔竞争及多段顺序组合的完整笛卡尔矩阵。因此仍是覆盖增强，不是全面验收。

**Disposition：NEST-001 继续 Coverage Gap / Needs Verification。** 下一步应将边界组合补成生产路径集成测试，并提供正控制、反向镜像及负控制。

## 6. Actions evidence and execution limits

- Workflow：ChanView Review Tests
- Run ID：`53304875435`
- Event：push
- Target SHA：`3cffe0caeec4254f7c00c06b9383ab1dceb5d840`
- Jobs：test `165078721079` success；cr006-reproduce `165078721407` success。
- Workflow YAML 明确 checkout requested SHA、执行 SHA equality check；focused 命令为 `python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py`；full 命令为 `python -m pytest -q --junitxml=results-full.xml`。
- JUnit artifact 独立检查：focused 33 passed；full 94 passed；均 0 failures/errors/skips。
- Reviewer 未在本地运行 pytest；CI 是 GitHub-hosted runner 的远程测试，不应描述为 Reviewer-local test。
- CR-006 job 成功，但本轮未读取其完整日志，不在本报告扩张其复现输出结论。

## 7. Three-pass self-audit

### Pass A — Rule and scope
- BT-005/BT-006 属于交易制度与回测工程约束，不是缠论原文理论规则。
- NEST-001 按 specs/chan108-v1.md §11.5 冻结规则判断，保留 Coverage Gap 与实现缺陷的区别。
- 没有将缺测试直接升级为 Confirmed 实现错误。

### Pass B — Code and execution
- BT-005 追踪 helper → resolver → run_generic → multilevel_backtest，并检查 CLI/API 单级/多级调用。
- BT-006 追踪 previous-session reference → causal_execute_events → _exec_price，并核对测试实际断言。
- NEST-001 核对 dataclass 字段顺序、segment span 与 pen provenance，再检查 helper 真实分支。
- 精确 SHA Actions 和 JUnit artifact 已独立检查；Reviewer 本地 pytest 未执行。

### Pass C — Consistency and falsifiability
- BT-005 原缺陷已部分修复；未因实现方将其标记 FIXED 而直接关闭，保留 API runtime evidence gap。
- BT-006 具备对称反例、日线回归及精确 SHA 全量测试证据，限定范围关闭。
- NEST-001 新增测试有效增强向下覆盖，但不等于生产路径完整组合验收。
- UI-001/API-001 不因本轮未重测而扩张或撤销 CR-034 结论。

## 8. Conclusion and next actions

1. Opus 补充 `/api/backtest` 单级与 multilevel handler 级透传测试；覆盖 is_st、listing_trading_days、非法值响应。
2. 明确 listing_trading_days 未知时启用 auto 的用户可见提示/限制策略；不要让 unknown 被误解为已确认成熟。
3. NEST-001 继续补生产分析器路径下的双向跨界 provenance 集成测试。
4. BT-006 可在当前限定范围标记 Fixed/Verified。
5. 本轮未修改任何产品源码、测试、规格或配置。
