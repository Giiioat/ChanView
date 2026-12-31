# ChanView 独立跟进审查与测试验证（CR-019）

- Review ID：CR-019
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`975e032d26f749e588c839890c4432e89bac0c29`
- Review-artifact HEAD at review start：`71d986a728c935ca7f9b1e65c944f002fb3a335a`
- Prior reviewed code snapshot：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review type：independent follow-up review + exact-SHA Actions verification
- Product/source-code changes by Reviewer：none

## 1. Scope and conclusion

本轮依照 `tests/reviews/REVIEW-PROTOCOL.md` 对 CR-017 后续提交进行独立审查。当前 `develop` HEAD 为 `71d986a728c935ca7f9b1e65c944f002fb3a335a`；其父链中最新实现提交为 `975e032d26f749e588c839890c4432e89bac0c29`。HEAD `71d986a` 是回填 CI 证据的 review-documentation commit，不是新的产品实现提交。

**结论：CR-017 两项非阻断维护提示已按目标落实；未发现新产品实现缺陷或测试回归。** 精确 SHA `975e032...` 的 Actions 运行由 Reviewer 独立检查，定向 33/33、全量 67/67，JUnit 0 failures / 0 errors / 0 skipped；CR-006 before/after 复算输出 `RESULT: MATCH`。最新文档 HEAD `71d986a...` 的自动 push CI 也再次通过。

本轮只审查测试与工作流变更，不扩大 CR-001～CR-007 既有 Finding 的 Verified 范围，也不把 CI 通过等同于理论正确性证明。

## 2. Repository reconstruction and governing evidence

审查开始时通过 GitHub API 确认：

- `develop HEAD`：`71d986a728c935ca7f9b1e65c944f002fb3a335a`。
- `71d986a` 的父提交：`975e032d26f749e588c839890c4432e89bac0c29`。
- `975e032` 的父提交：`2a445f61fba0c89ded8eb3ff88829d51e249171d`。
- `71d986a` 仅回填 CR-017 Actions 运行证据。
- `975e032` 相对父提交 `2a445f6` 的文件变更只有：
  - `.github/workflows/chanview-review-tests.yml`；
  - `tests/test_engine.py`；
  - `tests/reviews/CR-017-response.md`（实现方回复记录）。

本轮重新读取：
- `tests/reviews/REVIEW-PROTOCOL.md`（§§1–12）；
- `tests/reviews/REVIEW-BASELINE.md`；
- `tests/reviews/REVIEW-INDEX.md`；
- `specs/chan108-v1.md`，尤其 §5 及数据/测试相关条款；
- `tests/reviews/CR-000-consolidated-review.md`；
- `tests/reviews/CR-016-follow-up-review.md`；
- `tests/reviews/CR-017-follow-up-review.md`；
- `tests/reviews/CR-017-response.md`；
- `tests/reviews/CR-014-CR-015-response.md`；
- `tests/reviews/CR-018-ci-automation-rollout.md`；
- 目标 SHA 下的 workflow、`tests/test_engine.py` 及相关规范/测试记录。

规则分类继续遵守协议：规范/原文支持的规则、明确项目裁决、工程假设和开放问题不得混为一谈。本轮不重新裁决缠论理论语义；没有把测试/CI 结果当作理论证明。

## 3. Changes reviewed

### 3.1 Workflow Python pin

目标 SHA 的 workflow 将两个 Job 的 setup-python 版本固定为 `3.11.18`。精确 SHA Actions 日志确认两个 Job 均实际安装 CPython 3.11.18，且 requested SHA 与 checkout SHA 完全一致。

此修改消除了 Python patch 版本随 `3.11` 浮动这一变量。它没有锁定 `ubuntu-latest` runner 镜像，也没有锁定 pytest 的传递依赖。工作流注释已准确说明这一限制，不再声称完全可复现。

### 3.2 pytest reproducibility comment

workflow 仍安装 `pytest==9.2.0`。日志确认实际安装 pytest 9.2.0；传递依赖 `iniconfig`、`packaging`、`pluggy`、`pygments` 仍按当时可用版本解析。实现方注释现在明确承认该环境并非完全锁定。

该注释修订准确，不构成实现缺陷。Runner 镜像和传递依赖仍会随时间变化，是已披露的可复现性边界，不在本轮另立 Finding。

### 3.3 Pinned fixture test rename

`tests/test_engine.py` 将函数名：

