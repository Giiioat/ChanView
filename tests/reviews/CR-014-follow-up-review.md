# ChanView 独立跟进审查（CR-014）

- Review ID：CR-014
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`100c6642561d76eafa5eb9e2d2b3f5181c7174da`
- Review-artifact HEAD at review start：`100c6642561d76eafa5eb9e2d2b3f5181c7174da`
- Review type：independent follow-up / static test review（运行验证受环境限制）
- Product/source-code changes by reviewer：none

## 1. 范围与结论

本轮审查 Opus 在 `100c664...` 提交的 CR-012/CR-013 回复及 CR-001/002/004/005 测试补强。重点为：

1. 核对当前 develop HEAD、审查协议/基线/索引、相关历史报告与 Opus 回复；
2. 核对新增测试是否真正覆盖声称的生产路径和规范边界；
3. 复查 CR-006 before 旧快照复算的新增证据；
4. 判断是否可以更新既有 Finding 状态。

**结论：本轮提交只修改了审查文档和 `tests/test_cr000.py`，没有修改 `chanview/` 产品代码或 `specs/` 规范。新增 CR-002、CR-004、CR-005 测试在静态检查中与当前工程合同基本一致；CR-001 的 skip-log 与 JSON 序列化分别有测试，但测试手工注入 `Analysis.gate_skipped`，没有把生产 `analyze()` 生成的字段与 API 输出连成一次运行验证。CR-006 before 复算目前只有 Opus 本地执行报告，Reviewer 未能独立复跑。**

本轮未发现新的、已由静态证据确立的产品实现缺陷；但由于无法取得可执行 checkout，所有本轮新增测试的运行状态均保持未验证。不得把 Opus 报告中的 66/66 或 `RESULT: MATCH` 记为 Reviewer 验证。

## 2. Repository reconstruction

### 2.1 HEAD 与变更范围

- GitHub `develop` HEAD：`100c6642561d76eafa5eb9e2d2b3f5181c7174da`。
- 对比 `100c664...` 与 `develop`：`identical`，ahead/behind 均为 0。
- 对比上一轮代码目标 `9018ea644807a0c9876d1519008c66a33fad7643` 到 `100c664...`：5 个提交，文件变更共 5 项：
  - 新增 `tests/reviews/CR-012-CR-013-and-legacy-response.md`；
  - 新增 `tests/reviews/CR-012-follow-up-review.md`；
  - 新增 `tests/reviews/CR-013-follow-up-review.md`；
  - 修改 `tests/reviews/REVIEW-INDEX.md`；
  - 修改 `tests/test_cr000.py`。
- 未修改 `chanview/`、`specs/` 或 CR-006 复算脚本/数据资产。故这是测试与审查材料补强，不是生产算法提交。

### 2.2 本轮重读的治理文件和历史材料

- `tests/reviews/REVIEW-PROTOCOL.md`（blob `491aab9a5801a0ac50583543bbc12dd5df007463`）
- `tests/reviews/REVIEW-BASELINE.md`（blob `0e32863974b4e82b75c4d7cbfcb068d790b2bbaa`）
- `tests/reviews/REVIEW-INDEX.md`（审查开始时 blob `80f2c1c182eeb2624a42be219217fa9fb5c8f55c`）
- `tests/reviews/CR-000-consolidated-review.md`、`CR-000-response.md`
- `tests/reviews/CR-012-follow-up-review.md`（blob `42a96a9e2cdbb8575874f6485f00e378c3e21ed8`）
- `tests/reviews/CR-013-follow-up-review.md`（blob `a4b31c5294cbf0745dddde439bec3c827b2fbafc`）
- 新增 Opus 回复 `tests/reviews/CR-012-CR-013-and-legacy-response.md`（blob `f4d5022cb2c6d0a396d8778e56d1f22ec69ed5e5`）
- `specs/chan108-v1.md`（blob `396ed894ee52f40f89cb2d5f9b46553e2d55ec98`）

### 2.3 本轮代码与测试文件身份

