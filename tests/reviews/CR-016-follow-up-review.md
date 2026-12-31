# ChanView 独立跟进审查与测试验证（CR-016）

- Review ID：CR-016
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`249a4c9a7b96aca33c6cca5480591ce4ca33766b`
- Review-artifact HEAD at review start：`8c3582373bb361ff4e4ec8b6717495a879ecce9a`
- Review type：independent follow-up review + exact-SHA remote test verification
- Product/source-code changes by reviewer：none

## 1. Scope and conclusion

本轮按 `REVIEW-PROTOCOL.md` 复核 Opus 对 CR-014/CR-015 的落实，并首次使用新建 GitHub Actions 工作流对精确 commit 执行测试。范围：

1. 核对当前 `develop` HEAD、协议、基线、索引、CR-014/CR-015 回复及相关历史报告；
2. 核对目标 commit 相对上次代码审查快照的变更范围；
3. 审查 CR-001 真链路测试、CR-004 固定时钟测试及 Actions 工作流；
4. 独立读取 Actions run 的元数据、两个 job 的步骤和原始日志，并下载检查 JUnit XML；
5. 独立检查 CR-006 before/after 复算日志及其余既有 Finding 的测试断言；
6. 按实际证据更新稳定 Finding 状态。

**结论：目标 commit 的定向测试 33/33、全量测试 67/67 均通过，0 failures、0 errors、0 skipped；CR-006 before/after 复算脚本退出 0，输出 `RESULT: MATCH`。CR-001、CR-002、CR-004、CR-005 的本轮运行证据已补齐；CR-006 原有三项 coverage gap 的关闭条件均已满足。**

状态更新（限定于下文证据范围）：
- CR-001：Verified（`analyze → _to_json → /api/analyze handler` 载荷链；不声称真实 TCP socket 测试）。
- CR-002：Verified（已确认的 formal-linkage 工程合同及被测组合）。
- CR-003：Verified（既有结论延续；本轮相关测试也包含在全量 67 项中）。
- CR-004：Verified（Bar 硬不变量与 clean_bars 集中清洗边界）。
- CR-005：Verified（latest-known-posture 合同，合成及固定真实数据用例）。
- CR-006：Verified（coverage gap closed：结局2生产路径可观察效果、等号镜像、before/after 复算均有独立证据）。
- CR-007：Verified（既有结论延续；本轮全量套件再次包含对应测试）。

这些 Verified 仅覆盖各 Finding 表述和实际断言，不代表对全部缠论理论、全部行情数据或所有运行环境作全面正确性背书。

## 2. Repository reconstruction and commit boundary

### 2.1 Current branch and reviewed code identity

- 审查开始时 GitHub `develop` HEAD：`8c3582373bb361ff4e4ec8b6717495a879ecce9a`。
- 该 HEAD 的父提交是代码/测试提交 `249a4c9a7b96aca33c6cca5480591ce4ca33766b`。
- HEAD `8c358237...` 只回填/更新 `tests/reviews/CR-014-CR-015-response.md` 与 `tests/reviews/REVIEW-INDEX.md`，属于 review-documentation commit；不是新的产品或测试代码变化。
- 本轮精确代码审查目标和 Actions 实际 checkout SHA 均为 `249a4c9a7b96aca33c6cca5480591ce4ca33766b`。

### 2.2 Changes in the target code commit

GitHub commit API 对 `249a4c9...` 的变更清单为：

- 新增 `.github/workflows/chanview-review-tests.yml`；
- 修改 `tests/test_cr000.py`；
- 新增 `tests/reviews/CR-014-CR-015-response.md`；
- 修改 `tests/reviews/REVIEW-INDEX.md`。

未修改 `chanview/` 产品实现或 `specs/` 规范。因此本轮属于测试覆盖和执行基础设施增强；没有新的生产算法实现提交。CR-014 原先的 CR-001 API 可见性测试缺口由测试代码补强，而不是生产逻辑变更。

### 2.3 Governance documents re-read

