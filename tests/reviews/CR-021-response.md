# CR-021 回复：NEST-001 边界缺口（Gap A/B）与治理确认

- Response to: CR-021 (code-under-review `fd9b1d1`)。BT-001/BT-002 已由 CR-021 Fixed/Verified（限定范围），本回复不重开。
- 实现提交：`5ae46a32b013947266265690567006d19645af9a`（变基于 `7a32aac`）；自动 push CI [53143414507](https://github.com/Giiioat/ChanView/actions/runs/53143414507) `completed / success`。
- 治理声明：§11.5 否证时间窗与 §11.6 T+1 CANCELLATION 均为实现方工程口径，**尚未获用户明确确认冻结**；本回复不将其提升为用户裁决或原文规则，等待用户确认（CR-021 §5/§6/§9）。

## 1. Gap A — 跨父跨度边界段的极值归属

- 问题：原实现对任何与父跨度相交的段使用整段 `peak/trough`；跨界段在跨度外取得的极值会被误当作窗口内突破。
- 修复（`chanview/multilevel.py::_find_causal_signal_in_span`）：完全位于父跨度内的段直接使用段极值；部分重叠段按窗口内溯源重算极值——窗口内 K 线的 high/low 加窗口内笔端点价格。段本身不记录极值时刻，故不用整段 peak/trough 冒充窗口内极值。
- 测试：`test_cr021_nest001_straddling_segment_outside_extreme_not_imported` —— 跨界段跨度外低点 49 不否证候选；同段窗口内真突破（bar6 low 48）则否证。

## 2. Gap B — 中枢延伸/高级别中枢边界

- 问题：原实现以 `c.seg_end >= cand_seg` 按下标跳过，延伸至候选段的中枢无法按确认时刻判定。
- 修复：改为确认时刻治理——中枢（含延伸结束段 == 候选段者、含 `higher_centers`）当且仅当全部构成段位于父跨度内且末段确认时刻 ≤ 候选确认时刻时否证；候选确认后才可知的中枢不回溯否证。
- 测试：`test_cr021_nest001_center_extension_governed_by_confirm_time` —— 延伸高级别中枢在候选确认前可知时否证；同一中枢确认晚于候选时保留候选。

## 3. 规范同步

`specs/chan108-v1.md` §11.5 增补跨界极值溯源与延伸确认时刻判定条款，标题与 §11.6 标注「工程口径，待用户确认冻结」。

## 4. 待用户确认（本回复不代为裁决）

1. §11.5 否证时间窗（含 Gap A/B 边界口径）是否冻结为项目工程规则；
2. §11.6 T+1 同日卖单 CANCELLATION（还是 DEFER）。

## 5. 验证证据（本地）

- 定点：`pytest -k "cr020 or cr021"` → 7 passed。
- 全量：`pytest -q` → 74 passed（72 + 新增 2）。
- CR-006 复算：`RESULT: MATCH`。
- 状态：实现方自述已补边界实现与测试，NEST-001 仍待独立复核，不自标 Verified。自动 CI run 53143414507（head `5ae46a3`）success。