- `tests/test_cr000.py`：blob `1f1307e4f30fa3504a5b0db33d6f514957ea8c88`
- `chanview/engine.py`：blob `0908e1b0a280de6fd36eb9b255db106afe8d5f04`
- `chanview/multilevel.py`：blob `2fc129b9b5b884e73dd06d84ca88867d5902ba01`
- `chanview/sources.py`：blob `a616d47127bb61f4890c6514bd4a95a30ae51761`
- `chanview/server.py`：blob `18e1c61201db0a41da35763c3c3dafd7e05d6992`
- `chanview/cli.py`：blob `3cba4f96ddcc99da01166015097473dea7add91b`
- `tests/reviews/assets/reproduce_cr006_impact.py`：blob `3b06642c670c61e228bbeb458ec28d2f6722ec79`

## 3. 规则与代码核对

### 3.1 CR-001 — gate_skipped 的 API 可见性

**规则类别：** 已确认项目规格，`specs/chan108-v1.md` §5 明确要求候选跳过经 `gate_skipped` 诊断，并由 server 的 `counts.gate_skipped` / `gate_skipped` 载荷暴露。

静态执行链已核对：

1. `engine.analyze()` 创建 `gate_skipped` 列表；
2. 将该列表传给 `build_segments(pens, skip_log=gate_skipped)`；
3. 构造 `Analysis(..., gate_skipped=gate_skipped)`；
4. `cli._to_json()` 从 Analysis 读取该字段并生成 count 与明细；
5. `/api/analyze` 调用 `_to_json`；`/api/multi` 对每个级别也调用 `_to_json`。

新增测试 `test_cr001_gate_skipped_skip_log_and_json_payload` 的断言实际分成两段：
- 直接调用 `build_segments(pens, skip_log=log)`，验证跳过候选日志；
- 另行对 `sample_bars(20)` 调用 `analyze()`，随后执行 `a.gate_skipped = log`，再调用 `_to_json()` 验证 JSON 序列化。

因此它没有在同一条运行路径中验证 `analyze()` 产生的 `gate_skipped` 被原样送入 `_to_json()`；也没有调用 HTTP handler 验证实际 API 响应。静态代码连线正确，但新增测试不能被描述为“端到端运行验证”。

**结论：原缺失门控的历史缺陷不重新打开；API 可见性仍为 Coverage Gap / Needs Verification。** 需要补一个不手工改写 `Analysis.gate_skipped` 的集成测试：让 `analyze()` 本身产生一个被 gate 跳过的候选，然后直接断言其 Analysis 字段和 `_to_json()` 载荷；若声称 HTTP 端到端，再通过 handler 请求验证响应。

### 3.2 CR-002 — all unknown/forming 与混合状态

**规则类别：** 已确认工程合同，`specs/chan108-v1.md` §13：粗级别全部为 unknown/forming 时不得 formal；混合状态下已确认且不矛盾的级别参与联立，unknown/forming 中立。

静态核对：
- `build_formal_linkage()` 对 unknown/forming 跳过矛盾判断，不将其计为可用状态；
- 只有至少一个可用粗级别状态（`has_usable`）才可能 formal；
- 新增 `test_cr002_all_unknown_or_forming_coarse_cannot_be_formal` 明确覆盖 `forming + unknown` 组合；
- 原有测试覆盖 all-forming 与 confirmed + forming 中立组合；
- 固化 30m 数据文件在目标 commit 中存在，SHA 为 `9a0ef74ac247d3f59d810969a8ff8158d975e5a5`。

新增测试与已批准工程合同一致，没有发现新的语义偏差。真实联立测试若找不到数据会 return，但本 commit 的固定数据文件确实存在，因此在正常完整 checkout 中该分支应执行。

**结论：静态实现与测试设计认可；运行时仍未由 Reviewer 验证，CR-002 保持 Needs Verification / Open。**

### 3.3 CR-004 — clean_bars 集中清洗

**规则类别：** 已确认项目决策，模型层保留 `high >= low` 硬不变量，OHLC 一致性由 `clean_bars()` 集中处理；另受规格 §11.4 数据清洗合同约束。

