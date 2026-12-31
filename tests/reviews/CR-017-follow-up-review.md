# ChanView 独立跟进审查与测试验证（CR-017）

- Review ID：CR-017
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review-artifact HEAD at review start：`4e159fa5a31c88b7026326bd42480a342ee54dad`
- Prior independently verified code snapshot：`249a4c9a7b96aca33c6cca5480591ce4ca33766b`
- Review type：independent follow-up review + exact-SHA remote test verification
- Product/source-code changes by Reviewer：none

## 1. Scope and conclusion

本轮按 `tests/reviews/REVIEW-PROTOCOL.md` 复核 CR-016 后续提交，重点检查测试静默跳过清理、固定 pytest 版本、固定数据资产及对应精确 SHA 的 Actions 运行。

**结论：本轮测试/CI 加固改动符合其目标，没有发现新的产品实现缺陷。** 在目标 SHA `4a031345...` 上，专项测试 33/33、全量测试 67/67 均通过，JUnit 为 0 failures、0 errors、0 skipped；CR-006 历史 before/after 复算再次得到 `RESULT: MATCH`。此前 CR-016 已验证的 Finding 范围在本轮完整回归测试中再次执行，但本轮没有生产代码或规范变更，因此不扩大其理论/实现正确性背书范围。

本轮主要确认：
1. 原来依赖忽略目录 `data_cache/`、缺失时静默 return 或回退样本数据的测试，改为依赖 Git 跟踪的 pinned fixture，缺失时显式失败；
2. 受影响的真实数据测试现在在干净 checkout 中执行真实 fixture，而不是以测试“通过”掩盖断言未执行；
3. `test_g2_scan_codes_cache` 在 `_bars_for` 数据边界注入固定日线数据，执行真实 `scan_codes()` 路径并在 `finally` 中恢复原函数；
4. Actions 对目标完整 SHA 进行了 checkout 和双 Job SHA 校验，pytest 固定为 9.2.0；
5. 本轮未修改 `chanview/` 产品实现或 `specs/` 规范。

## 2. Repository reconstruction and commit boundary

### 2.1 Repository identity

- 审查开始时 GitHub `develop` HEAD：`4e159fa5a31c88b7026326bd42480a342ee54dad`。
- 该提交的父提交为 `4a0313455f983798a56e4155a6497bcddbea203d`。
- `4e159fa5...` 仅修改审查回复和 `REVIEW-INDEX.md`，属于 review-documentation commit，不是新的代码提交。
- 本轮精确代码目标：`4a0313455f983798a56e4155a6497bcddbea203d`。
- 与上一轮 CR-016 代码目标 `249a4c9...` 比较，GitHub compare 显示 ahead 5 commits；涉及文件仅为工作流、测试文件和 review 文档，没有 `chanview/` 或 `specs/` 变更。

### 2.2 Material changes since CR-016

**`e93d0a8510aa1012f07cbf9fd5194f3d342d956a` — test fixture hardening**

- `tests/test_cr000.py`：CR-001/002/005/007 的固定真实数据用例不再在 fixture 缺失时静默 return，也不再回退到被忽略的 `data_cache/`。
- `tests/test_engine.py`：真实 002466 测试改用 Git 跟踪的日线 fixture，缺失时 assert 失败。
- `tests/test_v2.py`：多级 nesting、因果 nesting、generic backtest 与 scan_codes 测试改用 tracked fixture；删除依赖缓存文件存在与否的条件执行。
- `tests/test_v2.py::test_g2_scan_codes_cache`：对 `chanview.server._bars_for` 做局部替换，调用 `scan_codes()`，并在 `finally` 中恢复原函数。
- 同一提交还修订了实现方回复/索引文字。

**`4a0313455f983798a56e4155a6497bcddbea203d` — workflow pin**

- `.github/workflows/chanview-review-tests.yml` 将 `pip install pytest` 改为 `pip install pytest==9.2.0`。
- 同步回复文档，说明该改动是测试/工作流加固，不是产品实现提交。

### 2.3 Fixture provenance

在目标 SHA 的 Git tree 中确认以下文件是 tracked blobs，而不是依赖 Runner 本地缓存：

| Fixture | Git blob | Size |
|---|---|---:|
| `tests/reviews/assets/data/sz002466_30m_sinaraw.csv` | `9a0ef74ac247d3f59d810969a8ff8158d975e5a5` | 285,467 bytes |
| `tests/reviews/assets/data/sz002466_qfq.csv` | `41718ca827d17c93205c245428de0e9c410a2d6f` | 27,691 bytes |

