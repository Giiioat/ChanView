# CR-027：分钟线（30m）真实数据基准验证扩大

- Date: 2027-01-01
- Decision maker: 用户（项目负责人），经对话确认
- Scope: `tests/test_v2.py`、`specs/chan108-v1.md` §9；无产品行为变更

## 裁决

用户选择「扩大验证：多股票×1m/5m/30m 真实数据基准并记录结论」。
在现有仓库可复现约束下落地为 30m 基准（唯一已入库的分钟线真实夹具）：
新增 `test_cr027_minute_30m_real_data_benchmark` 于
`tests/reviews/assets/data/sz002466_30m_sinaraw.csv`（5,000 根，
2024-06-05~2026-12-29，sina raw）。

## 验证内容与结论（本地实测）

- 清洗：`clean_bars(period="30m")` 零问题，5000→5000，时间严格递增。
- 精度（64课取整关切）：全部 OHLC 为精确分值（*100 整数，容差 1e-6 内零例外）；
  OHLC 不变式全通过；零量（停牌）bar 为 0。
- 交易时段/聚合：每日 8 根 30m K 线；聚合日线 625 根
  （2024-06-05~2026-12-29），首日聚合的 open/close/high/low/volume
  与当日 8 根逐项一致；与日线 qfq 夹具共同日期 625 个。
- 引擎：510 笔 / 73 线段 / 14 中枢 / 37 信号，`issues` 为空。
- 无未来函数：前 3 个信号前缀审计（`prefix_audit`）全部 `ok=True`。

## 范围边界（诚实记录）

- 本基准仅覆盖 30m、单只股票 002466；1m/5m 无入库夹具，未声称已验证。
  级链中 1m/5m 为定位级/聚合来源，沿用既有聚合与清洗路径。
- 结论写入 spec §9；分钟线极端跳空/一字板等局限保持不变。
- 测试为确定性回归（pinnned 计数，随夹具更新需同步改期望）。
  本地全量：78 passed（`chanview` conda 环境 pytest）。

## 状态边界

- 不自标 Verified；pending independent review。