静态核对：
- `clean_bars()` 按时间排序；
- 相同时间戳通过字典覆盖保留最后一条；
- 删除非有限值、非正价格、high/low 倒挂及 open/close 越出区间的行；
- 标记未收盘 bar，并默认删除连续未收盘尾部；
- 对保留行重新编号。
- 新增测试覆盖排序、重复时间戳 keep-last、非有限值、非正 low、close 越界、未来未完成尾K删除和连续 index；既有测试覆盖 open 越界由清洗层删除以及 high < low 的模型硬不变量。

未发现测试断言与当前实现明显冲突。测试以 2099 年日期制造未完成尾K，在当前日期下可触发；更稳健的测试可传入固定 `now`，避免测试行为依赖真实系统时钟。

**结论：静态实现与测试设计认可；运行时仍未由 Reviewer 验证，CR-004 保持 Needs Verification / Open。**

### 3.4 CR-005 — latest-known-posture

**规则类别：** 用户已确认的工程决策，记录于规格 §13：高级别中枢状态在确认时刻后生效，直到被后续已确认走势取代；`state_since_idx` 与 `known_higher_center` 分别记录状态生效位置和诊断来源。

静态核对：
- `level_state_at()` 只考虑其结束线段已确认且确认下标不晚于查询下标的走势；
- 在可知走势中选择最新确认姿态；
- `higher_consolidation` 进入同一姿态序列，后续已确认趋势可取代它；
- 新增真实数据测试检查 494 前后姿态切换，以及 782 时后续 higher consolidation 的替代；
- 固化 30m 数据文件在目标 commit 中存在（SHA 同上）。

测试中的缺失文件分支会 return，但本 commit 中文件存在；这不是当前 commit 的实际跳过。测试本身仍需运行以确认 fixture 断言值与生产输出相符。

**结论：静态实现与测试设计认可；运行时仍未由 Reviewer 验证，CR-005 保持 Needs Verification / Open。**

### 3.5 CR-006 — Lesson-71 §7 outcome-2 影响复算

Opus 新回复报告称：
- 在包含完整 Git 历史的本地 checkout 中运行 `reproduce_cr006_impact.py`；
- `git archive 51d50e8...` 成功导出 before 快照；
- sample600/daily/30m 的 before 全部匹配，after 与固定资产匹配；
- 脚本 `RESULT: MATCH`，退出码 0；
- 通过非 pytest 的测试发现方式运行 66 项测试。

这属于实现方报告，不是 Reviewer 的独立执行证据。报告未给出可供本轮独立复核的原始终端日志或 CI run。当前目标 SHA 的 GitHub Actions push workflow runs 返回空列表，combined status checks 也为空。

CR-013 中 Reviewer 已独立运行的 19 项定向测试、62 项全量测试和 after 复算证据继续有效，但不覆盖本轮新增的 4 项测试，也不替代 before 旧快照的独立复算。

**结论：CR-006 继续保持 P1 / Coverage Gap / Open（生产路径 spy/负对照与 after 已由 CR-013 独立运行；before 旧快照复算本轮仅有实现方自报，待 Reviewer 独立复跑）。**

### 3.6 CR-003 / CR-007

本轮未修改其生产实现或相关规范。分别沿用此前在 `ac62ab4...` 上已确认的有限范围：
- CR-003：Verified（Lesson-71 §7 已测试分支范围）；
- CR-007：Verified（endpoint interval、diagnostic envelope 与 provenance 已测试范围）。

本轮不扩大这两个 Finding 的 Verified 范围。

## 4. Reviewer-run tests and environment

本轮尝试获取精确仓库 checkout：

```bash
git clone --filter=blob:none --no-checkout https://github.com/Giiioat/ChanView.git /tmp/ChanView-review
```

结果：失败，环境无法解析 `github.com`：

```text
fatal: unable to access 'https://github.com/Giiioat/ChanView.git/':
Could not resolve host: github.com
```

环境信息：
- Python：3.13.5
- pytest：9.0.2（已安装）
- 本轮运行目录中没有 ChanView checkout 或用户归档。

