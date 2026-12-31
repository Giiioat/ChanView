# ChanView 独立跟进复审（CR-012）

> Review date: 2026-12-31  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review / review-artifact HEAD at review start: `9018ea644807a0c9876d1519008c66a33fad7643`  
> Previous reviewed code snapshot: `02f6663aecd53d372b59d16af0a114d81ef26c52`  
> Review type: independent follow-up review  
> Product/source-code changes by reviewer: none

## 1. Scope and conclusion

本轮按 Review Protocol 复核 Opus 在 `9018ea6` 提交的 CR-006 补强，重点检查：

1. Lesson 71 §7 outcome-2 的生产路径 spy 与省略 P5 负对照；
2. 固化数据、SHA-256 manifest 及 before/after 复算脚本；
3. 代码/测试变更范围与运行验证证据。

**结论：CR-006 的两项源码级覆盖补强已具备可审查的测试/脚本实现，但本轮未能独立运行测试或数据复算，故 CR-006 仍为 P1 / Coverage Gap / Open（待运行验证）。** 本轮未发现足以新增实现缺陷 Finding 的静态证据。

## 2. Repository reconstruction

- 审查开始时 `develop` HEAD：`9018ea644807a0c9876d1519008c66a33fad7643`。
- 重读：`REVIEW-PROTOCOL.md`、`REVIEW-BASELINE.md`、`REVIEW-INDEX.md`、CR-007 合并报告、CR-010、CR-011、`CR-010-CR-011-response.md`、`specs/chan108-v1.md` 及目标提交的相关代码/测试/资产。
- 比较 `02f6663...` 到 `9018ea6...`：5 个提交；变更文件为 CR-010/CR-011 回复、CR-010/CR-011 报告、Review Index、CR-006 数据 manifest、两份 CSV、复算脚本和 `tests/test_cr003.py`。没有 `chanview/` 或 `specs/` 产品代码/规范改动。
- 因而本轮是测试与复算资产补强，不是产品算法修复。目标生产引擎代码自上一轮代码快照后没有变化。

## 3. CR-006 outcome-2 production-path test

新增测试：`test_cr006_para7_outcome2_production_path_spy_and_negative_control`。

静态检查确认：

- spy 包装 `chanview.engine._std_feature`，通过 `build_segments()` 实际调用路径捕获传入的特征元素及标准化输出；
- 正向断言要求目标方向的调用输入中出现 `first_pen == 5`，并且标准化输出包含 `(first_pen, last_pen) == (3, 5)`；
- 对正向和价格镜像方向分别执行；
- 负对照再次调用 `build_segments()`，在每次 `_std_feature` 调用前过滤 `first_pen == 5`，并断言最终 Segment 摘要从三段确认/尾段结构变为单一未确认段，且与正向结果不同；
- monkeypatch 在 `finally` 中恢复原函数，避免测试结束后污染模块状态。

这比 CR-011 中手工构造 `_FE` 的断言更直接地连接了生产路径、P5 恢复、标准特征序列和最终 Segment 输出。负对照也不仅比较中间元素，而是断言最终输出发生变化。

限制：本轮未运行该测试，故上述为源码静态检查结论，不是运行通过结论。负对照过滤的是所有生产调用中 `first_pen == 5` 的元素；该测试将此作为 P5 省略干预。当前断言足以表达该 fixture 的干预意图，运行结果仍须独立验证。

**评价：先前的生产路径观测/负对照源码缺口已补；运行时证据待补。**

## 4. CR-006 real-data before/after reproduction

### 4.1 固化输入

新增：
- `tests/reviews/assets/data/sz002466_qfq.csv`
- `tests/reviews/assets/data/sz002466_30m_sinaraw.csv`
- `tests/reviews/assets/cr006-data-manifest.json`

manifest 记录：
- 日线 CSV SHA-256：`3d9abac0aa261e6f612f856759e60c1bf00e130fdd5eb603743b073b1b05e2fd`，641 行数据；
- 30m CSV SHA-256：`49166804a278bd9c353f4f5b206b48aa8fd0a381921357b758b7930a9dc81d0b`，5000 行数据；
- before 代码 SHA：`51d50e8752d782e0e474af5ed5d0ef94331dd56f`；
- after 代码 SHA：`ac62ab4e06735bf020bd7d2c5e4a723ea023aae6`。

文件已纳入仓库，不再依赖被忽略的 `data_cache/` 输入目录。

### 4.2 脚本静态检查

`reproduce_cr006_impact.py` 现在：

1. 检查固化 CSV 的 SHA-256；
2. 用当前 checkout 代码计算 after，并与 `cr006-impact-summary.json` 中 after 指标和线段明细比较；
3. 检查 before JSON 与汇总表中的 before 计数一致性；
4. 通过 `git archive 51d50e8...` 导出旧代码快照，在独立子进程中用相同输入重算 before；
5. 将重算 before 与 `cr006-impact-before.json` 逐数据集完整比较；
6. 将缺输入/哈希不符/无法导出旧快照作为非成功退出（1 或 2）。