CR-006 复算脚本的 pinned-data manifest 对应 SHA-256 检查在本轮 Actions 日志中均为 true。

## 3. Test-code review

### 3.1 Silent-skip audit

逐一读取目标 SHA 下全部四个 pytest 文件：

- `tests/test_cr000.py`
- `tests/test_cr003.py`
- `tests/test_engine.py`
- `tests/test_v2.py`

检查了 `.exists()`、`pytest.skip`、`unittest.skip`、`skipif`、条件 return 以及所有测试文件中的 return 语句。

结果：
- 没有发现测试函数再以 fixture 缺失为条件静默 return；
- 没有发现 `pytest.skip` / `skipif`；
- 真实数据用例均对 tracked fixture 使用显式存在性断言；
- 剩余 return 均属于测试辅助函数/局部函数的正常返回，或错误信息中提及“silent return”，不是测试跳过。

这证明的是当前四个测试模块不存在本次所针对的静默缺 fixture 模式；不等同于证明未来所有新增测试都不会引入其他形式的无效覆盖。

### 3.2 G2 scan_codes test path

目标 SHA 的生产代码 `chanview/server.py` 中：
- `scan_codes()` 对每个 code 调用 `_bars_for(code, count, period=period)`；
- 随后执行 `analyze(bars)`、`level_posture(a)` 并生成带 `posture` 的结果行；
- 异常会被捕获并转为含 `error` 的结果行。

新增测试以 tracked QFQ fixture 构造 `_daily`，临时替换 `_srv._bars_for`，再调用 `_srv.scan_codes(["002466"], period="daily", count=640)`；`finally` 恢复原函数。测试断言结果行存在、code 正确且包含 `posture`。因此异常被 scan_codes 捕获并转为 error row 时，测试不会误通过。

这是对真实 `scan_codes` 处理路径的离线测试；数据获取边界被 stub，不声称验证了真实网络行情源或缓存读写。

### 3.3 Remaining non-blocking naming note

`tests/test_engine.py::test_real_002466_cache_if_present` 名称仍含 “if_present”，但函数现在对 tracked fixture 缺失直接 assert，不再是可选测试。名称与行为不一致，建议后续改名以免误导；不影响当前测试有效性，不构成阻断问题。

## 4. Exact-SHA GitHub Actions evidence

### 4.1 Run identity

- Workflow：`ChanView Review Tests`
- Run ID：`52986130756`
- URL：https://github.com/Giiioat/ChanView/actions/runs/52986130756
- Event：`workflow_dispatch`
- Branch：`develop`
- Run head SHA：`4a0313455f983798a56e4155a6497bcddbea203d`
- Status/conclusion：`completed / success`
- Python：`3.11.18`
- pytest：`9.2.0`
- Runner：Ubuntu `26.04.1`

Run API 的 `head_sha` 与 code-under-review 一致。两个 Job 的日志都显示 checkout ref 是完整 SHA `4a031345...`，并实际打印 requested 与 checked-out SHA 相同，`test "$actual" = "$REQUESTED_COMMIT"` 成功。

### 4.2 Job: test

- Job ID：`164057023366`
- checkout、Python setup、SHA verification、pytest 安装、专项测试、全量测试和 Artifact 上传全部成功。
- 安装日志确认实际安装 `pytest-9.2.0`。

专项命令：

```bash
python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py
```

实际输出：`33 passed in 0.29s`。

全量命令：

```bash
python -m pytest -q --junitxml=results-full.xml
```

实际输出：`67 passed in 1.72s`。

### 4.3 JUnit Artifact independently inspected

- Artifact：`chanview-review-test-results`
- Artifact ID：`18337653238`
- Size：2,651 bytes
- SHA-256 digest：`88c684f47daaf3e4ef1cdb227e66485d2dbf6ef2e678c0284fe5a79d25c185c9`

Reviewer 下载 ZIP 并解压检查 XML：
- `results-focused.xml`：33 tests，0 failures，0 errors，0 skipped；
- `results-full.xml`：67 tests，0 failures，0 errors，0 skipped。

Artifact 与 run 元数据中的 artifact ID、大小和 digest 一致。

### 4.4 Job: cr006-reproduce

- Job ID：`164057022770`
- checkout 与完整 SHA 校验成功；
- 实际执行 `python3 tests/reviews/assets/reproduce_cr006_impact.py`，退出码为 0。

日志关键结果：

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

脚本从完整 Git 历史导出旧快照 `51d50e8752d782e0e474af5ed5d0ef94331dd56f` 并在子进程重算 BEFORE；不是只检查保存的 before 资产内部一致性。

