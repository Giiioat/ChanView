# ChanView 测试执行基础设施跟进记录（CR-015）

- Review ID：CR-015
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`ee5f46b7cd00031ea2eae24644b43b99ccff6566`
- Review-artifact HEAD at review start：`ee5f46b7cd00031ea2eae24644b43b99ccff6566`
- Review type：testing-infrastructure follow-up（不是产品算法审查）
- Product/source-code changes by reviewer：none

## 1. 目的与结论

CR-014 的主要执行障碍是审查容器无法解析 GitHub 域名，导致无法 clone 精确 commit；GitHub Connector 虽能读取 Git Tree 和单个文件，但不能提供完整仓库归档到本地执行环境。用户同意采用 GitHub 云端测试方案，并要求将方案写入 review 治理文档。

**结论：ChanView 应增加一个可按精确 commit SHA 手动触发的 GitHub Actions 测试工作流。** 工作流在 GitHub-hosted runner 中 checkout 指定 SHA、验证实际 checkout SHA、运行定向 pytest 和全量 pytest，并保存测试报告。这样测试不再依赖 Reviewer 容器的 DNS/网络。

本记录只确立测试基础设施方案和审查证据标准；**不代表工作流已经添加、执行或通过**。由 Opus/仓库维护者实现工作流后，Reviewer 再独立检查配置并读取实际 Actions 运行结果。

## 2. Repository state checked

- GitHub `develop` HEAD：`ee5f46b7cd00031ea2eae24644b43b99ccff6566`。
- 该 commit 的递归 Git Tree 已成功读取；树中没有 `.github/workflows/` 文件或现有 Actions workflow 定义。
- 对精确 commit `ee5f46b7...` 查询 `push` 事件的 Actions runs：空列表。
- README 声明项目支持 Python 3.11+、核心运行时仅使用 Python 标准库；测试可用 pytest 执行。仓库树中未发现 `pyproject.toml`、`requirements.txt` 或 `setup.py` 依赖清单。
- 本轮未在 Reviewer 容器执行 pytest；本记录不提供任何测试通过结论。

## 3. Proposed workflow

建议新增：`.github/workflows/chanview-review-tests.yml`。

工作流采用 `workflow_dispatch`，要求输入完整 commit SHA。关键要求：

1. `actions/checkout` 必须 checkout 输入的 SHA，而不是默认分支当前 HEAD。
2. 设置 `fetch-depth: 0`，保留 Git 历史；CR-006 复算脚本需要访问历史 commit（例如 `51d50e8...`）。
3. 使用 Python 3.11（项目声明的最低支持版本），安装 pytest；当前仓库没有依赖清单，不应臆造额外运行时依赖。
4. checkout 后执行 `git rev-parse HEAD`，并与请求的 SHA 比较；不一致立即失败。
5. 至少执行以下命令并保留完整日志：
   ```bash
   python -m pytest -q tests/test_cr000.py tests/test_cr003.py
   python -m pytest -q
   ```
6. 使用 `if: always()` 上传 JUnit XML/诊断产物，确保失败时仍可查看结果。
7. CR-006 复算可作为单独步骤或独立 job；在执行前必须确认脚本所需的 ignored `data_cache` 输入已被可靠提供。不得因脚本输入缺失而把该步骤标成通过，也不得把它与 pytest 结果混为一谈。

建议的核心 YAML 结构（供 Opus 实现时参考；不是已提交的工作流）：

```yaml
name: ChanView Review Tests

on:
  workflow_dispatch:
    inputs:
      commit:
        description: "Full commit SHA to test"
        required: true
        type: string

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ inputs.commit }}
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Verify requested commit
        env:
          REQUESTED_COMMIT: ${{ inputs.commit }}
        run: |
          actual="$(git rev-parse HEAD)"
          test "$actual" = "$REQUESTED_COMMIT"

      - name: Install test runner
        run: |
          python -m pip install --upgrade pip
          python -m pip install pytest

      - name: Run focused review tests
        run: |
          python -m pytest -q tests/test_cr000.py tests/test_cr003.py

      - name: Run full test suite
        run: python -m pytest -q

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: chanview-review-test-results
          path: |
            .pytest_cache/
          if-no-files-found: ignore
  ```

Opus 可改进 JUnit XML 输出与 artifact 内容；重点是精确 SHA、可重复命令、失败日志可读和历史可用。不要将 `.pytest_cache` 当作测试报告的唯一产物。

## 4. Reviewer evidence rules for Actions

后续使用 Actions 作为独立运行证据时，Reviewer 必须：

- 记录 workflow 名称、run ID、触发事件、目标 commit SHA、run 结论和执行时间。
- 核对 job 的 checkout SHA 与本轮 code-under-review 完全一致；仅凭 run 页面标题或分支名不够。
- 读取 job steps 与日志，确认目标 pytest 命令实际执行，而不是只看绿色状态。
- 若有条件，下载并检查 JUnit XML/artifact；失败测试必须记录具体断言与 traceback。
- 区分 Reviewer 读取并核验的 Actions 结果、Opus 自报结果和用户提供截图/文本。后两者不能自动标为 Reviewer 独立验证。
- 定向测试通过不等于全量测试通过；全量测试通过也不自动证明理论解释正确，Finding 的 Verified 范围仍限于实际覆盖的行为。
- 如果目标 SHA 没有 workflow run，状态仍是未运行/未验证；不得把“没有 CI 失败记录”解释为测试通过。

## 5. Execution boundary and next actions

当前 GitHub 工具可读取 workflow runs、job steps、job logs 和 artifacts，也可在权限允许时重跑失败 job；当前连接没有发现创建/dispatch workflow 的可用动作。因此：

1. Opus/仓库维护者在仓库添加上述 workflow。
2. 提交后由仓库维护者在 GitHub Actions 页面手动运行，并输入待审查的完整 SHA；也可用有权限的 GitHub CLI/API 触发。
3. 将 run URL/ID 及目标 SHA 告知 Reviewer。
4. Reviewer 通过 GitHub 工具独立读取步骤、日志和产物，再按 CR-001/002/004/005/006 的实际覆盖范围更新 Finding 状态。

CR-014 的未运行事实不因本方案而改变。CR-001、CR-002、CR-004、CR-005 仍未由 Reviewer 验证；CR-006 仍为 Coverage Gap / Open，直到其 before/after 复算在满足输入条件的完整 checkout 中被独立执行。

## 6. Self-audit

- **Scope：** 只审查测试执行基础设施和证据标准；没有审查或修改产品算法。
- **Evidence：** 精确 HEAD、Git Tree、README 和 Actions runs 均通过 GitHub 接口读取；没有本地 pytest 运行结果。
- **Limitations：** workflow 尚不存在，示例 YAML 尚未在 GitHub Actions 上验证；artifact 配置只是参考骨架，Opus 实现时应确保生成可读的 JUnit XML，而非仅上传 pytest cache。
- **Conclusion：** 采用精确 SHA 的手动 Actions 测试工作流，是当前 DNS 障碍下最可靠、可审计的测试执行路径。
