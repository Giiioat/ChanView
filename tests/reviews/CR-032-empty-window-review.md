# CR-032：空分析区间处理独立复审

- Date: 2027-01-01
- Reviewer: ChatGPT independent reviewer
- Branch: develop
- Code-under-review SHA: `63211f9b1d1db52414fc0e1367fc2f58df9b735b`
- Review-artifact HEAD at review start: `63211f9b1d1db52414fc0e1367fc2f58df9b735b`
- Review type: independent follow-up review

## 1. Scope and evidence boundary

本轮检查 CR-031 所指的空 `at/upto` 区间修复，重点覆盖：
- `chanview/server.py::H.do_GET` 的 `/api/analyze` 截断及空列表返回；
- `chanview/cli.py::_to_json`、`_report` 和 CLI fetch 空列表处理；
- `static/app.js::load` 与周期切换时的 `CURSOR_TIME` 清理；
- 新增 `tests/test_v2.py::test_cr031_analyze_empty_at_before_first_bar_is_explained_not_indexerror`；
- exact-SHA GitHub Actions。

已重新读取 Review Protocol、Review Baseline、Review Index、CR-031 报告及 `specs/chan108-v1.md`。本轮代码基线为 `63211f9b1d1db52414fc0e1367fc2f58df9b735b`。与上一轮已审代码 `b6e529771076b88ac992e36e3544e6a0da7cdb8b` 相比，比较结果为 4 个提交：3 个仅更新 CR-031 报告/索引的文档提交，1 个产品实现提交（本轮目标）。产品改动文件为 `chanview/cli.py`、`chanview/server.py`、`static/app.js`、`tests/test_v2.py`。没有把文档提交计作实现进展。

本轮没有修改任何产品、源码、测试或规格文件。Reviewer 未在本地执行 pytest，也未启动真实浏览器或本地 HTTP 服务；前端交互结论来自静态路径审查，不能冒充浏览器运行验证。

## 2. Findings summary

| Finding | Severity | Status at this SHA | Confidence |
|---|---:|---|---|
| UI-001 — 空区间错误返回后仍保留上一周期旧图，可能造成显示周期与图表数据不一致 | P2 | **Confirmed** | High |
| CR-031 空列表序列化及 API 避免 IndexError | — | 核心修复在静态路径和新增 handler 测试中成立；受 CI 验证，见下文 | High within tested path |

## 3. 空区间 API 修复检查

### 3.1 已确认修复的部分

`server.py` 在 `at` 或 `upto` 截断后检查 `bars`。空列表时直接返回 JSON error，不再调用 `analyze(bars)` 和 `_to_json`。正常非空路径仍继续分析并返回原 payload。

`cli.py::_to_json` 现在在空 bars 时返回 `time_range: [None, None]`；`_report` 与 CLI fetch 输出也不再无条件访问首尾元素。

新增测试实际构造 handler，覆盖：
1. `at` 早于第一根 K 线，返回 HTTP 200 的 JSON error；
2. `upto=0`，返回空区间错误；
3. 不带截断参数的正常请求仍返回 40 根 K 线；
4. 空输入调用 `_to_json(_analyze([]), [], ...)` 不抛异常。

因此，针对原始 `list index out of range` 触发路径，代码已加保护，测试覆盖了 handler 分支和正常路径。注意该测试 stub 了 `_bars_for`，不验证真实 provider/cache 数据获取，也不是实际 TCP/browser 集成测试。

### 3.2 UI-001 — 错误返回后旧图未清除

**Rule/category:** UI correctness / engineering behavior；不是缠论理论规则或用户冻结的结构定义。

**Code path:** `static/app.js::load` 发出请求并解析 JSON 后，若 `d.error` 为真，当前分支只执行 `$('info').textContent='错误: '+d.error` 然后 return。它没有清空全局 `DATA`，也没有清空 canvas、meta、回放状态或标记当前图表失效。

