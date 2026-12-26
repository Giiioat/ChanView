# PEN-V2：候选笔与确认笔规范

> 状态：规则已由项目讨论确认；实现待开发与验收  
> 版本：2.0-spec  
> 输入：同一数据版本下的标准化 K 线及 FRACTAL-V1 分型序列  
> 输出：连续笔序列，区分 provisional 与 confirmed  
> 取代关系：本规范取代 PEN-V1 中“confirmed 笔仍可因后续同类极值而回溯替换”的规则。PEN-V1 其他未冲突的数据字段、方向和映射约定继续参考；冲突时以本规范为准。

## 1. 目标与原则

PEN-V2 将笔构建分为两个层次：

- **候选笔（provisional）**：尚未满足完整确认条件，可以因后续分型变化而撤销、重建或调整端点。
- **确认笔（confirmed）**：成笔条件满足且两个端点分型均 confirmed。确认后冻结，不得因后续追加行情而改变。

核心不变量：

> 在同一行情数据版本、同一算法版本下，追加新行情不得改变此前已经输出的 confirmed 笔的起点、终点、方向、价格、日期及原始 K 线映射。

本规范定义 ChanView 的工程口径，不宣称消除缠论笔定义的流派差异。所有工程约定均应与基础结构定义区分记录。

## 2. 输入与顺序

1. 输入为 FRACTAL-V1 分型序列，允许包含 confirmed 和 provisional 分型。
2. 分型必须来自同一标的、周期、复权口径、行情数据版本及标准化 K 线序列。
3. 分型按 `center_index` 严格递增，不允许重复。
4. 每个分型的 `left_index`、`center_index`、`right_index` 必须分别为 i-1、i、i+1。
5. 价格使用 Decimal。
6. 不得在笔构建入口静默丢弃 provisional 分型。

空序列或不足两个有效候选分型时，输出空笔序列。

## 3. 笔方向、端点与有效价格

| 起点分型 | 终点分型 | 方向 | 起点价格 | 终点价格 |
|---|---|---|---|---|
| 底分型 | 顶分型 | UP | 起点 low | 终点 high |
| 顶分型 | 底分型 | DOWN | 起点 high | 终点 low |

端点必须按时间先后排列，终点中心索引必须大于起点中心索引。

- UP 笔要求终点 high 严格大于起点 low。
- DOWN 笔要求终点 low 严格小于起点 high。
- 价格幅度不为正的配对不构成笔。

相邻正式笔必须共享端点分型：前一笔终点就是后一笔起点。相邻笔方向交替。

## 4. 同类分型压缩

同类分型压缩只作用于尚未进入笔链的候选序列，不修改 FRACTAL-V1 的输出：

1. 连续顶分型保留 high 更高者。
2. 连续底分型保留 low 更低者。
3. 极值相等时保留时间较早者。
4. 只有尚未冻结的候选端点才允许被更极端的同类分型替换。
5. 已确认笔的端点属于冻结边界，任何后续同类分型都不得替换该端点。
6. 压缩后候选类型严格交替。

## 5. 最小间距

两个端点分型中心的标准化 K 线索引差必须满足：

`end.center_index - start.center_index >= 4`

中心索引差为 4 时视为满足间距。这里使用标准化 K 线索引，不使用原始 K 线数量、自然日或交易日差。

该规则是项目已确认的工程口径，本版本不调整。

## 6. 笔确认条件

一笔 A→B 只有同时满足以下全部条件，才是 confirmed：

1. A、B 是异类分型。
2. 分型类型与笔方向匹配。
3. 两端分型中心索引差大于等于 4。
4. 端点价格幅度严格为正。
5. A、B 两个端点分型均为 FRACTAL-V1 的 confirmed。

只要前四项满足、但至少一个端点分型仍为 provisional，则允许输出 provisional 笔。provisional 笔用于展示候选结构，不代表笔已经确认。

因此，出现反向分型本身不等于上一笔确认；满足成笔条件且两个端点分型均 confirmed，才触发确认。

