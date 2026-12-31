# ChanView 功能审查：回测事件发现与多级别执行（CR-020）

- Review ID：CR-020
- 日期：2026-12-31
- Reviewer：ChatGPT（独立审查）
- Branch：`develop`
- Code-under-review：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review-artifact HEAD at review start：`07ac9ad4a831e89b17864254358b0273a365eacb`
- Prior reviewed product-code snapshot：`4a0313455f983798a56e4155a6497bcddbea203d`
- Review type：独立功能审查（回测事件发现、多级别回测入口、因果区间套排除）
- Product/source-code changes by Reviewer：none

## 1. Scope and conclusion

本轮从结构算法审查转向功能层，重点审查 `chanview/backtest.py` 的单级因果事件发现、多级别回测事件构造，以及 `chanview/multilevel.py` 的因果区间套候选排除。

**发现两个已由代码路径直接证明的回测功能缺陷，以及一个需要定点反例进一步确认的区间套覆盖缺口。**

| Finding | Severity | Status | Summary |
|---|---:|---|---|
| BT-001 | P1 | **Confirmed** | 盘整背驰升级为趋势背驰后，`seen` 状态未更新，同一信号会在后续前缀中重复产生事件。 |
| BT-002 | P2 | **Confirmed** | `run_generic(multilevel=True)` 将 Bar 列表作为 `profile` 传给 `discover_multilevel_signals`，导致 D2 `formal_linkage` 事件分支被跳过。 |
| NEST-001 | P1 | **Coverage Gap / Needs Verification** | 因果区间套排除仅比较候选信号价格，未证明实际细级别段创新高/低或新中枢/扩展能否否证候选链。 |

没有证据要求改变 CR-001～CR-007 的既有状态；本轮不重新裁决线段理论语义，也不把工程实现问题归因于缠论原文。

## 2. Repository reconstruction and review boundary

### 2.1 Commit identity

通过 GitHub API 确认：
- 当前 `develop HEAD`：`07ac9ad4a831e89b17864254358b0273a365eacb`。
- 功能代码目标：`4a0313455f983798a56e4155a6497bcddbea203d`。
- `4a031345` 到当前 HEAD 的 compare：11 commits ahead，变更文件仅包括 workflow、测试命名及审查报告/索引/协议；没有 `chanview/` 产品代码或 `specs/` 规范文件变更。
- 因此 `4a031345` 是当前仍在运行的产品代码快照；后续 CR-017/018/019 提交不构成新的功能实现。

### 2.2 Governing documents and prior evidence

