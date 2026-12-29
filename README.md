# ChanView

本地优先的 A 股缠论分析工具：零第三方依赖（仅 Python 标准库）、离线可跑、结果可复现。

理论依据：《教你炒股票108》（见 `docs/缠论核心笔记-教你炒股票108.md`），规则版本 `chan108.v2`（v1 单图引擎 + v2 多级别/区间套/级别联立，规格见 `specs/chan108-v1.md` 第 10 节），规格见 `specs/chan108-v1.md`。

## 当前状态（V0.5）

已实现并经真实数据验证：

- 流水线：原始K线 → 顺序包含处理 → 分型 → 笔 → 线段（特征序列）→ 中枢 → 走势类型 → 背驰/买卖点
- 真实数据源：腾讯前复权日K（主）、东方财富前复权（备）、新浪不复权（备）；代码规整与实时快照复用 `giao/stock_info.py`
- 验证股票：002466 天齐锂业，641根日线（2024-05-14 ~ 2026-12-29，腾讯qfq）
  - 结果：503 标准化K线 / 234 分型 / 80 笔 / 9 线段 / 2 中枢 / 1 信号
  - 最近信号：2026-05-06 @82.49 盘整背驰（A段幅度38.08 > C段34.83）

- v2 多级别（2026-12-29）：级别链 1分钟→5分钟→30分钟→日线→周线（4小时与日线等价，不入递归链）
  - 数据层周期参数化：东财前复权分钟线、腾讯日/周线，缓存按周期隔离，支持由细线聚合粗线（交易时段对齐）
  - `chanview/multilevel.py`：区间套收缩链（背驰段逐级向下寻找同侧背驰）+ 级别联立标注（小级别信号须与大级别无反向背驰确认）
  - 背驰主判据改为 MACD 面积（第15课趋势力度），平均力度为辅、段幅度为参照
  - 页面新增周期切换（含 30 分钟/5 分钟/1 分钟）与「多级别联立/区间套」面板（`/api/multi`）
  - 回测交易口径按第24/27课修正：盘整背驰是退出/等待信号，不再作无条件买点
- 本地Web图表含回放滑杆（拖动只显示当时已知结构，防未来函数）
- 测试 9 项全部通过，含前缀不变性（无未来函数）回归测试

## 快速开始（Python 3.11+，无需 pip 安装）

```bash
# 1) 拉取真实数据并分析 002466（联网；成功后缓存到 data_cache/）
python3 -m chanview.cli fetch 002466 --count 640

# 2) 分析本地 CSV（表头 date,open,high,low,close,volume）
python3 -m chanview.cli analyze data_cache/sz002466_qfq.csv

# 3) 合成样本（离线演示，非真实行情）
python3 -m chanview.cli sample --n 240

# 4) 本地界面 http://127.0.0.1:8765/
python3 -m chanview.cli serve --port 8765

# 5) 运行测试
python3 - <<'PY'
import sys; sys.path.insert(0,'.')
import tests.test_engine as T
for n in sorted(dir(T)):
    if n.startswith('test_'):
        getattr(T,n)(); print('PASS',n)
PY
```

数据源说明：

| 源 | 接口 | 复权 | 备注 |
|---|---|---|---|
| 腾讯（主） | `web.ifzq.gtimg.cn/appstock/app/fqkline/get`（qfqday） | 前复权 | 参考 `giao/stock_info.py` 的代码规整/UA方案 |
| 东方财富（备） | `push2his.eastmoney.com/api/qt/stock/kline/get` | 前复权 fqt=1 | 需 `secid`（沪1/深0） |
| 新浪（备） | `CN_MarketData.getKLineData` | 不复权 | 仅作兜底，口径不同勿混算 |
| AkShare（可选） | 无网络依赖优先用上三源；如需分钟线/财务数据再接入 | — | 未纳入默认路径 |

拉取结果自动缓存为 `data_cache/<sym>_qfq.csv`，断网时界面自动回退缓存。

## 设计原则

1. 原始K线只读保留，标准化生成新记录；
2. 规则集版本化（`chan108.v1`），变更须升版本并重跑回归测试；
3. 结构区分 chart 位置与确认时间，禁止未来函数；
4. 每个信号附证据链（A/C段幅度、MACD面积辅助、中枢归属）；
5. 引擎独立于 UI（`chanview/engine.py` + `signals.py` 纯计算）；
6. MACD 仅作辅助判据，结构幅度与中枢前提为准（遵循第24/37课）。

## 已知局限

- 中枢延伸判据（触区间即并入）为工程近似；
- 背驰力度以线段端点幅度比较，MACD 为辅；
- 跨数据源复权口径不同，同一分析禁止混源；
- 多级别递归为工程化实现：各周期独立跑 v1 单图引擎后做区间套/联立链接，非同源聚合递归；中枢扩展仍为近似判据；
- 尾部线段为未确认状态，界面以虚线/橙色标注，不可当作已完成结构。

## 目录

```
chanview/    引擎(models/engine/signals)、数据(data/sources/indicators)、CLI、本地服务
static/      Web图表(Canvas)+回放
specs/       chan108-v1 规则规格与工程取舍
tests/       核心回归测试
docs/        原著笔记与PDF
giao/        参考的股票信息模块(代码规整/腾讯快照)
data_cache/  真实行情缓存(002466等)
```