笔的确认时点晚于终点极值实际出现时点是允许的。confirmed 笔的 `confirmation_index` 取终点分型的确认索引；provisional 笔的 `confirmation_index` 为 null。

## 7. 候选笔与冻结笔状态机

### 7.1 初始笔链

在笔链尚未建立时，按时间顺序检查压缩后相邻候选对。第一个满足第 6 节成笔结构条件（不要求两端分型已 confirmed）的配对建立第一笔：

- 两端分型均 confirmed：第一笔为 confirmed，并立即冻结。
- 任一端 provisional：第一笔为 provisional，端点仍可在后续完整重算中变化。

不得跨过中间候选，直接连接非相邻候选。

### 7.2 笔链建立后

维护：

- `anchor`：当前笔链端点，即上一笔终点和下一笔潜在起点。
- `pending_opposite`：与 anchor 异类、但当前不满足间距或价格幅度要求的反向候选。
- `pens`：已构建的连续笔链。

对后续候选按时间顺序处理：

**A. 候选与 anchor 异类**

- 若中心索引差 >= 4 且价格方向有效：生成 anchor→candidate 笔。若两个端点分型均 confirmed，则该笔 confirmed 并冻结；否则为 provisional。candidate 成为新 anchor，清空 pending。
- 若间距不足或价格幅度无效：candidate 进入 pending，anchor 不变。pending 不是笔，不得直接作为下一笔起点。

**B. 候选与 anchor 同类**

该候选用于解决此前的 pending：

- 若候选不比 anchor 更极端：保留 anchor，清除 pending。
- 若候选比 anchor 更极端，且 anchor 所属的上一笔为 provisional：允许用该候选替换 anchor，并同步更新上一笔终点；清除 pending。替换后重新计算该 provisional 笔的价格、日期、原始索引映射及状态。
- 若候选比 anchor 更极端，但 anchor 所属的上一笔为 confirmed：anchor 已冻结，必须保留原 anchor，不得修改上一笔；清除 pending。该候选不能越过冻结边界成为当前笔链的新起点。

如果还没有上一笔（初始笔链建立前），同类候选压缩按第 4 节处理。

### 7.3 Pending 规则

1. pending 不是笔，也不是 provisional 笔。
2. 中心索引差是固定的；短间距候选不能靠等待自动变成满足间距的笔端点。
3. pending 在后续同类候选到来时被解决：按 7.2-B 决定保留或替换 anchor。
4. 如果 pending 到输入序列结束仍未解决，不生成新笔。
5. pending 不得打破笔链共享端点约束。

### 7.4 冻结边界

confirmed 笔一经产生，其以下字段在同一数据版本和算法版本中不可改变：

- 起点分型身份、索引、中心索引、价格、日期及原始 K 线映射；
- 终点分型身份、索引、中心索引、价格、日期及原始 K 线映射；
- 方向、状态和 confirmation_index。

任何会修改 confirmed 笔端点的状态转换均为实现错误。若新候选更极端但会跨越冻结边界，必须保留已确认端点，不能为了追逐新极值而回写历史。

## 8. 追加行情与完整重算

PEN-V2 继续采用确定性整段重算，不要求本版本实现增量状态机。

追加行情时：

1. 对新完整前缀重新执行 KLINE-V1 → FRACTAL-V1 → PEN-V2。
2. 尾部 provisional 分型和 provisional 笔允许升级、消失、重建或改变端点。
3. 历史 confirmed 笔必须与前一前缀完全一致。
4. 同一输入前缀重复计算必须得到完全相同的输出。
5. 每个前缀都必须满足笔链连续性、方向交替、间距、价格和索引映射不变量。

“追加行情”特指同一数据版本的尾部追加。以下情况属于显式重建，不适用跨版本冻结比较，但必须记录版本变化并保留可审计性：

- 数据源修正或历史 K 线回补；
- 复权口径变化；
- 周期或标的变化；
- KLINE、FRACTAL 或 PEN 算法版本变化。

不能把历史数据修订或算法升级伪装成普通行情追加。

## 9. 输出数据契约

每笔至少包含：

