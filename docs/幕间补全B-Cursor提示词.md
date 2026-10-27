# Cursor 提示词：幕间补全 B（信用评级 / 经济回顾）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；完成本包后跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 幕间补全。A 包（幸运回复 · 习惯恐惧 · 四月训练）已落地。本文件是**第二包（B）**，只做信用评级回顾 / 经济回顾。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/05-game-system.md` **§5.12 信用评级与调查员开支**；同章「**幕间成长：就职与信用评级**」（发家 / 好转 / 如常 / 勒紧腰带 / 变卖家产 / 厄运缠身 / 失败破产；幕间刷新现金）
- `资料/rulebook-kb/keeper/03-creating-investigator.md` **表Ⅱ：现金和其他资产**（1920s 与现代两套乘数）；六档生活水平（身无分文 / 贫穷 / 标准 / 小康 / 富裕 / 豪富）
- `资料/rulebook-kb/keeper/04-skills.md`「信用评级」：永不成长标记（已由 `development` 落实）；本包只改数值与资产，不给信用打成长标记
- 已落地对照：`backend/app/rules/skills.py` 的 `CREDIT`；建卡职业信用范围；A 包 `luck_recover` / `habit_fear` / `training`；会话 `stats` / `skills` / `_apply_vitals` / PUT 禁抬
- 硬约束：AGENT——骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending` / `pending_roll` 后点掷；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包做：** 表Ⅱ查档（时代×信用评级 → 生活水平 / 现金基数 / 其他资产公式 / 消费水平）；幕间经济回顾七种分支写回信用评级；按当前信用评级把表内现金数额**加入**现金余额；信用评级变动时按表重算其他资产（见口径）；会话持久化 `cash` / `assets` / `spending_level`（或等价字段名，文档写死）。

**本包不做 / 后续包预告：**

| 包 | 内容 |
| --- | --- |
| **A（已落地）** | 幸运回复、习惯恐惧、四月训练 |
| **C（预告）** | 背景编辑器（幕间改背景故事 / 关键连接；不消恐惧躁狂） |
| **D（预告）** | 神话书阅读（理智损失、神话技能、法术；整章另开） |
| 另文 | 花费幸运改出目；日常消费逐笔记账 UI；商店 / 掉落；熟人检定（§5.13）；物价地区修正边栏 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 信用评级技能名 | `skills.CREDIT`（中文「信用评级」）；建卡底值 0；职业 `credit` 范围校验 |
| 幕间成长 / 训练 | `development` / `training`：**永不**给信用评级打标记或训练目标 |
| 幸运 / 习惯恐惧 / 训练 | `kind=luck_recover` / `habit_fear` / `training` 已接线；跑团页已有对应入口 |
| 会话体征写回 | `_apply_vitals`：hp / san / LUCK / skills / habit_fear / magazine 等；**无** cash / assets |
| PUT 禁改 | 客户端仍不能直接抬技能、理智、属性 |
| Act kind 字面量 | 前后端同一套；非法 422。含 development / self_help / luck_recover / habit_fear / training 等 |
| 前端跑团 | `Game.tsx` 幕间区已有成长 / 自救 / 幸运回复 / 习惯恐惧 / 训练等；**无**经济回顾按钮 |

### 0.2 没有（本包要补）

- 无表Ⅱ纯函数（按时代 + CR → 档次 / 现金基数 / 资产公式 / 消费水平）
- 无「幕间就职与信用评级」分支结算（发家 / 好转 / … / 破产）
- 会话调查员**无** `cash` / `assets`（或其他资产）/ `spending_level`（消费水平）字段
- 无 `kind=economy`（或等价）/`POST /api/rules/economy/...`
- 无 `scripts/check_economy.py`（名称可微调，须在文档写清）
- 跑团页无「经济回顾」入口；无现金 / 资产只读展示

### 0.3 规则口径（本包锁死）

#### A. 表Ⅱ查档（keeper/03）

默认时代 **`1920s`**（请求可传 `era=modern`；非法时代拒绝）。按当前信用评级落入档次：

| 生活水平 | CR | 1920s 现金 | 1920s 其他资产 | 1920s 消费水平 | 现代 现金 | 现代 其他资产 | 现代 消费水平 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 身无分文 | ≤0 | 0.5 | 0 | 0.5 | 10 | 0 | 10 |
| 贫穷 | 1–9 | CR×1 | CR×10 | 2 | CR×20 | CR×200 | 40 |
| 标准 | 10–49 | CR×2 | CR×50 | 10 | CR×40 | CR×1000 | 200 |
| 小康 | 50–89 | CR×5 | CR×500 | 50 | CR×100 | CR×10000 | 1000 |
| 富裕 | 90–98 | CR×20 | CR×2000 | 250 | CR×400 | CR×40000 | 5000 |
| 豪富 | 99 | 50000 | 5000000（表「$5M+」本包取 **5000000** 为可结算整数；原因里注明上限示意） | 5000 | 1000000 | 100000000（「$100M+」取 **100000000**） | 100000 |

- 现金 / 资产金额用**数字**（可 float，如 0.5）；不要在规则层拼 `$` 字符串当数值。
- `living_standard` 返回中文档名（上表左列）。
- **禁止**凭记忆改乘数；乘数以表Ⅱ为准。

#### B. 幕间刷新现金（keeper/05 约 1009–1011 行）

幕间经济回顾结算时（无论分支是否改 CR）：

1. 用**结算后**的信用评级查表得到「表内现金数额」`table_cash`。
2. **加入**当前现金余额：`cash_new = cash_old + table_cash`（不是整表覆盖成 `table_cash`）。
3. Harvey 例：CR 34 → 表现金 68，原现金 80 → 148。自检必须钉死此例。

#### C. 其他资产何时重算

条文：信用评级因工作改变等增减时，其他资产额应依据修改后的信用评级**重新计算**（`assets = 表Ⅱ公式(CR, era)`）。本包：

1. 任一分支导致 CR **变化** → 结算末把 `assets` **重算为**新 CR 的表Ⅱ值（覆盖旧 assets）。
2. 分支为「生活如常」且 CR 不变 → **不**改 assets（保留玩家 / KP 已有余额，避免每次幕间把变卖后的资产刷回表值）。
3. 「变卖家产」分支：先用请求给出的**当前** `cash`+`assets` 判断是否落入更低档的其他资产额，再决定是否 −1D10；若 CR 因此下降，再按新 CR 重算 assets（见下）。
4. 本包**不做**「大笔花钱扣现金 / 变现资产」的日常消费 UI；只在回顾分支里接受请求里已有的 cash/assets 快照。

#### D. 七种分支（KP / 玩家在请求里声明 `outcome`；引擎只结算骰与写回）

`outcome` 字面量建议（可微调，文档与前后端写死同一套）：

| outcome | 含义 | 骰 / 结算 |
| --- | --- | --- |
| `struck_rich` | 我发家了！ | 请求给目标档或「当前 assets 已达更高档」。若 assets 已匹配**更高**生活标准的其他资产下限，则引擎反复掷 **1D10** 加到 CR，直到 CR 落入该目标档（Harvey：41→45→48→57 进小康即停）。未达更高档资产 → 拒绝或 no-op + reason（不要空掷）。 |
| `improved` | 局势好转 | +**1D6** CR |
| `unchanged` | 生活如常 | CR 不变；仍刷新现金（B）；不动 assets |
| `belt_tightening` | 勒紧腰带 | −**1D10** CR（不低于 0） |
| `selling_assets` | 变卖家产 | 若 `cash+assets` 已落入**更低**档的其他资产额（相对当前 CR 档），则 −**1D10** CR；否则 CR 不变 + reason |
| `hard_times` | 厄运缠身 | 本幕间 −**2D10** CR。可选 `social_security=true`：结算后 CR 下限为引擎掷 **1D10−1**（0–9）；无社保则下限 0。条文「随后的每次幕间成长」——本包每次点按钮结算一次 2D10，不自动跨幕间记账；可在会话留 `economy_hard_times: true` 供 UI 提示，**不要**自动连环扣 |
| `ruined` | 失败破产！ | −**1D100** CR（不低于 0） |

共性：

1. 信用评级最终 **≥ 0**；写回对应 `skills[]` 里信用评级的 `total`（按 `CREDIT` / 名称匹配）。
2. 全部 1D10 / 1D6 / 2D10 / 1D100 **由引擎掷**（`queue` / rng）；**没有玩家百分骰** → **无** `pending_roll`（与 `habit_fear` tick 同类）。
3. 结算顺序建议：应用分支改 CR →（若 CR 变）按表重算 assets → 按新 CR 把 `table_cash` 加入 cash → 更新 `spending_level` / `living_standard`。
4. **不要**给信用评级打 `skill_marks`；**不要**走 `development` / `training`。
5. 职业信用范围：幕间回顾**允许** CR 掉出建卡职业范围（丢工作等剧情）；可在 `kp_note` 提示，**不要**因此 400。

#### E. 建卡初始现金（可选但推荐）

若会话尚无 `cash` / `assets`：首次经济回顾或单独 `POST /api/rules/economy/derive` 时，按当前 CR×时代填表Ⅱ初始值（现金 = 表值，资产 = 表值，不是「加入」）。幕间回顾路径对已有字段走「加入现金」。自检分开锁死「初始派生」与「幕间加入」。

---

## 1. 目标（最少可玩）

1. **规则纯函数**（建议新建 `backend/app/rules/economy.py`）：
   - `living_band(credit: int) -> str` / `table_row(credit, era) -> dict`（cash_formula 结果、assets、spending、label）
   - `refresh_cash(cash, credit, era) -> dict`（`cash + table_cash`）
   - `resolve_economy_review(*, credit, cash, assets, outcome, era, social_security=False, target_band=None, queue/rng) -> dict`：返回新 credit / cash / assets / spending / living_standard / rolls 明细 / reasons
2. **直连规则 API**：至少 `POST /api/rules/economy/review`；可选 `POST /api/rules/economy/derive`（只查表不掷骰）。
3. **`kind` 接入** `act`：建议 `kind=economy`（或 `economy_review`）。无玩家骰，一次完成；写回信用评级技能值 + `cash` / `assets` / `spending_level`（及可选 `living_standard` / `economy_hard_times`）。
4. **会话**：扩展 `_investigator` / `_apply_vitals`；**PUT 仍不能**手改信用评级技能、cash、assets（只读展示；KP 调档走 `kind=economy`）。
5. **前端** `Game.tsx`：幕间区增加「经济回顾」——选出 `outcome`、时代（默认 1920s）、可选社保勾选 / 发家目标档；展示当前 CR、现金、资产、消费水平、生活水平。遵守 `frontend-ui.mdc`；`npm run build`。
6. **Act kind** 前后端字面量同步；更新 `check_act_kind.py`。
7. **自检** `scripts/check_economy.py` + AGENT/README：写明本包已落地；背景编辑器 / 神话书 / 幸运花费 / 日常消费记账仍未做；指向 `docs/幕间补全B-Cursor提示词.md`。

---

## 2. 实现顺序

### A. 纯函数 + 自检锁点

- 表Ⅱ：CR 41、1920s → 标准；现金基数 82；资产 2050；消费 10。CR 34 → 现金基数 68。CR 57 → 小康；现金 285；资产 28500；消费 50。
- 刷新：cash 80 + CR34 表现金 68 → 148。
- 发家：CR 41、assets 已达小康下限（25000），queue 依次 4、3、9 → CR 57 停止；不少于三次 1D10。
- 好转：queue 5 → CR+5。勒紧 / 变卖：−1D10 且 CR≥0。厄运：−2D10；社保后不低于 1D10−1。破产：−1D100，CR≥0。
- 如常：CR / assets 不变，cash 仍加上表现金。

### B. API + graph + 会话

- `kind=economy` 接线；resolution / vitals 带新 CR、cash、assets、spending。
- 技能列表里更新「信用评级」`total`；半值 / 五分之一若页面展示则一并派生或留给前端用已有公式。
- PUT 拒绝抬 CR / cash / assets。

### C. 前端

- 幕间「经济回顾」表单 + 只读经济条；结果区显示 ±CR 与新现金 / 资产。
- 无「掷骰」等待（无 pending）；若误带 click 可忽略。

### D. 文档

- AGENT「当前状态」增加本包已落地（验收后）；进行中时写「幕间补全 B 进行中」。
- README 人类摘要一句；API 表补行；自检命令写入 AGENT 自检清单。
- 写明包 C/D 与花费幸运、日常消费记账仍未做。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/economy.py` | **新建** |
| `backend/app/api/rules.py` / `api/game.py` | 路由与 ActIn 字段（`outcome`、`era`、`cash`、`assets`、`social_security`、`target_band` 等） |
| `backend/app/graph/game.py` | `kind=economy` 结算写回 |
| `backend/app/sessions/store.py` | cash / assets / spending 写回；PUT 禁抬 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI + ActKind |
| `backend/scripts/check_economy.py` | **新建** |
| `backend/scripts/check_act_kind.py` | 扩展字面量 |
| `AGENT.md` / `README.md` | 进行中→已落地 |

