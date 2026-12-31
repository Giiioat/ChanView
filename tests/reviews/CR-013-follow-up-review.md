# ChanView 独立验证跟进（CR-013）

- Review ID：CR-013
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`9018ea644807a0c9876d1519008c66a33fad7643`
- Review-artifact HEAD at review start：`1affe8366eee37074094891d0594c46bb9a8441a`
- 输入归档：用户提供的 `ChanView-develop.zip`
- 归档 SHA-256：`c1fbebc559940ad9ea4efef9d2299b58437c7b474bc02958ad8618659b367b60`

## 1. 范围与结论

本轮针对 CR-012 明确留下的执行验证事项，使用用户提供的最新代码归档独立运行测试和 CR-006 影响复算脚本。没有修改产品代码、测试代码或复算脚本。

**结论：CR-006 的生产路径测试覆盖已由 Reviewer 独立运行并通过；当前版本的 after 数据结果也全部与保存的 after 资产一致。CR-006 仍暂列 P1 / Coverage Gap / Open，但状态应收窄为“生产路径运行验证完成；before 旧版本独立复算未完成”。** 唯一未完成的是复算脚本需要 Git 历史导出 `51d50e8...` 的 before 快照，而用户提供的 ZIP 不包含 `.git`。

本轮没有发现新的产品实现缺陷。CR-003、CR-007 不因本轮测试通过而扩大其既有 Verified 范围；其原有结论继续按此前精确代码 SHA 和证据范围保留。

## 2. 代码快照识别

GitHub `develop` 当前 HEAD 为 `1affe8366eee37074094891d0594c46bb9a8441a`。比较 `9018ea6...` 到该 HEAD，只有两个 review-documentation 变更：
- 新增 `tests/reviews/CR-012-follow-up-review.md`；
- 修改 `tests/reviews/REVIEW-INDEX.md`。

没有产品代码、测试代码或复算资产变化。因此本轮运行对象对应 CR-012 所审查的代码状态 `9018ea6...`；归档本身没有 Git 元数据，不能仅凭归档证明整个 tree SHA，但以下关键文件与 GitHub 上该精确 commit 的 Git blob SHA 完全一致：

| 文件 | GitHub commit blob SHA | 归档文件 blob SHA | 结果 |
|---|---|---|---|
| `tests/test_cr003.py` | `e2e9e08a6d4c305aeb7446e096252b193669f06d` | `e2e9e08a6d4c305aeb7446e096252b193669f06d` | Match |
| `chanview/engine.py` | `0908e1b0a280de6fd36eb9b255db106afe8d5f04` | `0908e1b0a280de6fd36eb9b255db106afe8d5f04` | Match |
| `chanview/data.py` | `260b4f045c102bb1b123183c0ca10d8fadbf8e7d` | `260b4f045c102bb1b123183c0ca10d8fadbf8e7d` | Match |
| `tests/reviews/assets/reproduce_cr006_impact.py` | `3b06642c670c61e228bbeb458ec28d2f6722ec79` | `3b06642c670c61e228bbeb458ec28d2f6722ec79` | Match |
| `tests/reviews/assets/cr006-data-manifest.json` | `8b5ec6fd7ad6929a360bd9e42de11e3dc2c53b7c` | `8b5ec6fd7ad6929a360bd9e42de11e3dc2c53b7c` | Match |

以上覆盖了本轮定向测试、生产算法、输入加载和影响复算所依赖的关键文件。

## 3. Reviewer-run tests

执行环境：
- Python：3.13.5
- pytest：9.0.2
- 工作目录：解压后的用户归档 `ChanView-develop`
- 归档没有 `.git` 目录。

### 3.1 CR-003 定向测试

命令：

```bash
python -m pytest -q tests/test_cr003.py
```

结果：

```text
...................                                                      [100%]
19 passed in 0.12s
```

退出码：0。

### 3.2 全量测试

命令：

```bash
python -m pytest -q
```

结果：

```text
..............................................................           [100%]
62 passed in 0.22s
```

退出码：0。

