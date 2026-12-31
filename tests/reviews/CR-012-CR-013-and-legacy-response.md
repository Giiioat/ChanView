# CR-012 / CR-013 回复与 CR-001/002/004/005 运行时补强记录

> 对应 `CR-012-follow-up-review.md`、`CR-013-follow-up-review.md`，并顺带处理
> `REVIEW-INDEX.md` 中 CR-001/CR-002/CR-004/CR-005 的运行时未验项。
> 本回复区分评审方独立证据、实现方本地证据与仍待评审方复核的事项；实现方不自封 Verified。

## 一、CR-012 / CR-013 核实结论

| 项目 | 评审结论 | 本回复核实 |
|---|---|---|
| CR-006 spy/负对照 | CR-012 静态认可源码补强但未运行；CR-013 已在归档中独立运行定向 19/19 与全量 62/62 并通过 | 接受 CR-013 的执行证据增量。生产路径 spy、P5 过滤负对照及正反方向断言均已由评审方实际运行，不再只是实现方自报。 |
| CR-006 数据/hash/after | CR-013 独立运行确认两份 pinned CSV SHA-256 匹配，sample600/daily/30m 的 after 与保存资产一致 | 接受。 |
| CR-006 before | CR-013 因 ZIP 无 `.git`，无法导出 `51d50e8`，脚本退出码 2，只能证明资产内部一致，不能证明旧代码复算 | 属实。本轮在包含完整 Git 历史的本地 checkout 中运行同一脚本，`git archive 51d50e8…` 导出旧快照后三数据集 before 全部匹配，退出码 0。脚本同时完成 `RESULT: MATCH`。这属于实现方本地完整历史复算；评审方仍可在其完整 checkout 中复跑同一命令确认。 |
| CR-003 / CR-007 | 沿用 `ac62ab4` Verified，本轮不扩大范围 | 接受。本轮未改 `chanview/` 产品算法，新增仅为测试与文档。 |

## 二、本轮优化（`tests/test_cr000.py`，仅测试）

### CR-001：`gate_skipped` 端到端运行时可见性
- 新增 `test_cr001_gate_skipped_skip_log_and_json_payload`：
  - `build_segments(..., skip_log=...)` 对无重叠候选记录 `pen_start/direction/common_low/common_high`；
  - `cli._to_json`（`/api/analyze` 与 `/api/multi` 共用）输出 `counts.gate_skipped` 与顶层明细；
  - 载荷可 JSON 序列化。
- 真实序列测试由原来依赖被忽略的 `data_cache/` 改为优先读取仓库固化数据
  `tests/reviews/assets/data/sz002466_30m_sinaraw.csv`，干净 checkout 可运行。

### CR-002：all-unknown/forming 与混合合同
- 新增 `test_cr002_all_unknown_or_forming_coarse_cannot_be_formal`：
  一个粗级别为 `forming`、另一个为 `unknown` 时，`build_formal_linkage` 必须 `formal=False`。
- 保留原 all-forming 与 confirmed+forming 混合中立合同测试。
- 真实 30m→daily→weekly 联立测试改用固化数据。

### CR-004：`clean_bars` 集中校验
- 新增 `test_cr004_clean_bars_dedup_sort_and_row_drops`，确定性覆盖：
  - 时间排序；
  - 重复时间戳 keep-last；
  - non-finite 行删除；
  - OHLC 非正/close 越界行删除；
  - still-forming tail 删除；
  - 索引重排。
- 原有 `Bar` 硬不变量与 open 越界由 `clean_bars` 删除的测试保留。

### CR-005：latest-known-posture
- 新增 `test_cr005_real_pinned_series_latest_known_posture`：在 pinned 002466 30m 真实数据上验证：
  - 首个 `higher_consolidation` 在 `confirm_idx=494` 才可知；
  - 其前状态仍为 `consolidation` 且 `known_higher_center=None`；
  - 到 494 时状态切换为 `higher_consolidation`，`state_since_idx=494`，provenance 为 0；
  - 到下一 higher consolidation 的 782 时被后续已确认姿态取代，provenance 更新为 1。
- 原合成 lifecycle 测试保留，覆盖之后确认的 trend_up 取代 higher consolidation。

### CR-007 测试数据路径
- 真实日线用例优先读取固化 CSV，不再因 `data_cache/` 被忽略而在干净 checkout 中静默跳过。

## 三、验证记录

- 本地复算：`python3 tests/reviews/assets/reproduce_cr006_impact.py`
  - DATA daily/30m SHA-256：匹配；
  - AFTER sample600/daily/30m：全部匹配；
  - ASSETS before 内部一致性：全部 True；
  - BEFORE sample600/daily/30m（`51d50e8` 导出快照子进程重算）：全部匹配；
  - `RESULT: MATCH`，退出码 0。
- 本地全套测试（本机无 pytest 模块时用同等测试发现方式执行全部 `test_*`）：`66/66 passed`。
  - 新增 CR-001/002/004/005 运行时用例 4 项；
  - CR-013 已独立验证的 62 项基线未改变产品逻辑。
- 产品代码：`chanview/` 与 `specs/` 本轮未修改。

## 四、状态建议（待评审方复核）

| Finding | 实现方建议状态 | 说明 |
|---|---|---|
| CR-001 | FIXED（实现方自报，待评审复核） | 门控、skip_log、JSON/API 共用载荷均有运行时测试；仍待评审方独立运行。 |
| CR-002 | FIXED（实现方自报，待评审复核） | all-forming、forming+unknown、混合中立合同与真实联立均有测试。 |
| CR-003 | Verified（沿用评审结论） | 不扩大范围。 |
| CR-004 | FIXED（实现方自报，待评审复核） | Bar 硬不变量与 `clean_bars` 集中清洗均有确定性测试。 |
| CR-005 | FIXED（实现方自报，待评审复核） | 合成 lifecycle + pinned 真实 30m 姿态切换均有测试。 |
| CR-006 | FIXED（实现方自报，待评审复核） | CR-013 已独立通过 spy/负对照与 after；本轮本地完整历史完成 before 双向复算，待评审方在完整 Git checkout 中复跑确认后关闭。 |
| CR-007 | Verified（沿用评审结论） | 不扩大范围。 |