本轮重新读取：
- `tests/reviews/REVIEW-PROTOCOL.md`（§§1–12）
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `specs/chan108-v1.md`（尤其 §10.5、§11.5）
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-000-response.md`
- `tests/reviews/CR-004-response.md`
- `tests/reviews/CR-006-response.md`
- `tests/reviews/CR-014-CR-015-response.md`
- `tests/reviews/CR-016-follow-up-review.md`
- `tests/reviews/CR-017-follow-up-review.md`
- `tests/reviews/CR-018-ci-automation-rollout.md`
- `tests/reviews/CR-019-follow-up-review.md`

规则分类：本轮 Findings 属于回测/工程执行逻辑，不是对原文理论的直接裁决。多级别回测应使用 D1 因果区间套与 D2 正式联立结果（`discover_multilevel_signals` 的函数说明和实现分支）；单级别事件发现则以其“首次发现”去重约定为检查对象。

### 2.3 Changes since last reviewed code snapshot

`4a031345` 到当前 HEAD 没有 `chanview/` 或 `specs/` 变化。故本轮所有产品代码结论均绑定 `4a031345`，而不是把文档 HEAD 当成新实现。

## 3. Finding BT-001 — PAN-to-trend upgrade repeatedly emits the same causal event

**Severity：P1**  
**Status：Confirmed**  
**Code：** `chanview/backtest.py`，`discover_causal_signals()`，约第 166–208 行。

### 3.1 Contract

函数 docstring 声明：
- 每个信号只在它首次出现的前缀记录一次（`first prefix where it appears`）；
- 若先出现 pan-divergence，后续同一 chart point 在限定窗口内升级为 trend divergence / buy1 / sell1，则允许一次升级；
- 以 `(chart_idx, side)` 作为去重键。

### 3.2 Actual path

当前逻辑：
1. 第一次看到该 key 时，执行 `seen[key] = [s.kind, i]`。
2. 若之前保存的 `prev_kind` 是 PAN，当前 `s.kind` 属于 TREND，则 `upgrade=True`。
3. 升级分支只保留原始 `prev_idx` 用于窗口计算，没有把 `seen[key][0]` 更新为当前趋势类型，也没有单独记录升级已消费。
4. 每个后续前缀再次返回同一趋势信号时，`prev_kind` 仍是 PAN，升级条件继续成立，`events.append(... discovery_idx=i ...)` 因而重复执行。

这是可由代码直接推出的状态机缺陷，不依赖理论解释。

### 3.3 Consequence

同一个 chart point 的趋势升级事件可能在多个连续 `discovery_idx` 上重复出现。下游 `causal_execute_events()` 按 `discovery_idx` 分组，不会把这些不同发现下标合并为同一事件。因此旧信号可能在后续持仓状态变化后再次触发，例如一次卖出后，旧的重复买入事件可能重新入场。

### 3.4 Verification and test gap

- 静态追踪覆盖完整的 `seen → upgrade → events.append → causal_execute_events` 路径。
- 当前测试没有针对 PAN→TREND 同 key 升级去重的定点测试。
- `tests/test_v2.py::test_f1_generic_backtest_cache_only` 调用默认单级 `run_generic()`，只断言结果字段和交易计数，没有构造 PAN→TREND 升级序列或断言事件唯一性。
- 目标 SHA 的既有 Actions 全量测试通过，但该路径未被直接覆盖。

**客观修复/验证标准：** 构造同一 `(chart_idx, side)` 先输出 PAN、随后连续多个前缀输出 TREND 的序列；断言 PAN 首次事件一次、TREND 升级事件恰好一次，后续前缀不再追加；并断言下游事件列表不存在同一升级信号的重复发现项。

## 4. Finding BT-002 — multilevel run passes bars as the profile argument

**Severity：P2**  
**Status：Confirmed**  
**Code：** `chanview/backtest.py`，`discover_multilevel_signals()` 约第 250–296 行；`run_generic()` 约第 298–333 行。

### 4.1 Contract and signature

`discover_multilevel_signals(bars_by_level, start_time, profile="standard", **_kw)` 的第三个位置参数是字符串 `profile`。函数仅在 `profile in ("standard", "formal_only")` 时，把 `res["formal_linkage"]` 中 `formal=True` 且属于 BUY/SELL 集合的事件加入输出。D1 因果区间套事件则在此前单独加入。

### 4.2 Actual call

`run_generic()` 的多级分支调用：

```python
events, res = discover_multilevel_signals(bars_by_level, start, warm)
```

这里第三个实参 `warm` 是 Bar 列表，不是 profile 字符串。Python 不会因此抛出参数类型异常；但列表不等于字符串 `"standard"` 或 `"formal_only"`，所以 D2 正式联立事件分支被静默跳过。

### 4.3 Consequence and reachability

当调用方显式请求 `run_generic(multilevel=True, bars_by_level=...)` 时，事件输出仍可能包含 D1 causal nesting 事件，但会遗漏默认 `standard` 模式本应加入的 D2 formal-linkage 交易事件。

该路径目前没有通过 CLI 或 `/api/backtest` 暴露 multilevel 参数；因此本 Finding 定为 P2（函数级功能缺陷），不是声称当前默认 HTTP/CLI 回测必然触发。对直接调用 `run_generic` 的使用者，该参数路径确实存在且会产生错误行为。

### 4.4 Test gap and verification criteria

- `tests/test_v2.py::test_f1_generic_backtest_cache_only` 未传 `multilevel=True`，测试的是默认单级路径。
- 没有测试直接覆盖 `run_generic(multilevel=True, bars_by_level=...)` 与 D2 formal-linkage 事件输出。
- GitHub 搜索和目标测试文件检查均未发现相应测试。

**客观修复/验证标准：** 明确传递 `profile="standard"`（并明确 `warm` 是否另有用途）；构造含 `formal=True` D2 行且无 D1 链的多级样例，断言 standard 模式仍产生事件；另测 `formal_only` 与不纳入 formal 事件的其他 profile。

## 5. Finding NEST-001 — D1 exclusion does not yet demonstrate full-span invalidation

**Severity：P1**  
**Status：Coverage Gap / Needs Verification**  
**Code：** `chanview/multilevel.py`，`_find_causal_signal_in_span()`，约第 71–104 行。

### 5.1 Contract

函数 docstring 明确写明：若父段时间跨度内的细级别段在其背驰确认前创出超越父段极值的新极值，应排除该候选。规范 `specs/chan108-v1.md` §11.5 还要求链条在第三类点、新中枢或中枢扩展否证时终止。

### 5.2 Current evidence boundary

实现只从 `analysis.signals` 筛选同侧候选，并以候选信号价格计算：

- 向上父段：`max(s.price for s in cands)`
- 向下父段：`min(s.price for s in cands)`

随后把这个候选信号价格与 `parent_extreme_price` 比较。

该路径没有显式遍历候选信号确认前的全部细级别 segment high/low，也没有检查该区间内是否形成新中枢或中枢扩展。因此，现有证据尚不能证明“没有产生同侧背驰信号、但价格段已经越过父段极值”或“形成新中枢/扩展”的情况一定会否证链条。

### 5.3 Existing test limitation

`tests/test_v2.py::test_g1_nesting_exclusion_new_extreme` 人工追加一个价格直接超越父段极值的 `Signal`，断言它被排除。它验证了“候选信号自身价格越界”的分支，但没有构造：
- 候选信号价格仍在父段极值内；
- 其后/其确认前的另一细级别 segment 实际创新高/低；
- 该新极值没有对应同侧候选信号；
- 或者出现新中枢/中枢扩展。

因此本轮将其定为覆盖缺口/待验证，而不是直接宣称生产算法已被反例证伪。

**客观关闭标准：** 先明确 D1 排除的时间窗和“新极值/新中枢/扩展”的判定对象；再构造上述无候选信号的新极值反例，以及新中枢/扩展反例。若按规范应否证而实现仍返回候选链，则升级为 Confirmed；若不应否证，须在规范中明确理由并补测试。

## 6. Additional execution-boundary note — T+1 sell event

`causal_execute_events()` 在卖出分支用 `day != buy_day` 限制 T+1；若卖出事件的下一根执行K线仍在买入当日，卖出不会成交，但函数随后无条件清空 `pending`。该卖出事件因此被丢弃，而不是延迟到下一可卖交易日。

T+1 不允许当日卖出是明确的执行限制；但当前规范/函数注释没有明确“当日不可卖的信号订单”应取消还是延期。本轮不将其登记为 Confirmed defect，列为 **Open Question / test gap**。需要实现方说明订单有效期；如预期延期，应增加跨日用例，验证次日首个可交易 bar 的处理；如预期取消，应在回测规则中明确并测试。

## 7. Test execution and evidence limitations

| Check | Executor | Result |
|---|---|---|
| Exact target code SHA | GitHub API | `4a0313455f983798a56e4155a6497bcddbea203d` |
| Existing exact-SHA Actions run | GitHub-hosted runner; prior CR-017 report independently inspected by Reviewer | Run [52986130756](https://github.com/Giiioat/ChanView/actions/runs/52986130756), focused 33 passed / full 67 passed; CR-006 reproduction `RESULT: MATCH` |
| Targeted BT-001/BT-002 tests | Not run | No direct tests currently exist |
| Reviewer-local pytest | Not run | `git clone` failed because the container could not resolve `github.com`; no local checkout was obtained |
| Static path tracing | Reviewer | Completed against files at exact target SHA |

The prior exact-SHA CI run is regression evidence for the existing suite only. It does not cover the new paths identified here. No claim is made that these Findings were runtime-reproduced in this round.

## 8. Three-pass self-audit

### Pass A — Rule and scope
- 本轮以回测函数自身文档、规范 §11.5 和现有执行合同为依据；没有把回测工程规则声称为缠论原文。
- BT-001 的“只在首次前缀记录一次”来自函数 docstring；PAN→TREND 是同一 key 的显式升级机制。
- BT-002 依据真实函数签名与调用实参，不依赖注释猜测。
- NEST-001 保留 Coverage Gap / Needs Verification，未把未构造的反例写成 Confirmed。

### Pass B — Code and execution
- 追踪 `discover_causal_signals → events → causal_execute_events`；
- 追踪 `run_generic(multilevel=True) → discover_multilevel_signals → formal_linkage`；
- 检查 D1 候选过滤函数及对应 G1 测试断言；
- 复核现有测试未覆盖 BT-001/BT-002 指定分支；
- 本轮未在 Reviewer 本地运行 pytest；使用的是既有精确 SHA Actions 证据。

### Pass C — Consistency and falsifiability
- 对照 CR-016/017/019 的范围：它们主要验证此前 Finding 和测试/CI 改动，不代表回测所有功能均已审查。
- 没有改变 CR-001～CR-007 的 Finding 状态或 Verified 范围。
- BT-001/BT-002 可由参数状态和分支行为直接证伪/验证；NEST-001 则明确要求先建立最小反例。
- T+1 订单有效期未被规范充分定义，故仅登记为开放问题，不冒充实现缺陷。

## 9. Conclusion and next actions

**CR-020 的功能审查结论：两个回测功能缺陷已确认，另有一个 D1 区间套排除覆盖缺口待定。** 本轮没有修改产品代码、测试代码、规范或基线。

按 Review Protocol §7，下一步请实现方对 BT-001、BT-002、NEST-001 逐项回复：
1. BT-001：确认 PAN→TREND 升级只应发生一次，并给出修复提交和唯一事件测试；
2. BT-002：确认 multilevel 分支应使用哪个 profile，修正参数传递并增加 D2 formal-linkage 端到端测试；
3. NEST-001：给出完整 D1 否证规则，提供无候选信号的新极值、新中枢/扩展反例及测试；
4. T+1：说明同日不可卖事件应取消还是延期，并把所选行为写入执行规则与测试。

实现方提交后，Reviewer 将在精确新 SHA 上独立复核代码与测试；未经独立验证，不标记 Fixed/Verified。