本轮读取：
- `tests/reviews/REVIEW-PROTOCOL.md`（含 §11 Remote CI execution）；
- `tests/reviews/REVIEW-BASELINE.md`；
- 当前 `tests/reviews/REVIEW-INDEX.md`；
- `specs/chan108-v1.md`；
- `CR-014-follow-up-review.md`、`CR-015-testing-infrastructure.md)、`CR-014-CR-015-response.md`；
- CR-006、CR-007、CR-013 相关报告/回复；
- `tests/test_cr000.py`、`tests/test_cr003.py` 与相关实现消费者。

原文理论裁决没有在本轮重新提出；本轮对 CR-006 的检查按此前已核对的第 71 课第 7 段规则和已批准项目裁决核验测试覆盖，不将工程规则伪称为原文逐字公式。本轮未重新检查原始 PDF 扫描件。

## 3. GitHub Actions workflow review

目标 SHA 中的 `.github/workflows/chanview-review-tests.yml`：

- 以 `workflow_dispatch` 手动触发，要求输入完整 commit SHA；
- 两个 job 均使用 `actions/checkout@v4`，`ref: ${{ inputs.commit }}`、`fetch-depth: 0`；
- 均通过 `git rev-parse HEAD` 与输入 SHA 比较，不一致即失败；
- Python 3.11；
- `test` job 安装 pytest，执行定向测试、全量测试，并以 `if: always()` 上传 JUnit XML；
- 独立的 `cr006-reproduce` job 执行完整 before/after 复算；历史不可用、数据 hash 不匹配或复算不完整时脚本非零退出。

**工作流审查结论：**配置与 CR-015 的核心要求一致。两个 job 都单独验证 SHA，历史深度足以导出 before commit，测试报告上传成功。未发现阻止本轮使用的 workflow 缺陷。

非阻断维护提示：当前工作流安装未固定版本的最新 pytest；本次日志记录实际版本为 9.2.0。若后续希望跨时间复现完全相同的测试运行器，可考虑固定 pytest 版本或受控版本范围。Actions 日志中 Node.js 20 deprecation 提示是运行时警告，本次所有 job/step 均成功，不构成本轮测试失败。

## 4. Exact-SHA Actions evidence

### 4.1 Run identity

- Workflow：`ChanView Review Tests`
- Run ID：`52984163437`
- URL：https://github.com/Giiioat/ChanView/actions/runs/52984163437
- Event：`workflow_dispatch`
- Branch：`develop`
- Run head SHA：`249a4c9a7b96aca33c6cca5480591ce4ca33766b`
- Run status/conclusion：`completed / success`
- Python：3.11.18
- pytest：9.2.0
- Runner：Ubuntu 26.04.1

原始 run API 返回的 `head_sha` 与本轮 code-under-review 完全一致。两个 job 日志均显示 checkout ref 为完整 SHA `249a4c9...`，并在 `Verify requested commit` 步骤打印 requested 与 checked out SHA 相同；校验命令成功退出。

### 4.2 Focused test job

- Job：`test`
- Job ID：`164050408465`
- 所有步骤成功：checkout、setup Python、SHA 校验、安装 pytest、定向测试、全量测试、上传 JUnit。

定向命令：

```bash
python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py
```

实际输出：

```text
33 passed in 0.44s
```

全量命令：

```bash
python -m pytest -q --junitxml=results-full.xml
```

实际输出：

```text
67 passed in 0.43s
```

### 4.3 JUnit artifact independently inspected

- Artifact：`chanview-review-test-results`
- Artifact ID：`18336603655`
- ZIP size：2,647 bytes
- SHA-256（GitHub artifact digest）：`d34e13ac81b163fff24a8b4a767d2fa5edfd7b5fa29975eb218022c55306ece6`
- 包含 `results-focused.xml` 和 `results-full.xml`。

Reviewer 下载 ZIP 并解压检查 XML：
- focused：33 tests，0 failures，0 errors，0 skipped；
- full：67 tests，0 failures，0 errors，0 skipped。

JUnit 明细确认本轮相关测试实际在集合中，包括：
- CR-001：`test_cr001_analyze_to_json_chain_and_http_handler`；
- CR-002：all-forming、mixed confirmed+forming、unknown+forming 及 pinned real-series 用例；
- CR-004：Bar hard invariant / cleaning ownership、固定 now 的 dedup/sort/drop 用例；
- CR-005：synthetic lifecycle 与 pinned real-series posture 用例；
- CR-006：outcome 1/2 双方向、outcome-2 restored-pen observable effect、production-path spy/negative control、等号镜像；
- CR-003 与 CR-007 对应的已有回归用例。

### 4.4 CR-006 reproduction job

- Job：`cr006-reproduce`
- Job ID：`164050408844`
- checkout SHA 校验成功；
- `python3 tests/reviews/assets/reproduce_cr006_impact.py` 实际执行并退出 0。

原始日志关键结果：

```text
DATA daily: sha256 match=True
DATA 30m: sha256 match=True
AFTER sample600: ... match_saved_after=True
AFTER daily: ... match_saved_after=True
AFTER 30m: ... match_saved_after=True
ASSETS sample600: ... consistent ...=True
ASSETS daily: ... consistent ...=True
ASSETS 30m: ... consistent ...=True
BEFORE sample600: ... match_saved_before=True
BEFORE daily: ... match_saved_before=True
BEFORE 30m: ... match_saved_before=True
RESULT: MATCH
```

关键点：这次不是只检查 before 资产与 summary 之间的内部一致性；脚本成功从完整 Git 历史导出旧快照 `51d50e8752d782e0e474af5ed5d0ef94331dd56f`，并在子进程中重算三个数据集的 BEFORE 结果。因而 CR-013 留下的“before 旧代码快照无法独立复算”限制已解除。

## 5. Finding-by-Finding reassessment

### CR-001 — first-three-overlap gate visibility

**Rule category:** confirmed project specification, `specs/chan108-v1.md` §5；候选跳过必须通过 `gate_skipped` 诊断，并由 server payload 的 count/detail 暴露。

新测试 `test_cr001_analyze_to_json_chain_and_http_handler` 的实际断言：
1. 20 根合成 bars 经生产 `analyze()`，直接断言 `a.gate_skipped` 包含 `pen_start=0` 的记录；没有手动给 `Analysis.gate_skipped` 赋值；
2. 同一 Analysis 传入生产 `_to_json()`，断言 count 为 1、明细相等且 JSON 可序列化；
3. 调用生产 `server.H.do_GET()` 的 `/api/analyze` 分发路径，断言 HTTP handler status 200，并解析响应体检查 count/detail。

测试仅在 `server._bars_for` 数据源边界注入合成 bars；其后的 `analyze → _to_json → handler response` 为生产路径。JUnit 证实该测试实际执行通过。

**状态：Verified（限定为分析/序列化/API handler 载荷链）。** 未做真实 TCP socket 启动/请求测试；本结论不声称覆盖 socket 层，也不把数据源联网读取纳入本 Finding。

### CR-002 — all unknown/forming and mixed-state formal linkage

**Rule category:** confirmed engineering contract, `specs/chan108-v1.md` §13；全 coarse unknown/forming 不得 formal，混合状态中 unknown/forming 中立，已确认且不矛盾状态可参与。

目标测试覆盖：
- all-forming coarse；
- confirmed trend + forming coarse；
- forming + unknown coarse；
- pinned 30m real-series 的 formal linkage 检查。

固定 CSV `tests/reviews/assets/data/sz002466_30m_sinaraw.csv` 在目标 Git tree 中存在；JUnit XML 明确列出 `test_cr002_real_series_no_all_forming_formal` 且 skipped=0，因此不是因文件缺失提前 return。实现 `build_formal_linkage()` 的 `has_usable` 门控与规格合同一致。

**状态：Verified（限于上述状态组合及测试断言）。**

### CR-004 — Bar invariant and centralized clean_bars validation

**Rule category:** confirmed project decision and `specs/chan108-v1.md` §11.4。模型层保留 `high >= low` 硬不变量；OHLC 区间一致性由 `clean_bars()` 集中处理。

测试现以固定 `now=datetime(2026, 1, 12, 16, 0)` 检查：
- `high < low` 在 Bar 构造层抛出 ValueError；
- open 越界由 Bar carrier 接受、由 `clean_bars()` 删除；
- 合法边界值接受；
- 排序、重复时间戳 keep-last、非有限值、非正价格、close 越界、未完成尾K删除和 index 重排。

JUnit XML 显示两项 CR-004 测试均执行且通过。测试不再依赖当前系统时钟或 2099 年日期。

**状态：Verified（限于模型硬不变量和所列 clean_bars 行为）。**

### CR-005 — latest-known-posture lifecycle

**Rule category:** user-confirmed engineering decision, `specs/chan108-v1.md` §13；高级别中枢确认后生效，直到被后续已确认走势取代，状态需保留生效下标和诊断 provenance。

测试包含：
- synthetic lifecycle：高级别中枢确认前仍 forming；确认后进入 higher_consolidation；后续确认 trend_up 取代旧姿态；
- pinned real-series：固定 30m 数据上确认下标为 494、782；确认前不可知，确认时更新 posture 与 `state_since_idx` / `known_higher_center`。

固定 CSV 在目标 Git tree 中存在；JUnit 中测试列出且无 skip。实现 `level_state_at()` 以可知确认下标选择最新趋势姿态，与合同和断言一致。

**状态：Verified（限于最新已知姿态及两组测试数据/状态路径）。**

### CR-006 — Lesson 71 paragraph 7 outcome-2 coverage gap and impact reproduction

**Rule category:** source-backed Lesson 71 paragraph 7 branch requirements plus explicit user ruling (a) for retroactively restoring the suspended first-breaking pen into the old feature sequence; strict equality boundary is an explicit project decision.

CR-007 report originally列出的三个 remaining gaps：

1. outcome-2 恢复首破笔后，标准特征序列/分型/线段确认效果缺少直接可观察证据；
2. equality boundary 缺向下镜像；
3. 002466 before/after 影响资产没有 Reviewer 独立重算。

本轮逐项核验：

- `test_cr006_para7_outcome2_restored_pen_observable_effect`：正向与镜像序列；断言恢复 P5 后标准特征元素合并关系、分型位置、旧段确认位置和 `confirm_idx`。
- `test_cr006_para7_outcome2_production_path_spy_and_negative_control`：spy 观察生产 `build_segments()` 调用中的 `_std_feature` 输入/输出，证明 P5 实际进入旧特征序列并与 P3 合并；随后过滤 P5 的负对照导致最终 segment 输出不同。正向和镜像均执行。
- `test_cr006_para7_equality_is_not_a_break`：结束边界和开始边界相等均保持 undecided，并对价格镜像方向断言。
- Actions `cr006-reproduce` job 独立重算 before commit `51d50e8...` 和当前 after 三数据集，所有 pinned data hashes、before/after 输出匹配，`RESULT: MATCH`。

所有这些测试都出现在 JUnit focused/full 报告中；before/after 脚本日志亦已读取。

**状态：Verified（coverage gap closed）。** 这是原覆盖/独立复算缺口关闭，不是声称发现过的实现缺陷被修复；验证范围是上述 outcome-2 生产路径断言、镜像等号边界及固定数据影响复算。

### CR-003 and CR-007 — carry-forward

- CR-003 仍按 CR-007 合并审查报告在精确 SHA `ac62ab4...` 的既有结论 Verified；本轮 full suite 再次执行其相关测试（包含在 67 项内），未见回归。
- CR-007 仍按既有报告 Verified；本轮 full suite 再次执行 endpoint/envelope/provenance 用例，未见回归。
- 不扩大上述 Finding 原本的语义范围。

## 6. Test execution summary

| Check | Executor | Exact result |
|---|---|---|
| Requested SHA checkout verification | GitHub Actions, both jobs | requested = checked out = `249a4c9...` |
| Focused pytest (`test_cr000.py` + `test_cr003.py`) | GitHub-hosted runner | 33 passed, 0 failed, 0 skipped |
| Full pytest suite | GitHub-hosted runner | 67 passed, 0 failed, 0 skipped |
| JUnit focused XML | Reviewer downloaded and inspected | 33 tests, 0 failures/errors/skips |
| JUnit full XML | Reviewer downloaded and inspected | 67 tests, 0 failures/errors/skips |
| CR-006 before/after reproduction | GitHub-hosted runner; Reviewer inspected raw log | exit 0, `RESULT: MATCH` |
| Local pytest in Reviewer container | Not run | Not needed for this round; exact-SHA remote run supplied inspectable evidence |

## 7. Finding status summary

| Finding | Severity | Prior status | CR-016 disposition |
|---|---:|---|---|
| CR-001 | P0 | API chain Coverage Gap / Needs Verification | **Verified** — real analyze-to-handler payload chain test passes |
| CR-002 | P1 | Needs Verification / Open | **Verified** — target state combinations and pinned real-series case pass |
| CR-003 | P1 | Verified at ac62ab4 | **Verified (carry forward)** — relevant tests pass again |
| CR-004 | P2 | Needs Verification / Open | **Verified** — fixed-clock cleaning/model tests pass |
| CR-005 | P1 | Needs Verification / Open | **Verified** — synthetic and pinned real-series lifecycle tests pass |
| CR-006 | P1 | Coverage Gap / Open | **Verified (coverage gap closed)** — all three prior close criteria met |
| CR-007 | P1 | Verified at ac62ab4 | **Verified (carry forward)** — provenance test passes again |

## 8. Three-pass self-audit

### Pass A — Rule and scope
- 重读当前规范 §5、§11.4、§13 和 baseline；区分用户工程裁决、规范合同与原文理论。
- 不把工程上的等号严格比较或 outcome-2 笔归属方案声称为原文逐字定义。
- CR-006 按既有三个客观关闭条件逐项检查，不以全量 pytest 通过自动关闭 coverage gap。

### Pass B — Code and execution
- 静态检查目标 SHA 的 workflow、`test_cr000.py`、`test_cr003.py`、相关 engine/multilevel/sources/server/cli 调用路径。
- 检查测试断言和 JUnit testcase 清单，不仅依赖测试名称。
- 核验 run head SHA、两 job checkout SHA、验证步骤、pytest 命令、原始日志、artifact 和 CR-006 复算输出。
- 没有在 Reviewer 本地容器运行 pytest；运行证据来自精确 SHA 的 GitHub-hosted runner，并由 Reviewer 独立读取/检查。

### Pass C — Consistency, falsifiability, and prior conclusions
- 对照 CR-007 的 CR-006 三项缺口、CR-013 的 before 快照限制和 CR-014 的 CR-001/CR-004 缺口；逐项确认新证据覆盖其关闭标准。
- 不将 CR-003/CR-007 的既有 Verified 范围扩大。
- 没有发现需要撤回的上一轮结论；CR-006 状态变化有明确证据增量。
- 将“真实 TCP socket 未测”和“pytest 未固定版本”保留为验证边界/维护提示，不伪装成已验证行为。

## 9. Final conclusion and next actions

目标代码 SHA `249a4c9a7b96aca33c6cca5480591ce4ca33766b` 的远程测试执行与 CR-006 复算均已由 Reviewer 独立核验。当前 `develop` HEAD `8c358237...` 相对目标代码仅有审查文档回填，不改变本轮被测代码。

**本轮没有发现新的产品实现缺陷。CR-001、CR-002、CR-004、CR-005 的运行验证完成；CR-006 coverage gap 关闭；CR-003、CR-007 维持原 Verified 结论。**

后续：
1. 更新 `REVIEW-INDEX.md` 反映 CR-016 的证据与 Finding 状态；
2. 后续 review 继续以完整 commit SHA 触发工作流，并检查 job steps/logs/JUnit，而非只看绿色状态；
3. 可在后续工作流维护中固定 pytest 版本；真实 TCP socket smoke test 如需成为合同，应另行定义，不在本轮擅自扩大 Finding 范围。

本轮未修改任何产品代码、测试代码或规范文件。