- 旧：`test_real_002466_cache_if_present`
- 新：`test_real_002466_pinned_fixture`

测试主体仍然：
1. 指向 Git 跟踪的 `tests/reviews/assets/data/sz002466_qfq.csv`；
2. 断言 fixture 存在，缺失即失败；
3. 使用 `load_csv` 读取固定数据并执行 `analyze()`；
4. 断言 pens、segments 数量及 issues。

因此改名准确表达了测试行为，没有把固定数据测试改成可选测试，也没有弱化断言。pytest 自动发现函数名以 `test_` 开头的测试，目标 SHA 的 JUnit 产物证明全量测试中执行了 67 项。

## 4. Exact-SHA CI evidence

### 4.1 Target implementation commit

- Workflow：`ChanView Review Tests`
- Run ID：`52989923292`
- URL：https://github.com/Giiioat/ChanView/actions/runs/52989923292
- Event：`push`
- Branch：`develop`
- Run head SHA：`975e032d26f749e588c839890c4432e89bac0c29`
- Status/conclusion：`completed / success`
- Python：`3.11.18`
- pytest：`9.2.0`

Run metadata 的 head SHA 与目标 SHA 一致。两个 Job 日志均显示 checkout ref 为完整 SHA，并打印 requested 与 checked out 值相同；SHA 校验命令成功。

### 4.2 test Job

- Job ID：`164069650667`
- checkout、Python setup、SHA 校验、pytest 安装、定向测试、全量测试、JUnit 上传步骤全部成功。

定向命令：

```bash
python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py
```

结果：`33 passed in 0.32s`。

全量命令：

```bash
python -m pytest -q --junitxml=results-full.xml
```

结果：`67 passed in 1.70s`。

### 4.3 JUnit artifact independently inspected

- Artifact：`chanview-review-test-results`
- Artifact ID：`18340345818`
- Size：2,648 bytes
- SHA-256：`be9844c88d53219b37f77bd30d560f16309792798724ce7638dbb644252284ab`

Reviewer 下载 ZIP 并检查两个 XML：
- focused：33 tests，0 failures，0 errors，0 skipped；
- full：67 tests，0 failures，0 errors，0 skipped。

下载文件 SHA-256 与 GitHub artifact digest 一致。JUnit XML 中包含固定 002466 fixture 测试，证明重命名后的测试被 pytest 收集并执行，而不是仅凭函数名或绿色 badge 推断。

### 4.4 CR-006 reproduction Job

- Job ID：`164069651022`
- checkout 与 SHA 校验成功；
- 实际执行 `python3 tests/reviews/assets/reproduce_cr006_impact.py`；
- 两份 pinned CSV SHA-256 检查均为 true；
- sample600、daily、30m 的 AFTER 输出均与保存的 after 资产匹配；
- 三个数据集的 BEFORE 输出均与保存的 before 资产匹配；
- 最终输出：`RESULT: MATCH`。

这证明该脚本在此精确 SHA 和 Actions 环境中成功完成固定数据影响复算；不把它扩大解释为所有行情数据或理论语义均正确。

### 4.5 Latest develop HEAD automatic run

文档提交 `71d986a728c935ca7f9b1e65c944f002fb3a335a` 推送后自动触发：

- Run ID：`52990209168`
- URL：https://github.com/Giiioat/ChanView/actions/runs/52990209168
- Event：`push`
- head SHA：`71d986a728c935ca7f9b1e65c944f002fb3a335a`
- Conclusion：`success`
- 两个 Job 均成功；日志中的 requested / checked out SHA 一致；
- 定向 33 passed，全量 67 passed；
- CR-006 复算 `RESULT: MATCH`。

该 run 仅作为最新 HEAD 的附加回归证据；本轮代码变更结论仍绑定 `975e032`。

## 5. Finding-by-Finding disposition

本轮没有修改产品实现或规范，因此 CR-001～CR-007 不因本轮 CI 通过而扩大 Verified 范围：

| Finding | Severity | CR-019 disposition | Evidence |
|---|---:|---|---|
| CR-001 | P0 | 维持既有 Verified 范围 | 本轮未修改产品逻辑或该 Finding 的专门测试；全量回归通过。 |
| CR-002 | P1 | 维持既有 Verified 范围 | 本轮无相关产品/规范变更；全量回归通过。 |
| CR-003 | P1 | 维持既有 Verified 范围 | 专项和全量测试通过；不扩大理论语义背书。 |
| CR-004 | P2 | 维持既有 Verified 范围 | 本轮无相关产品/规范变更；全量回归通过。 |
| CR-005 | P1 | 维持既有 Verified 范围 | 本轮无相关产品/规范变更；全量回归通过。 |
| CR-006 | P1 | 维持既有 Verified（coverage gap closed）范围 | before/after 复算再次 `RESULT: MATCH`；不扩大其既有关闭条件。 |
| CR-007 | P1 | 维持既有 Verified 范围 | 本轮无相关产品/规范变更；全量回归通过。 |

