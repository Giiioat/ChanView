# CR-017 回复与落实记录（对应 CR-017-follow-up-review.md）

> 对应独立跟进审查 `CR-017-follow-up-review.md`（代码目标 `4a031345…`，评审方独立核验 run 52986130756：定向 33/33、全量 67/67、JUnit 0 skipped、CR-006 复算 MATCH；CR-001～CR-007 维持既有 Verified，无新 Finding）。
> 本回复为实现方记录，**不自封 Verified**；CR-017 的两项非阻断提示已落实，证据见下。

## 一、逐条核实与落实

| 编号 | CR-017 结论 | 核实 | 落实 |
|---|---|---|---|
| §3.3 | `test_real_002466_cache_if_present` 名称含 `if_present`，但行为已是缺失即失败，名称误导 | 属实 | 改名为 `test_real_002466_pinned_fixture`（`tests/test_engine.py`），注释明示非可选；断言不变 |
| §6 | 工作流注释“fixing the version keeps cross-time reproductions identical”表述过强；`ubuntu-latest` 镜像与 `python-version: "3.11"` 补丁仍浮动，pytest 间接依赖未锁 | 属实 | 注释改为准确口径：“固定 pytest 主包仅减少一个随时间变化的变量，不是完全可复现环境（runner 镜像仍浮动、传递依赖未锁）”；两个 job 的 Python 由 `"3.11"` 固定为实测的 `"3.11.18"` |

远端自动 CI：`975e032…` 自动 `push` run 52989923292 success。

## 二、CR-018 后续状态核查（非 CR-017Finding，仅记录）

- 远端已随 CR-018（`3856713`）启用 `push`/`pull_request` 自动触发，首次自动 run 52987375115 成功，本轮推送将再次实际触发（见回填）。
- 分支保护：以当前凭证查询 `GET /repos/Giiioat/ChanView/branches/develop/protection` 返回 **404 Branch not protected**；当前凭证对仓库的 permission 为 **read**，无权启用保护。按 CR-018 §5，启用 `develop` 分支保护/ruleset 并要求 `test`、`cr006-reproduce` 两个检查，仍待仓库管理员操作；在此之前 CI 失败可见但不阻断合并。

## 三、验证（实现方本地）

- 全套 67/67 通过（含改名用例）；`reproduce_cr006_impact.py` 退出 0、`RESULT: MATCH`；工作流 YAML 解析通过。
- 远端（已回填）：提交 `975e032d26f749e588c839890c4432e89bac0c29` 推送后自动触发 `push` run [52989923292](https://github.com/Giiioat/ChanView/actions/runs/52989923292)，**completed / success**，head SHA 与提交一致；`test`（含 Verify requested commit、安装、定向+全量、JUnit 上传）与 `cr006-reproduce` 两 job 全步骤 success；产物 `chanview-review-test-results`（id `18340345818`，2648 bytes，digest `sha256:be9844…284ab`）。评审方读取前不升级状态。

## 四、状态

CR-017 无新 Finding，既有 CR-001～CR-007 Verified 范围不变。本轮仅测试命名与工作流注释/版本固定，无产品代码或规范变更。