## 5. Finding-by-Finding disposition

本轮仅修改测试/工作流，不修改生产实现或理论规格。原 Finding ID 与范围保持稳定：

| Finding | Severity | CR-017 disposition | Evidence |
|---|---|---|---|
| CR-001 | P0 | **维持 Verified at 249a4c9；回归通过** | 全量 67 项包含 CR-001 真链路 handler 测试；本轮未改变其测试/产品路径。 |
| CR-002 | P1 | **维持 Verified at 249a4c9；回归通过** | 全量测试执行；固定 30m fixture 存在且本轮真实数据用例不再静默跳过。 |
| CR-003 | P1 | **维持 Verified at ac62ab4；回归通过** | CR-003 定向模块包含在专项/全量测试中；既有 Finding 范围不变。 |
| CR-004 | P2 | **维持 Verified at 249a4c9；回归通过** | 全量测试执行；本轮没有修改 clean_bars 相关测试或生产逻辑。 |
| CR-005 | P1 | **维持 Verified at 249a4c9；回归通过** | pinned 30m 真实数据测试不再静默 return；全量 JUnit 无 skip。 |
| CR-006 | P1 | **维持 Verified at 249a4c9（coverage gap closed）；复算再次匹配** | CR-006 Job 对 sample600、daily、30m 的 before/after 均重算匹配。 |
| CR-007 | P1 | **维持 Verified at ac62ab4；回归通过** | pinned QFQ fixture 存在；相关真实数据测试在全量 suite 中执行。 |

**没有新增 Finding。** 本轮确认的测试假通过风险已由显式 fixture 断言及精确 SHA 运行证据解决；没有证据显示相关产品实现存在新缺陷。

## 6. Workflow reproducibility note (non-blocking)

固定 `pytest==9.2.0` 是有效改进，但应准确界定它的效果：它固定了 pytest 本身，不会让整个运行环境完全可复现。当前仍有以下浮动项：
- `ubuntu-latest` Runner 镜像会随 GitHub 更新；
- `python-version: "3.11"` 会选择当前可用的 3.11 补丁版本（本次为 3.11.18）；
- pytest 的间接依赖（本次包括 iniconfig、packaging、pluggy、pygments）没有全部锁定。

因此工作流注释中“fixing the version keeps cross-time reproductions identical”表述过强。准确说法应是“固定 pytest 主包版本，减少一个随时间变化的变量”。这是非阻断的可重复性说明，不影响本次 run 的真实性或成功结论。

日志中的 Node.js 20 deprecation 提示属于 Actions 运行时警告；本次两个 Job 所有步骤均成功，不构成本轮测试失败。

## 7. Three-pass self-audit

- **Pass A — Rule and scope：**本轮改动仅涉及测试夹具与工作流；以 `specs/chan108-v1.md` 及 Review Baseline 作为既有 Finding 的规范边界，没有将测试工程决定上升为缠论原文结论。
- **Pass B — Code and execution：**检查目标 SHA 的变更文件、全部四个测试模块、生产 `scan_codes` 调用点、tracked fixture tree、工作流、两个 Job 日志和 JUnit XML；运行结果均有直接证据。
- **Pass C — Consistency and prior conclusions：**对照 CR-016、CR-014/015 回复、当前 Index 与 Baseline；CR-001 至 CR-007 既有 Finding 均无证据 delta 要求改判，故维持原状态，不扩张 Verified 含义。

限制：
- Reviewer 使用 GitHub API/Actions 远程证据，不是在本地容器执行 pytest；
- 未运行真实 TCP socket 冒烟测试；CR-001 仍仅覆盖既有 handler 级测试；
- 本轮未重新检查原始课程 PDF 扫描件，也没有重新裁决理论语义；
- 当前 workflow 并非完全锁定的可复现构建环境。

## 8. Final conclusion and next action

**CR-017 审查与测试完成。** 本轮测试/CI 加固通过独立静态核查和精确 SHA 远程执行验证；没有发现新的产品实现缺陷。CR-001 至 CR-007 状态按原范围维持，CR-006 历史影响复算再次匹配。

- Code-under-review：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review-artifact HEAD at start：`4e159fa5a31c88b7026326bd42480a342ee54dad`
- Actions run：`52986130756`
- Focused：33/33
- Full suite：67/67
- JUnit：0 failures / 0 errors / 0 skipped
- CR-006：`RESULT: MATCH`

按 Review Protocol §7，待实现方提供对应的 CR-017 response（如有反驳或新增改动，需给出精确 commit/diff 和证据）；后续任何新代码提交应以新的精确 SHA 重新审查。