脚本对 before 使用独立子进程，避免将当前进程已加载的 `chanview` 模块误当成旧版本模块。数据路径指向仓库内固化资产。静态检查未发现上一轮“只复算 after、依赖 ignored cache”的原问题仍然存在。

注意：manifest 的 after SHA 是 `ac62ab4...`，不是本轮 review-artifact HEAD `9018ea6...`。这与代码目标不同并不自动构成错误：从 `ac62ab4...` 到 `02f6663...` 再到 `9018ea6...` 的本轮已检查变更没有修改 `chanview/` 生产代码；after 数据复算所指的算法代码仍是 ac62ab4 的生产代码版本。脚本没有在运行时强制检查当前 HEAD/source tree 与该 SHA 一致，因此运行时应在仓库记录的对应代码状态执行，不应将任意后续产品代码版本的运行结果冒称为该 after SHA 的复算。

**评价：before/after 复算实现及固定输入已补齐源码；实际复算待 Reviewer 独立运行。**

## 5. Tests and CI

本轮尝试执行：
```bash
git clone -q https://github.com/Giiioat/ChanView.git /tmp/chanview-review
```

命令在 clone 阶段失败：运行环境无法解析 `github.com`（`Could not resolve host: github.com`）。因此没有本地 checkout，也没有执行 pytest 或复算脚本。

对目标 commit `9018ea6...` 查询 GitHub Actions push workflow runs，返回空列表。当前没有可检查的目标 SHA Actions 运行记录。

因此：
- Reviewer-run targeted tests：**not run**；
- Reviewer-run full pytest suite：**not run**；
- Reviewer-run real-data before/after reproduction：**not run**；
- Opus 回复中的 62/62 与 `RESULT: MATCH`：仅为实现方自报，不能记为 Reviewer 验证。

## 6. Finding disposition

| Finding | Severity | 本轮结论 | 状态 |
|---|---:|---|---|
| CR-003 | P1 | 本轮生产引擎未改；沿用 `ac62ab4...` 上既有验证范围，本轮未重测。 | Verified（carry-forward，仅限既有范围） |
| CR-006 | P1 | spy/负对照、固定数据及 before/after 脚本已在源码层补齐；缺独立运行证据。 | **Coverage Gap / Open（待运行验证）** |
| CR-007 | P1 | 本轮相关生产实现未改；沿用 `ac62ab4...` 上既有验证范围，本轮未重测。 | Verified（carry-forward，仅限既有范围） |

CR-006 状态变化的证据 delta：
- CR-011 时：测试手工构造 FE，未观测生产调用；脚本只复算 after，依赖 ignored cache。
- 本轮：新增生产路径 spy、P5 过滤负对照、两份固定 CSV、SHA-256 manifest、旧快照子进程 before 重算。
- 仍未完成：Reviewer 独立执行。故本轮认可源码级补强，但不把 Opus 自报结果升级为 Verified，也不关闭 Finding。

## 7. Required next action

在具备仓库 checkout 和完整 Git 历史的环境中，执行：

```bash
python -m pytest -q tests/test_cr003.py
python -m pytest -q
python3 tests/reviews/assets/reproduce_cr006_impact.py
```

记录实际 checkout SHA、Python/pytest 版本、每条命令的退出码与完整结果。复算脚本必须在其 after 算法代码与 manifest 声明的 `ac62ab4...` 一致的代码状态下执行；before 代码由脚本固定导出 `51d50e8...`。

## 8. Three-pass self-audit

- **Pass A — Rule and scope:** 重读规范 §5 与 baseline，区分 Lesson 71 §7 原文、用户对 outcome-2 的方案 (a) 裁决和测试工程实现；没有将 Opus 回复当作规范。
- **Pass B — Code and execution:** 检查 spy、负对照、数据 manifest、复算脚本及 commit diff；未运行测试，未声称运行通过。
- **Pass C — Consistency and prior conclusion:** 对 CR-011 的两项缺口逐项核对新证据；认可源码补强，不接受自报测试替代独立执行；没有发现需要新增 Finding 的已证实实现缺陷。

## 9. Final conclusion

CR-006 的源码级测试与数据复算缺口已得到实质补强；但由于本轮执行环境无法从 GitHub clone，且目标 SHA 没有 Actions 运行记录，独立运行证据尚缺。**CR-006 保持 P1 / Coverage Gap / Open，等待 Reviewer 实际运行定点测试、完整测试和 before/after 复算。**

本轮未修改产品代码、测试代码或规范；仅完成审查。