**新 Finding：无。**  
**既有 Finding 状态变化：无。**  
**上一轮结论撤回：无。**

## 6. Test execution summary and limitations

| Check | Executor | Result |
|---|---|---|
| Exact SHA checkout / verification at `975e032` | GitHub Actions; Reviewer inspected logs | Pass |
| Focused pytest | GitHub-hosted runner | 33 passed |
| Full pytest | GitHub-hosted runner | 67 passed |
| JUnit XML | Reviewer downloaded and parsed | 33 / 67 tests; 0 failures, errors, skips |
| CR-006 before/after reproduction | GitHub-hosted runner; Reviewer inspected log | exit 0; `RESULT: MATCH` |
| Automatic CI at latest HEAD `71d986a` | GitHub Actions; Reviewer inspected job metadata/logs | both jobs success; 33 / 67 passed; `RESULT: MATCH` |
| Reviewer-local pytest | Not run | exact-SHA remote execution supplied inspectable evidence |

限制：
- 本轮没有在 Reviewer 本地容器运行 pytest；测试执行来自 GitHub-hosted runner，Reviewer 独立检查了 run metadata、job steps、原始日志和 JUnit artifact。
- PR 触发器仍未通过真实 PR 事件端到端验证；本轮验证的是 push 事件。
- `ubuntu-latest` runner 镜像及 pytest 传递依赖仍浮动，已在 workflow 注释中如实披露。
- 分支保护是否启用不属于本轮代码变更；CI 通过不意味着检查已成为合并阻断条件。
- 本轮不重新审查所有产品算法、全部理论原文或全部行情数据。

## 7. Three-pass self-audit

### Pass A — Rule and scope
- 重读 protocol、baseline、index、当前规范及 CR-017/CR-018 相关报告和实现方回复。
- 确认本轮变更是测试命名和 CI 环境描述/版本固定，不将工程注释当作规范规则。
- 不以测试通过推导理论正确性。

### Pass B — Code and execution
- 比较 `2a445f6... → 975e032...` 文件变更清单，逐项检查 workflow 与测试函数。
- 核验精确 SHA、Python/pytest 实际版本、两个 Job 步骤与日志。
- 下载并检查 JUnit ZIP，验证测试数、失败数、错误数和跳过数。
- 检查 CR-006 复算日志及最新 HEAD 的自动 push 运行。

### Pass C — Consistency, falsifiability, and prior-conclusion audit
- 对照 CR-017 的两项非阻断提示，确认本轮提交分别解决了测试命名误导和工作流注释/解释精度问题。
- 检查是否存在因重命名而丢失测试发现的问题；精确 SHA JUnit 显示该 fixture 测试仍被收集执行。
- 检查是否出现产品实现或规范变化；目标提交 diff 未显示此类文件。
- 不新增 Finding，不改变 CR-001～CR-007 状态，不把 push 事件证据冒充 PR 事件验证。

## 8. Final conclusion and next actions

目标代码 SHA `975e032d26f749e588c839890c4432e89bac0c29` 的测试/CI 变更经独立检查符合 CR-017 的落实目标。定向 33/33、全量 67/67、JUnit 0 skipped、CR-006 `RESULT: MATCH` 均有精确 SHA 的远端执行证据。最新 develop HEAD `71d986a...` 的自动 push 回归也通过。

**本轮未发现新的产品实现缺陷、测试回归或需要新增的 Finding。** CR-001～CR-007 维持索引中的既有状态和范围。本轮未修改产品源码、测试源码、规范或基线；仅新增本审查报告并更新 Review Index。

后续保留的验证事项：
1. 有真实 PR 时，验证 `pull_request` 事件的端到端触发与 SHA 行为；
2. 若希望 CI 失败阻止合并，由仓库管理员启用 develop branch protection/ruleset 并设为 required checks；
3. 如需更强的长期可复现性，再单独评估 runner 镜像和传递依赖锁定。本轮不擅自扩大范围。