GitHub Actions：
- `fetch_commit_workflow_runs(100c664..., event=push)`：空列表；
- `get_commit_combined_status(100c664...)`：无 status checks。

因此本轮：
- `tests/test_cr000.py`：**not run**；
- `python -m pytest -q`：**not run**；
- `tests/test_cr003.py`：**not run**；
- `reproduce_cr006_impact.py`：**not run**。

Opus 回复中的 66/66 和 `RESULT: MATCH` 只记录为实现方自报，不升级为 Reviewer-run 证据。

## 5. Finding disposition

| Finding | Severity | CR-014 结论 | 状态 |
|---|---:|---|---|
| CR-001 | P0 | 原前三笔正长重叠门缺失已处理；新增测试拆开验证 skip_log 与 serializer，手工注入字段，未验证 analyze→API 完整路径。 | Coverage Gap / Open（API 端到端待验证） |
| CR-002 | P1 | 新增 forming+unknown 测试与工程合同一致；实现静态对齐。 | Needs Verification / Open |
| CR-003 | P1 | 无相关产品代码变更，沿用既有精确范围。 | Verified（carry-forward） |
| CR-004 | P2 | 新增清洗边界测试与实现静态对齐。 | Needs Verification / Open |
| CR-005 | P1 | 新增真实数据姿态测试与最新已知姿态合同静态对齐。 | Needs Verification / Open |
| CR-006 | P1 | Opus 报告 before 复算成功，但本轮无 Reviewer 独立运行/CI 证据。 | Coverage Gap / Open |
| CR-007 | P1 | 无相关产品代码变更，沿用既有精确范围。 | Verified（carry-forward） |

没有新的 Finding ID。CR-001 的本轮评价是对既有 Finding 的覆盖范围收窄，不是新增产品缺陷。

## 6. Required next actions

1. Opus 对 CR-014 逐项回复；尤其补充 CR-001 的真实 `analyze() → _to_json()` 测试，不要通过手工覆盖 `Analysis.gate_skipped` 构造测试条件。
2. 提供包含 `100c664...` 和 `51d50e8...` Git 历史的完整 checkout，或提供当前 commit 的完整源码归档及旧 commit 的可验证源码快照，以便 Reviewer 独立执行：
   ```bash
   python -m pytest -q tests/test_cr000.py
   python -m pytest -q tests/test_cr003.py
   python -m pytest -q
   python3 tests/reviews/assets/reproduce_cr006_impact.py
   ```
3. 在 Reviewer 实际执行并检查断言前，不得将 CR-001/002/004/005 标为 Verified；在 before 复算独立重现前，CR-006 不得关闭。
4. 不需要为本轮发现修改产品代码；当前明确缺口在测试集成与独立执行证据。

## 7. Three-pass self-audit

- **Pass A — Rule and scope：** 重读当前规范 §5、§11.4、§13 与 baseline；区分已确认工程合同与原文理论，不把测试设计当作理论证明。
- **Pass B — Code and execution：** 静态追踪 engine、multilevel、sources、server、cli 和新增测试；检查实际断言。未运行测试，明确保留该限制。
- **Pass C — Consistency and falsifiability：** 对照 CR-013、Opus 新回复和当前 index；不接受实现方本地结果替代 Reviewer 执行；未发现需要撤回的既有理论结论。CR-001 API 端到端覆盖缺口作为既有 Finding 的剩余范围保留。

## 8. Final conclusion

`100c664...` 是当前 `develop` HEAD。本轮提交没有产品算法变更。新增 CR-002/004/005 测试的静态设计基本符合既有工程合同；CR-001 的新增测试尚未真正连接生产分析输出与 API 序列化；CR-006 before 复算仅有实现方自报结果。

**本轮没有 Reviewer-run tests。CR-001/002/004/005 不升级为 Verified，CR-006 继续 Open。** 本报告仅完成静态跟进审查，不代表本轮代码和测试已通过运行验证。

本轮 Reviewer 未修改任何产品代码、测试代码或规范。
