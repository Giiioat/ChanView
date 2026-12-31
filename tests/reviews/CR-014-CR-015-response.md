# CR-014 / CR-015 回复与落实记录（对应 CR-014-follow-up-review.md、CR-015-testing-infrastructure.md）

> 约定（沿用本目录惯例）：每份 review 在本目录建对应回复文件，逐条记录核实、修改与验证。
> 本文件对应 `CR-014-follow-up-review.md`（代码快照 `100c664`）与 `CR-015-testing-infrastructure.md`（记录 SHA `ee5f46b`）。
> 本回复为实现方自报，**不自封 Verified**；Finding 状态升级须待评审方按 CR-015 证据规则独立核验（精确 SHA 的 Actions 运行或完整 checkout 复跑）。

## 一、逐条核实结论

| 编号 | 评审结论 | 核实结果 | 证据 |
|---|---|---|---|
| CR-014 §3.1 CR-001 | 新增测试手工注入 `Analysis.gate_skipped`，未验证 `analyze() → _to_json() / API` 同一运行路径，亦未调用 HTTP handler | **属实，同意** | 原测试先对 `sample_bars(20)` 调 `analyze()` 再执行 `a.gate_skipped = log`。且真链路核查发现：现有全部真实样本（sample600/daily/30m）`gate_skipped` 恒为 0，故仅靠真实数据无法触发该诊断——真链路测试必须使用合成 K 线构造被门控跳过的首三笔候选 |
| CR-014 §3.3 CR-004 | `clean_bars` 测试以 2099 年日期制造未完成尾K，依赖真实系统时钟，建议传入固定 `now` | **属实，同意** | 测试侧 grep 确认仅 `test_cr004_clean_bars_dedup_sort_and_row_drops` 用 2099 日期、`clean_bars(rows, period="daily")` 未传 `now`；实现 `clean_bars(..., now=None)` 已支持固定时刻（`sources.py`），`test_v2.py` 已有固定 `now` 先例 |
| CR-014 §3.5 / CR-015 | 本轮无 Reviewer 独立运行证据；建议精确 SHA 手动触发的 GitHub Actions 工作流，`fetch-depth: 0` 保留历史供 CR-006 复算 | **同意并已落实工作流**（见下） | 仓库此前无 `.github/workflows/`；CR-006 复算脚本 `reproduce_cr006_impact.py` 需 `git archive 51d50e8…` 导出旧快照，pinned CSV 已固化在 `tests/reviews/assets/data/`（已跟踪），不依赖被忽略的 `data_cache/` |
| CR-014 §3.2/3.4 CR-002/CR-005 | 静态设计与工程合同一致，运行时未由 Reviewer 验证 | **同意维持** | 本轮未改相应产品代码；其运行时证据待评审方以 CR-015 工作流在精确 SHA 上独立复跑后升级 |

## 二、修改结果

### 1. CR-001 — `analyze() → _to_json() → HTTP handler` 真链路测试（`tests/test_cr000.py`）

- 新增合成序列构造 `_cr001_synthetic_bars()`：20 根日 K 线，首三笔为 up 100→110 / down 110→90 / up 90→99，公共区间 `[100, 99]` 为空，故生产 `analyze()` 必然在 `pen_start=0` 记录一条 `gate_skipped`（先行运行时验证：pens、segments、`gate_skipped=[{pen_start:0, direction:up, common_low:100.0, common_high:99.0}]` 均符合预期）。
- 新增 `test_cr001_analyze_to_json_chain_and_http_handler`：
  - 直接断言 `analyze(bars).gate_skipped` 恰为上述条目——**全程不手工赋值 `Analysis.gate_skipped`**；
  - 经共用序列化器 `_to_json()` 断言 `counts.gate_skipped == 1` 与顶层明细一致且可 JSON 序列化；
  - 驱动真实请求处理器 `server.H.do_GET`（仅在 `server._bars_for` 边界注入合成 bars 以免联网/读缓存，其后的分发、`analyze()`、`_to_json()` 与响应体均为生产代码；以伪造连接捕获状态码与响应体），断言 HTTP 200 且响应 JSON 的 `counts.gate_skipped` / `gate_skipped` 明细与期望一致。
- 原 `test_cr001_gate_skipped_skip_log_and_json_payload` 收窄为单元层：保留 `build_segments(skip_log=…)` 断言；序列化半段改为用 `SimpleNamespace` 桩承载记录条目（不再谎称来自 `analyze()`），并注明完整链由新测试覆盖。

### 2. CR-004 — `clean_bars` 测试固定时钟（`tests/test_cr000.py`）

- `test_cr004_clean_bars_dedup_sort_and_row_drops`：2099 年尾K 改为 `2026-01-13`（当日收盘 15:00 晚于固定 `now=2026-01-12 16:00` 必为未收盘），两次 `clean_bars` 调用均传入 `now=datetime(2026, 1, 12, 16, 0)`；断言不变（排序、keep-last、non-finite/non-positive/close 越界删除、still-forming tail 删除、重排索引）。
- `test_cr004_bar_hard_invariant_and_cleaning_ownership` 同样补固定 `now`，消除系统时钟依赖。产品代码 `chanview/sources.py` 未修改（`now` 参数原已存在）。

