# CR-029：/api/multi 1 分钟定位级缺失排查

- Date: 2027-01-01
- Reviewer: ChatGPT independent reviewer
- Branch: develop
- Code-under-review SHA: 6ee3f92068d4a3367fc8976cd9156ca6b0946ae0
- Review-artifact HEAD at review start: 6ee3f92068d4a3367fc8976cd9156ca6b0946ae0
- Review type: focused follow-up / API data-availability investigation

## 1. User-reported symptom and scope

用户明确报告：多级别页面调用 /api/multi 时看不到 1 分钟数据。本轮只调查该入口及其页面消费路径，不把 CLI fetch 或独立 /api/analyze?period=1m 的行为当作本次故障证据。

## 2. Governing documents and repository state

已重新解析 GitHub develop HEAD，当前为 6ee3f92068d4a3367fc8976cd9156ca6b0946ae0。该 HEAD 是 CR-028 报告及索引文档提交；其父提交为 bc3813a37a9864a806562b12e9be6b7a91536584。本轮没有把 CR-028 文档提交误判为产品代码修复。

已重读 REVIEW-PROTOCOL.md、REVIEW-BASELINE.md、REVIEW-INDEX.md、CR-028-follow-up-review.md、specs/chan108-v1.md（尤其 §11.1、§11.3、§11.4）。

适用项目合同：§11.1 规定 1m/5m 在 30m 骨干下作为独立拉取的细周期定位级，并在来源中明示；它们不是从 30m 反向聚合生成。§11.3/§11.4 规定未完成尾K处理及数据清洗。

## 3. Actual execution path

1. chanview/server.py::H.do_GET 处理 /api/multi，定义内部 _chain_fetch。
2. _chain_fetch 首先调用 fetch_period(code, period=period, count=count, prefer=prefer)；成功后尝试缓存并返回数据源名称。
3. 若实时拉取抛错，_chain_fetch 尝试读取该周期缓存，再经 clean_bars 清洗；缓存没有有效数据时重新抛出原异常。
4. chanview/sources.py::build_level_chain_for 先选择骨干，再对 PERIODS[:idx] 中比骨干更细的周期逐一调用 fetch_fn。30m 骨干时会单独尝试 1m 和 5m。
5. 细周期调用异常时，当前实现直接 continue；清洗后为空也不会加入 levels / sources。因此 1m 可能完全从响应中消失，且没有失败原因或 unavailable 状态。
6. server.py 仅把 res[levels] 中实际存在的级别写入 payload[levels]。
7. static/app.js::renderMultiCharts 只对 d.levels[lv] 存在的级别创建图表；缺失级别被直接跳过。文本面板虽会显示“无数据”，但没有请求失败、缓存缺失、清洗后为空等具体诊断。

## 4. Finding

| Finding | Severity | Status | Confidence |
|---|---:|---|---|
| API-001 — 细周期定位级拉取失败时被静默省略，API 无法说明 1m 缺失原因 | P1 | Confirmed（诊断/API 行为缺陷）；实时数据源根因未验证 | 代码路径 High；实时数据源根因未知 |

### API-001 — 细周期定位级拉取失败时被静默省略

**Rule basis:** confirmed project decision, specs/chan108-v1.md §11.1：比骨干更细的周期单独拉取并在来源中明示。本 Finding 针对 API 可观测性和级别可用性报告，不声称违反缠论理论。

**Code locations:** chanview/server.py::H.do_GET 的 /api/multi 内部 _chain_fetch 与响应组装；chanview/sources.py::build_level_chain_for 的 PERIODS[:idx] 细周期循环；static/app.js::renderMultiCharts 的级别绘制逻辑。

**Confirmed behavior:**
- 30m 骨干会使 1m 和 5m 作为独立定位级被尝试。
- 定位级实时拉取及缓存回退都失败时，build_level_chain_for 捕获异常并 continue。
- 拉取返回数据但 clean_bars 清洗后为空时，该级别同样不会进入响应。
- API 只返回成功级别及其 source，不返回每级状态、尝试的数据源或失败原因。
- 前端对缺失级别直接不创建图表。文本摘要可显示“无数据”，但无法区分数据源失败、缓存缺失、源返回空数据或清洗后为空。

**Not established:**
- 本轮没有执行真实 /api/multi?code=002466 请求。
- 没有收到当前浏览器响应、服务端日志或东方财富/新浪原始错误。
- 因此不能确认是东方财富失败、新浪失败、两者都失败、缓存缺失，还是清洗移除了全部 1m 数据。外部数据源根因仍未验证。
- fetch_period 已定义 1m → Eastmoney klt=1 和 Sina scale=1 的映射；映射存在不等于供应商当前确实返回有效数据。

**Existing test gap:**
- tests/test_v2.py::test_backbone_chain_single_source_aggregation 使用 fake fetcher：Sina 30m 骨干成功，其他周期抛错。它验证粗周期由骨干聚合，但没有验证定位级失败诊断，也没有验证真实 1m 成功。
- CR-027 的真实数据基准只有 30m；规格明确记录 1m/5m 尚无入库真实夹具。
- 当前证据中没有实时数据源集成测试结果。

**Required Opus response / repair acceptance criteria:**
1. 保留每个周期的拉取诊断：尝试的数据源、各数据源错误、缓存回退结果、原始 K 线数量、清洗后数量及最终来源。
2. API 对每个请求级别返回明确状态，至少区分 available、unavailable、empty_after_cleaning；不能仅因骨干链成功就推断所有级别可用。
3. 保持 §11.1 来源语义：不得用 30m 伪造 1m，也不得将 1m 价格混入骨干比较。
4. 增加确定性测试：1m 拉取成功；数据源失败但缓存回退成功；两个数据源及缓存均不可用；数据源返回 K 线但清洗后为空；30m 链成功同时 1m 返回准确失败状态。
5. 在有网络的环境真实调用 /api/multi?code=002466，记录供应商响应/错误及返回的 1m 数量。仅 mock 测试不能证明当前数据源可用性。

## 5. Tests and execution evidence

- Reviewer performed static GitHub source inspection only.
- No pytest command was run locally or remotely for this focused issue.
- No live API request or real provider request was run.
- CR-028 的 Actions 结果不是本次新增 1m 实时数据源路径的验证证据，不在此复用。

## 6. Three-pass self-audit

- **Pass A — Rule and scope:** 区分 §11.1 项目决策与供应商行为；没有推断外部网络条件下 1m 必须始终可用。
- **Pass B — Code and execution:** 追踪 server fetch/cache fallback → build_level_chain_for → response assembly → frontend chart creation。实时网络/供应商行为仍未测试。
- **Pass C — Consistency and falsifiability:** 最强替代解释是供应商当前可能返回有效 1m 数据，而用户当前实例存在其他问题。因此实时根因明确标为未验证。若真实响应含有带 K 线的 levels.1m，则可否证“本次症状由该静默省略分支导致”的推断，但不会消除失败时缺乏诊断这一已确认问题。

## 7. Conclusion

API-001 是已确认的可观测性/API 行为缺陷：/api/multi 可以静默省略 1m 定位级，且没有向 UI 提供缺失原因。真实外部故障原因尚不清楚。Opus 应增加逐级诊断和确定性测试，再用真实数据源复现。Reviewer 未修改产品/源码/测试/规格文件，也未将任何修复标记为已验证。