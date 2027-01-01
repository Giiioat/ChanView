# CR-023：§11.6 T+1 同日卖单 DEFER 用户裁决与实现

- Date: 2027-01-01
- Decision maker: 用户（项目负责人），经对话逐项确认
- Scope: `specs/chan108-v1.md` §11.6、`chanview/backtest.py` 两处 executor、`tests/test_v2.py`
- Supersedes: CR-020 CANCELLATION 工程提案（Open Question，CR-021 §6）

## 裁决

用户选择 **DEFER**（顺延），取代此前实现方提案的 CANCELLATION：

- 卖出订单若执行 K 线仍为买入当日，按 T+1 顺延：卖单保持挂起，在后续每根
  K 线开盘重试，直到成交（下一交易日首根可交易 K 线开盘）。
- 已被 T+1 顺延的卖单，连涨跌停锁定/停牌等受阻 K 线一并跳过，成交于首根可交易 K 线。
- 顺延卖单不被后续信号覆盖（第一个卖点成立）。
- 序列在买入当日结束时卖单未成交、继续持仓。
- 其余挂起订单（买入、未被 T+1 顺延的卖出）维持 one-shot：仅执行 K 线尝试一次。

## 实现

- `causal_execute` 与 `causal_execute_events` 同步改为 DEFER：
  T+1 阻挡时 `pending` 保留、`sell_deferred=True`，后续信号不得替换顺延卖单。
- `causal_execute_events` 中已顺延卖单遇 `_exec_price` 受阻（涨跌停/停牌）时
  继续挂起重试至首根可交易 K 线；未顺延卖单受阻仍为 one-shot。
- 模块 docstring 订单有效期说明同步更新。

## 测试

- 旧 `test_cr020_t1_same_day_sell_cancelled_not_deferred` 翻转为
  `test_cr023_t1_same_day_sell_deferred_to_next_day`，覆盖两处 executor：
  次日首根 K 线以次日开盘价 12 成交、当日结束序列不成交、后续 sell2 不覆盖首个卖点、
  顺延卖单跳过涨跌停锁定 K 线在次根成交（含 `blocked_count` 断言）。
- 本地全量：74 passed（`chanview` conda 环境 pytest）。

## 状态边界

- 本记录冻结的是§11.6 规则口径（DEFER），实现仍 pending independent review，
  不自标 Verified。T+1 Open Question 至此由用户裁决关闭（治理层面）。