### 3. CR-015 — 精确 SHA 的 GitHub Actions 工作流（`.github/workflows/chanview-review-tests.yml`，新增）

按 CR-015 §3 方案实现，并把 §3.7 的 CR-006 复算设为独立 job（输入缺失须红灯、不得冒充通过）：

- `workflow_dispatch`，必填输入 `commit` 为完整 SHA；`actions/checkout@v4` 以 `ref: ${{ inputs.commit }}`、`fetch-depth: 0` checkout；`actions/setup-python@v5` 用 Python 3.11（项目声明最低版本，核心运行时仅标准库，不新增依赖清单）。
- `Verify requested commit` 步骤以 `git rev-parse HEAD` 与输入 SHA 比对，不一致即失败。
- `test` job：安装 pytest 后先跑定向 `tests/test_cr000.py tests/test_cr003.py`，再跑全量 `python -m pytest -q`，均以 `--junitxml` 产出报告；`if: always()` 上传两个 XML 产物（不以 `.pytest_cache` 为唯一产物）。
- `cr006-reproduce` job（同 SHA 校验）：运行 `python3 tests/reviews/assets/reproduce_cr006_impact.py`；脚本在 hash 不匹配或无法导出 `51d50e8…` 时退出码 2，job 随之失败，不会显示为通过。
- 结构校验：无 Tab、Ruby YAML 解析通过、关键行（dispatch 输入、精确 SHA checkout、`fetch-depth: 0`、定向+全量 pytest、复算脚本、artifact 上传）齐备。提交并推送后已以完整 SHA `249a4c9…` 手动触发首次运行（run 52984163437，结论 success，见 §三）；评审方仍须按 CR-015 §4 读取该 run 的 job steps、日志与 JUnit XML 后方可记为独立验证证据。

### 4. 未修改项

- 产品代码 `chanview/` 与规格 `specs/` 本轮均未修改；CR-002/CR-005 无新增测试（维持 CR-014 静态认可、待独立运行）。
- CR-006 复算脚本与资产未改动；本机完整历史 checkout 复跑结果见下，仍属实现方自报。

## 三、验证记录（实现方本地，2026-12-31）

- 全套测试（本机无 pytest 模块，用与既往回复一致的等价发现方式执行全部 `test_*`，`tests.test_engine + test_v2 + test_cr000 + test_cr003`）：**67/67 通过**（基线 66 项 + 新增 CR-001 真链路 1 项；CR-004 两项断言不变、仅固定时钟）。
- CR-006 复算：`python3 tests/reviews/assets/reproduce_cr006_impact.py` 退出码 0——
  两份 pinned CSV SHA-256 匹配；AFTER sample600/daily/30m 与保存资产一致；
  ASSETS before 内部一致性全 True；BEFORE（`51d50e8` 快照子进程重算）三数据集全部匹配；`RESULT: MATCH`。