本次改动的周期选择器处理为 `CURSOR_TIME=null; load()`。因此，周期切换后若新周期请求返回空区间 error（例如该周期没有可用 bars，或其他合法调用携带了早于其首根 bar 的 cursor），`load` 会走上述 error 分支；旧周期的 `DATA` 仍留在内存和 canvas 上，而周期选择器已经是新周期。用户会看到错误文字，但旧图仍然显示，容易把旧周期图误认为新周期内容。

**Why confirmed:** 这是由当前代码的直接状态行为决定的，不依赖真实行情数据。错误分支不更新/清除 `DATA`，而成功分支才会赋新值并调用 `draw()`。该状态差异足以证明旧图保留。当前新增测试只断言 API error JSON，没有验证前端错误状态。

**Required action:** Opus 应让失败状态与当前请求一致，至少清除/隐藏旧图及其元数据和回放状态，或显式保留旧图但清晰标记其周期/数据仍属于上一次成功请求；同时添加可执行的前端回归验证，覆盖“先成功加载周期 A，再切换周期 B 且 B 返回 error”的状态序列。

**Verification criteria:** 自动化测试需证明错误响应后页面不会把 A 的旧数据无标记地呈现为 B；正常请求成功后仍可重新绘制并恢复回放。

### 3.3 次要诊断文案问题

空列表分支将 `cut` 设为 `at` 或 `upto=...`，但错误文案始终称“该时刻早于周期首根K线”。当 `upto=0` 时它不是时间戳；当源数据本身为空时也不存在“首根K线”。当前测试本身已触发 `upto=0`，但只检查“区间为空”，没有检查错误文案语义。建议把 `at` 早于首根、`upto` 截断为空、源数据为空分成准确诊断；本轮暂列为文案/诊断问题，不另立高优先级 Finding。

## 4. Existing findings not reassessed

- **API-001** remains Needs Verification. This commit does not address the previously missing `/api/multi` provider-failure + cache-success/cache-miss handler acceptance matrix.
- **NEST-001** remains Coverage Gap / Needs Verification. This commit does not change §11.5 implementation or its boundary matrix.
- **BT-003 / BT-004** remain Fixed / Verified within CR-031's documented scope. This commit does not change those paths.

## 5. Test and CI evidence

Reviewer independently inspected GitHub Actions run **53157452761** for exact SHA `63211f9b1d1db52414fc0e1367fc2f58df9b735b`.

- Workflow: ChanView Review Tests
- Event: push
- Jobs: `test` and `cr006-reproduce`, both completed successfully.
- Both jobs checked out requested SHA `63211f9b1d1db52414fc0e1367fc2f58df9b735b` and explicitly compared `git rev-parse HEAD` with the requested SHA.
- Focused command: `python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py` → **33 passed**.
- Full command: `python -m pytest -q --junitxml=results-full.xml` → **84 passed**.
- CR-006 reproduction: both pinned fixture SHA-256 checks matched; before/after sample600, daily and 30m assets matched; final output **`RESULT: MATCH`**.
- JUnit artifacts were uploaded.

Reviewer did not run local pytest. The green CI confirms the checked-in tests execute and pass at this SHA; it does not cover browser behavior for UI-001.

## 6. Three-pass self-audit

- **Pass A — Rule and scope:** this is a UI state consistency finding, not a Chan-theory claim. CR-031's empty-range protection is evaluated separately from user-frozen structural rules.
- **Pass B — Code and execution:** traced the request path, error branch, success branch, period-change handler and new handler test. Confirmed the error branch leaves prior `DATA` untouched. Browser runtime was not available, so no claim of browser reproduction is made.
- **Pass C — Consistency and falsifiability:** compared CR-031 and the current index; no prior Finding is closed or changed. A successful second request overwrites `DATA`, which is the alternative path; the finding is specifically the error response path.

## 7. Conclusion and next actions

1. CR-031's server/serializer crash guard is supported by exact-SHA CI and the added handler test.
2. **UI-001 is Confirmed P2**: a failed request after a successful load leaves the previous chart displayed without identifying it as stale/previous-period data.
3. The empty-range error wording should distinguish `at`, `upto`, and no-source-bars cases.
4. API-001 and NEST-001 remain open under their existing criteria.

Reviewer made no product/source/test/spec changes.