因此，CR-006 新增的 `test_cr006_para7_outcome2_production_path_spy_and_negative_control` 已包含在全量测试中并通过。该测试在正向和镜像方向观察生产 `build_segments()` 调用中的标准特征序列输入/输出，检查 P5 进入并与 P3 合并为覆盖 3..5 的元素；再通过过滤 P5 的负对照，断言最终 Segment 结果发生变化。这里记录的是实际测试通过，不只是静态检查测试断言。

## 4. CR-006 数据复算

执行命令：

```bash
python3 tests/reviews/assets/reproduce_cr006_impact.py
```

### 4.1 已完成并通过的部分

输入数据 SHA-256：
- daily：匹配；
- 30m：匹配。

当前代码 after 复算：
- sample600：24 segments / 2 centers / 1 higher center / 7 signals；与保存的 after 明细和汇总一致；
- daily：9 segments / 1 center / 0 higher centers / 0 signals；一致；
- 30m：73 segments / 14 centers / 13 higher centers / 37 signals；一致。

保存的 before 明细与汇总中的 before 字段内部一致性检查，三个数据集均为 True。注意这只是资产之间的一致性检查，不是旧代码复算。

### 4.2 未完成的部分

脚本尝试通过：

```bash
git archive 51d50e8752d782e0e474af5ed5d0ef94331dd56f
```

导出修复前快照，但归档没有 `.git`，因此返回：

```text
fatal: not a git repository (or any of the parent directories): .git
BEFORE: cannot export snapshot 51d50e8752d782e0e474af5ed5d0ef94331dd56f
RESULT: INCOMPLETE (before figures could not be recomputed)
```

脚本退出码：2（INCOMPLETE），不是数据 MISMATCH。故不得将本轮描述为完整 before/after MATCH。

## 5. CR-006 状态变化与证据 delta

| Finding | Severity | 本轮结论 | 状态 |
|---|---|---|---|
| CR-006 | P1 | 生产路径 spy/负对照和双方向测试已独立运行通过；固定数据 hash 与当前 after 复算均匹配；before 旧快照未能从无 Git 元数据的归档导出并重算。 | **Coverage Gap / Open（生产路径运行验证完成；before 复算待完成）** |

相对 CR-012 的证据增量：
1. CR-012 中“Reviewer 未运行定向测试和全量测试”的限制已解除：19/19 与 62/62 均由 Reviewer 独立运行通过。
2. CR-012 中“Reviewer 未运行复算”的限制部分解除：数据 SHA、三个数据集 after 结果和 before 资产内部一致性均已实际检查。
3. before 旧代码快照仍未重算；不能将保存的 before 资产内部一致性视为独立复现，也不能据此关闭全部 CR-006 证据缺口。

## 6. 下一步

若要完全关闭 CR-006 的历史影响复算项，需要在有 Git 对象数据库、包含 commit `51d50e8752d782e0e474af5ed5d0ef94331dd56f` 的仓库 checkout 中运行同一脚本，或提供该精确 commit 的完整源码快照。不得用当前代码替代 before 代码。

## 7. 三轮自审

- **规则/范围：** 本轮只更新 CR-006 的执行证据；不将工程测试通过等同于原文理论证明。
- **实现/执行：** 定向测试、全量测试和复算脚本均由 Reviewer 实际执行；明确记录复算脚本退出码 2 及 before 快照失败原因。
- **反证/历史一致性：** 生产路径 spy/负对照通过足以解除此前的运行时未验证状态，但不能证明旧版本 before 指标。保留 CR-006 稳定 Finding ID，并缩小 Open 的剩余范围，不将其误标为 Verified。

## 8. 最终结论

本轮确认：最新归档中的 CR-006 生产路径测试通过，全量 62 项测试通过，当前版本的 after 数据复算全部匹配。CR-006 不再是“生产路径测试尚未独立运行”的状态；剩余未完成项仅为 before 旧代码快照的独立复算。

**CR-006 继续保持 P1 / Coverage Gap / Open（生产路径运行验证完成；before 旧快照复算待完成）。**

本轮没有修改任何产品代码、测试代码或复算脚本。