- `direction`：`up` / `down`
- `start_fractal_index`、`end_fractal_index`
- `start_center_index`、`end_center_index`
- `start_kind`、`end_kind`
- `start_price`、`end_price`：Decimal
- 起点和终点各自的原始 K 线索引范围
- 起点和终点中心 K 线日期
- `status`：`provisional` / `confirmed`
- `confirmation_index`

如需区分“曾经出现过的候选”与“当前最终输出的笔”，通过 Trace 事件记录，不得把 pending 或被撤销的 provisional 笔伪装成正式笔输出。

## 10. 强制不变量

对每条输出笔：

1. 起点分型索引早于终点分型索引。
2. 两端类型相反，方向匹配。
3. 中心索引差 >= 4。
4. 价格幅度严格为正。
5. 两端 raw index、日期映射有效。
6. 两端分型均 confirmed 当且仅当笔状态为 confirmed。
7. confirmed 笔有 confirmation_index；provisional 笔没有。

对任意相邻输出笔 previous、current：

1. `previous.end_fractal_index == current.start_fractal_index`
2. `previous.end_center_index == current.start_center_index`
3. `previous.direction != current.direction`

对相邻数据前缀：

1. 前一前缀中的 confirmed 笔必须在后一前缀中原样存在。
2. 不允许 confirmed 笔被删除、改端点、改方向、改价格、改日期、改状态或改确认索引。
3. provisional 笔不享有历史冻结保证。

## 11. 必须覆盖的测试

### 单次构建

- 空输入、单分型。
- UP / DOWN 笔。
- 同类分型更极端替换、极值相等保留较早者。
- 中心间距 3 拒绝、4 接受。
- 初始配对搜索。
- pending 建立、解决、尾部未解决。
- pending 解决时更极端候选替换 provisional anchor。
- pending 解决时更极端候选不得替换 confirmed anchor。
- pending 解决时不够极端候选保留 anchor。
- provisional 笔端点变化、撤销、重建。
- 两端分型 confirmed 后笔转为 confirmed。
- confirmed 笔冻结后，新同类极值不得修改其任何字段。
- 笔链共享端点、方向交替和全部数据映射。
- 输入乱序、重复中心索引和非法分型索引报错。

### 前缀追加回归

- 对真实行情逐根追加 raw K 线并完整重算。
- 每个新前缀中的历史 confirmed 笔与上一前缀逐字段比较。
- 任何 confirmed 笔被修改、删除或重建均使测试失败。
- provisional 笔允许变化，但每个前缀的最终笔链必须满足全部结构不变量。
- 同一前缀重复运行结果完全一致。

### 真实行情审计

此前 PEN-V1 的 53 次端点替换作为回归样本保留。PEN-V2 应逐一检查：若替换发生时上一笔已 confirmed，则必须禁止替换；若上一笔仍 provisional，则允许按本规范替换。审计报告必须区分“候选端点变化”和“confirmed 笔变化”，后者必须为 0。

## 12. 与 PEN-V1 的主要差异

| 主题 | PEN-V1 | PEN-V2 |
|---|---|---|
| 笔 confirmed | 两端分型 confirmed | 两端分型 confirmed，且成笔结构条件满足 |
| confirmed 端点 | 后续更极端同类分型可替换 | 永久冻结（同一数据/算法版本内） |
| provisional 笔 | 可因整段重算改变 | 明确允许撤销、重建和改端点 |
| 同类极值替换 | 可回溯修改上一笔 | 仅允许修改 provisional 笔 |
| 追加行情 | 允许历史笔端点变化 | 历史 confirmed 笔逐字段不变 |
| 历史修订/算法升级 | 未区分 | 显式版本重建，单独审计 |

## 13. 理论边界声明

PEN-V2 是 ChanView 选择的工程规则集。最小间距、同类极值处理、候选状态与冻结策略属于项目明确采用的口径。不同缠论资料和流派可能对笔的定义、分型间距、包含关系及确认方式有不同解释。

本规范的目标是使项目内部定义一致、实时追加行为稳定、结果可解释且可回归测试；不能仅凭软件实现证明某种口径是缠论唯一正确解释。