---

## 4. 明确不做

- 背景故事 / 关键连接编辑器（包 C）
- 神话典籍泛读精读、法术表（包 D）
- 花费幸运改出目；日常逐笔消费 / 商店 / 掉落
- 熟人检定（§5.13）；地区物价边栏自动改生活水平
- 改幕间成长 / 自救 / 疗程 / 幸运回复 / 习惯恐惧 / 训练公式
- 自动因「疯狂 / 失业」无声明地改 CR（必须由 `outcome` 显式声明）
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编 CR / 现金 / 资产。
2. 本包分支骰全是引擎骰，**无**玩家百分骰，**无** `pending_roll`。
3. 同步更新 `AGENT.md` 与 `README.md`，口径一致。
4. 前端遵守 `.cursor/rules/frontend-ui.mdc`（深色克苏鲁气质、克制动效）。
5. 本批只做本文件；不要顺手开包 C/D，不要改 A 包已验收行为。

---

## 6. 验收标准（可勾选）

1. [ ] 表Ⅱ：1920s / modern 乘数与六档生活水平正确；CR 41 / 34 / 57 等钉死例通过。
2. [ ] 幕间回顾：七种 `outcome` 结算正确；现金为「加入表内数额」；CR 变化时重算 assets；CR≥0。
3. [ ] Harvey 钉死：发家 41→…→57；变卖后 41→34 再 refresh 80+68=148（或自检等价拆步）。
4. [ ] `kind=economy`（或文档写死之名）写回会话；`PUT` 不能手改 CR / cash / assets；跑团页可点经济回顾并看见数值。
5. [ ] `check_economy.py` 与更新后的 `check_act_kind.py` 退出码 0；相关旧自检不回归；`npm run build` 过。
6. [ ] AGENT/README 写清本包已落地，并写明背景编辑器 / 神话书 / 幸运花费 / 日常消费记账仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下：`.venv\Scripts\python.exe scripts\check_economy.py`。
- 勿提交 `.env` 或密钥。

做完后汇报：`kind` 命名、会话字段名、七种 `outcome` 字面量、自检输出摘要、页面上如何点验（含 Harvey 数字）。