- 定向复跑新增/改动用例单项通过：`test_cr001_gate_skipped_skip_log_and_json_payload`、`test_cr001_analyze_to_json_chain_and_http_handler`、`test_cr004_clean_bars_dedup_sort_and_row_drops`、`test_cr004_bar_hard_invariant_and_cleaning_ownership`。
- 环境边界（如实记录）：沙箱禁止监听 socket，本地未做真实 TCP 的 HTTP 请求，改以处理器级伪造连接验证 `do_GET` 全路径；socket 级冒烟留待 Actions/本机非沙箱环境。
- **GitHub Actions 实际运行（远程独立执行环境）**：本轮代码提交 `249a4c9a7b96aca33c6cca5480591ce4ca33766b` 推送 `develop` 后，以完整 SHA 手动触发 `ChanView Review Tests`，run [52984163437](https://github.com/Giiioat/ChanView/actions/runs/52984163437)（`workflow_dispatch`，head SHA 与输入 SHA 一致，`Verify requested commit` 步骤通过）**结论 success**：
  - `test` job：checkout / Python 3.11 / 定向 `tests/test_cr000.py tests/test_cr003.py` / 全量 `python -m pytest -q` / JUnit 产物上传，全部步骤 success；
  - `cr006-reproduce` job：精确 SHA 校验 + `reproduce_cr006_impact.py`，success（即远程完整历史下 before/after 均匹配、脚本退出 0）。
  - 此为**运行环境独立**的证据（GitHub-hosted runner，非实现方本机）；按 CR-015 §4，评审方仍须读取该 run 的 job steps/日志与 JUnit XML 后方可升级 Finding 状态，本回复不据此自封 Verified。其后的纯文档提交不改变代码与测试，代码证据仍以 `249a4c9…` 为准。

## 四、状态建议（待评审方独立复核，不自封 Verified）

| Finding | 实现方建议状态 | 说明 |
|---|---|---|
| CR-001 | FIXED（实现方自报，待评审复核） | 真链路已连通：合成序列经 `analyze()`（不注入）→ `_to_json()` → `server.H` 处理器响应，`gate_skipped` 计数与明细一致。待评审方以本轮精确 SHA 在 Actions 独立运行后确认。 |
| CR-002 | Needs Verification / Open（维持） | 本轮无变更；待工作流精确 SHA 独立运行证据。 |
| CR-004 | FIXED（实现方自报，待评审复核） | 测试已固定 `now`，不再依赖系统时钟；产品逻辑未改。待评审方独立运行确认。 |
| CR-005 | Needs Verification / Open（维持） | 本轮无变更；待工作流精确 SHA 独立运行证据。 |
| CR-006 | FIXED（实现方自报，待评审复核） | 本地完整历史双向复算 `RESULT: MATCH`；`cr006-reproduce` job 已在 run 52984163437 以精确 SHA `249a4c9…` 实际运行成功，待评审方读取该 run 后关闭。 |
| CR-015 基础设施 | 工作流已落地且首次真实运行成功 | run [52984163437](https://github.com/Giiioat/ChanView/actions/runs/52984163437)：`test` 与 `cr006-reproduce` 两 job 全步骤 success，JUnit XML 已上传。评审方按 CR-015 §4 读取 steps/日志/产物后方可记为独立验证证据。 |

后续动作：评审方按 CR-015 §4 读取 run 52984163437 的 job steps、日志与 JUnit XML，确认定向与全量 pytest 及 CR-006 复算的实际执行后，再行升级 CR-001/CR-002/CR-004/CR-005/CR-006 状态。

## 五、续轮优化（消除静默跳过假通过，2026-12-31）

审计发现多处测试在固化/缓存数据缺失时静默 `return` 或条件跳过主体，在干净 checkout 与 Actions 中会假通过（测试名义通过但断言未执行）。本轮仅改测试与索引状态文字，产品代码未改：

- `tests/test_cr000.py`：`test_cr001_real_series_all_segments_pass_gate`、`test_cr002_real_series_no_all_forming_formal`、`test_cr005_real_pinned_series_latest_known_posture`、`test_cr007_pen_endpoint_unchanged_envelope_diagnostic` 改为直接断言仓库已跟踪的 pinned fixture 存在，缺失即失败，并移除对被忽略 `data_cache/` 的回退。
- `tests/test_v2.py`：`test_d1_causal_nesting_executable_time`、`test_f1_generic_backtest_cache_only` 改用 pinned 30m 并以 assert 代替静默 return；`test_multilevel_nesting_and_linkage_shapes` 不再以 `data_cache` 是否存在决定被测序列；`test_g2_scan_codes_cache` 在 `server._bars_for` 边界注入 pinned 日线，保证真实 `scan_codes` 路径执行且不联网。
- `tests/test_engine.py`：`test_real_002466_cache_if_present` 改用 pinned 日线并以 assert 守卫，不再条件跳过。
- `tests/reviews/REVIEW-INDEX.md`：初版修正了 CR-006 行与 run 已运行事实不一致的问题；rebase 整合 CR-016（`edb6475`/`8d7bec0`）时冲突已按评审方结论解决——CR-001/002/004/005/006 已由 CR-016 **Verified**（run 52984163437，定向 33/33、全量 67/67、JUnit 0 skipped、CR-006 复算 MATCH），索引以 CR-016 口径为准，本节不再沿用“待评审读取”旧表述。
- `.github/workflows/chanview-review-tests.yml`：落实 CR-016 非阻断维护提示，pytest 固定为 run 52984163437 实测的 `9.2.0`（`pytest==9.2.0`），保证跨时间复现同一运行器。

验证（实现方本地）：全套 **67/67 通过**；`grep` 确认 `tests/test_*.py` 无 `if not …exists(): return` 静默跳过模式；`reproduce_cr006_impact.py` 退出 0、`RESULT: MATCH`。本提交（消除假通过 + pytest 固定）为 CR-016 Verified 代码 `249a4c9…` 之后的测试/工作流增强；新增改动在评审方复核前不自封状态，CR-016 既有 Verified 范围不变。

**Actions 回填**：代码提交 `4a0313455f983798a56e4155a6497bcddbea203d`（含 `e93d0a8` 消除假通过与 `4a03134` 固定 `pytest==9.2.0`）推送后以完整 SHA 触发，run [52986130756](https://github.com/Giiioat/ChanView/actions/runs/52986130756) **completed / success**（head SHA 与输入 SHA 一致，两个 job 的 `Verify requested commit` 均通过）：`test` job 定向+全量 pytest 与 JUnit 上传全步骤 success；`cr006-reproduce` job 复算 success。产物 `chanview-review-test-results`（artifact `18337653238`，digest `sha256:88c684…5c9`，2651 bytes）。评审方仍须按 CR-015 §4 读取该 run 的 steps/日志/XML 后方可将本轮增强记为独立验证。
