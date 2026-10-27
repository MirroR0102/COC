# Cursor 提示词：幕间补全 A（幸运回复 · 习惯恐惧 · 四月训练）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 大项待办已空。下一方向是「幕间补全」。条文里尚未落地的幕间活动有：信用评级/经济回顾、习惯恐惧、改背景、四月训练、神话书、幸运回复。本文件是**第一包（A）**，只做其中规则闭环高、依赖少的三项。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/05-game-system.md`「幕间成长中的其他活动」；**§5.14 训练**；「回复幸运值」（约花费幸运值之后）
- `资料/rulebook-kb/keeper/08-sanity.md` **§8.5 习惯恐惧**
- 已落地对照：`backend/app/rules/development.py`（成长检定形态）、`self_help.py`（幕间另一按钮）、会话 `stats.LUCK`、`skill_marks`
- 硬约束：AGENT——骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending` / `pending_roll` 后点掷；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包做：** 幸运回复、习惯恐惧（记账 + 幕间 −1 + 遭遇封顶）、四月训练（一次成长检定）。

**本包不做 / 后续包预告：**

| 包 | 内容 |
| --- | --- |
| **B（预告）** | 信用评级回顾 / 经济回顾（就职档次、现金刷新、发家/勒紧腰带等分支） |
| **C（预告）** | 背景编辑器（幕间改背景故事 / 关键连接；不消恐惧躁狂） |
| **D（预告）** | 神话书阅读（理智损失、神话技能、法术；整章另开） |
| 另文 | 花费幸运改出目整套玩法（仅保留现有 `used_luck` 布尔）；商店；掉落 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 幕间技能成长 | `rules/development.py`；`kind=development`；会话 `skill_marks`；跨 90 加 2D6 SAN |
| 幕间自救 | `rules/self_help.py`；`kind=self_help`；`key_connection` / `background_anchor` |
| 幸运属性 | 建卡写入 `investigator.stats.LUCK`；派生有半值/五分之一 |
| 成长标记旁白 | `used_luck: bool` 已传入标记资格；**没有**幸运花费、**没有**幸运回复 |
| 理智结算 | `rules/sanity.py` + `kind=sanity`；会话有 `san`；**没有**按怪物累计的习惯恐惧账本 |
| Act kind 字面量 | 前后端同一套；非法 422。当前含 development / self_help / treatment / psycho_cure 等 |
| 前端跑团 | `Game.tsx` 已有「幕间成长」「自救」「疗程」「消症」；**无**幸运回复 / 习惯恐惧 / 训练按钮 |
| PUT 禁改 | 客户端仍不能直接抬技能、理智、属性 |

### 0.2 没有（本包要补）

- 无 `luck_recover` / `training` / `habit_fear` 纯函数、API、`kind`
- 会话无 `habit_fear`（或等价）怪物理智累计表
- 理智遭遇结算**不会**按「该怪物已损理智」封顶
- 无 `scripts/check_luck_recover.py`、`check_habit_fear.py`、`check_training.py`（名称可微调，须在文档写清）

### 0.3 规则口径（本包锁死）

#### A. 幸运回复（keeper/05「回复幸运值」）

1. 时机：产品上 = 跑团页主动点「幸运回复」（对应条文「每次游戏聚会之后」）。**不要**自动在每次 `done` 后触发。
2. 玩家骰 **1D100**（缺出目只 `pending`；`click=true` 由引擎掷普通 d100）。
3. 出目 **大于** 当前幸运 → 引擎掷 **1D10**，立即加到幸运；**不超过 99**。
4. 出目 **小于等于** 当前幸运 → 不加。
5. 幸运**可以超过建卡起始值**；起始值事后不用来重置。
6. **不要**在本包实现「花费幸运改出目」；`used_luck` 仅继续影响成长标记资格。

#### B. 习惯恐惧（keeper/08 §8.5）

1. 玩家应记录：对**同一种**神话存在，已累计损失的理智（以及该存在单次/总量上限，如深潜者 0/1D6 → 上限 **6**）。
2. 当累计已达该存在能造成的**最大值**时，再遭遇同种存在：**不再**损失额外理智。
3. **每个调查员幕间成长时**（产品：单独按钮「习惯恐惧消退」或幕间区动作；**不要**偷偷塞进 `kind=development` 的技能成长结算里搅乱标记）：把账本里**所有**相关累计值 **各减 1**（不低于 0）。减到低于上限后，再遭遇可能再损理智。
4. 本包最小数据：会话 `habit_fear: [{ "creature": str, "lost": int, "cap": int }, ...]`（字段名可微调，文档写死）。
5. 记账入口（二选一或都做，须自检覆盖）：
   - 直连 `POST /api/rules/habit-fear/...` 增加/更新一条；和/或
   - `kind=sanity`（或专用 `habit_fear_record`）在带 `creature` + `cap` + 本次 `loss` 时，由规则层 `apply_habit_cap` 截断实际损失并写回累计。
6. 截断公式：`remaining = max(0, cap - lost)`；本次实际损失 `min(rolled_loss, remaining)`；然后 `lost = min(cap, lost + actual)`。

#### C. 四月训练（keeper/05 §5.14）

1. 战役向：产品不强制日历；请求声明「已完成约四个月训练 / 自学」即可（布尔或 `months >= 4`）。
2. 对**一项**技能做**一次**技能成长检定：玩家 1D100；出目高于当前技能值（条文训练段未写 >95 特例——**本包与幕间成长对齐：高于技能或 >95 才改善**，避免两套成长公式；若坚持字面「仅高于技能」，在 `kp_note` 写明并在自检锁死一种，**推荐对齐 development**）。
3. 改善时引擎加 **1D10**；**允许超过 100**（与幕间成长一致）。训练路径**不**因跨 90 自动加 2D6 理智（那是幕间成长标记路径的奖励；训练条文未写）。
4. 克苏鲁神话、信用评级：**不可**作为训练目标（与永不标记口径一致）。
5. 同时多项课程、名师加速、学期因冒险作废：本包不做；可 `kp_note`。
6. **不要**自动往 `skill_marks` 里塞标记再走 `development`；训练是独立 `kind=training`（名称可微调）。

---

## 1. 目标（最少可玩）

1. **规则纯函数**（新建或拆文件，建议）：
   - `backend/app/rules/luck_recover.py`：`resolve_luck_recover(luck, roll=None, rng/queue) -> dict`
   - `backend/app/rules/habit_fear.py`：`apply_habit_cap(...)`、`tick_habit_fear(entries) -> dict`（全部 −1）、读写条目校验
   - `backend/app/rules/training.py`：`resolve_training(skill_label, skill_value, roll=None, rng/queue) -> dict`（复用 `development.resolve_improvement_check` / `apply_skill_gain` 亦可，但勿改坏幕间成长的 2D6 逻辑）
2. **直连规则 API**（推荐）：`POST /api/rules/luck-recover`、`/habit-fear/tick`、`/habit-fear/record`（或合并）、`/training`。
3. **`kind` 接入** `act`：`luck_recover`、`habit_fear`（tick）、`training`；缺玩家出目只 pending；结算写回 `stats.LUCK` / `habit_fear` / 对应 `skills[].total`。`habit_fear` 的 tick **无玩家骰**（纯引擎 −1），可一次完成；若只做 record+cap 挂在 sanity 上，则 tick 仍要独立 kind 或规则 API + 会话写回路径。
4. **会话**：扩展 `_investigator` / `_apply_vitals`；**PUT 仍不能**手改 LUCK、技能、habit_fear 累计（除非产品明确允许玩家「补记遭遇」——若允许，只许增加记账字段，不许抬 LUCK/技能）。
5. **前端** `Game.tsx`：幕间区增加三个克制入口——幸运回复、习惯恐惧消退、四月训练（技能名+当前值）。遵守 `frontend-ui.mdc`；`npm run build`。
6. **Act kind 字面量**前后端同步扩展；非法仍 422；更新 `check_act_kind.py` 期望集合。
7. **自检三个脚本** + AGENT/README：写明本包已落地；经济/背景编辑器/神话书/幸运花费仍未做；指向 `docs/幕间补全A-Cursor提示词.md`。

---

## 2. 实现顺序

### A. 纯函数 + 自检锁点

- 幸运：当前 15，出目 37 → queue 钉 6 → 幸运 21；出目 10 → 不变；加值后封顶 99。
- 习惯恐惧：cap=6、lost=6 → 再损 0；tick 后 lost=5 → 可再损 1；tick 不会把 lost 减到负。
- 训练：潜行 20 出 08 不涨；图书馆 55 出 68 + queue 的 3 → 58；神话/信用拒绝。

### B. API + graph + 会话

- 三 kind 接线；pending 文案清晰（「幸运回复」「训练」）。
- vitals：`stats.LUCK`、`habit_fear`、skills patch。
- 若 sanity 路径接封顶：带 `creature`/`cap` 时截断 `san_loss` 并更新账本。

### C. 前端

- 三个按钮 + 训练表单；习惯恐惧列表只读展示 creature/lost/cap。
- 待掷点「掷骰」；结果区显示 ±幸运 / 技能新值 / tick 后的账本。

### D. 文档

- AGENT「当前待办」改为进行中→完成后勾选本包三项；「经济回顾、改背景、神话书仍未做」。
- README 人类摘要一句；API 表补三行；自检命令写入 AGENT 自检清单。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/luck_recover.py` | **新建** |
| `backend/app/rules/habit_fear.py` | **新建** |
| `backend/app/rules/training.py` | **新建**（可薄封装 development） |
| `backend/app/rules/sanity.py` / `graph/game.py` | 可选：遭遇损失走封顶 |
| `backend/app/api/rules.py` / `api/game.py` | 路由与 ActIn 字段 |
| `backend/app/sessions/store.py` | LUCK / habit_fear / skills 写回 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI + ActKind |
| `backend/scripts/check_luck_recover.py` 等 | **新建** |
| `backend/scripts/check_act_kind.py` | 扩展字面量 |
| `AGENT.md` / `README.md` | 进行中→已落地 |

---

## 4. 明确不做

- 信用评级 / 现金档次表 / 发家与破产分支（包 B）
- 完整背景故事编辑器、KP 批准消伤痕（包 C）
- 神话典籍泛读精读、法术表（包 D）
- 花费幸运改出目、孤注一掷与幸运的互斥细则（可另文）
- 改幕间成长 1D10/2D6 公式；改自救；改疗程
- 怪物完整图鉴数值（habit 的 `cap` 由请求/KP 填入即可）
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编出目或加减幸运/技能。
2. 幸运回复与训练的玩家百分骰：无出目只 `pending`；1D10 由引擎掷。习惯恐惧 tick 无玩家骰。
3. 同步更新 `AGENT.md` 与 `README.md`，口径一致。
4. 前端遵守 `.cursor/rules/frontend-ui.mdc`（深色克苏鲁气质、克制动效）。
5. 本批只做本文件三项；不要顺手开包 B/C/D。

---

## 6. 验收标准（可勾选）

1. [ ] 幸运回复：待掷 → 点掷；出目 > 幸运时 +1D10 且 ≤99；否则不变；`PUT` 不能手改幸运。
2. [ ] 习惯恐惧：可记账；达 cap 后再遭遇实际损失为 0；幕间 tick 各 −1；列表可在跑团页看见。
3. [ ] 四月训练：合法技能待掷 → 改善则 +1D10；神话/信用拒绝；不触发跨 90 的 2D6 SAN。
4. [ ] `check_luck_recover.py`、`check_habit_fear.py`、`check_training.py`（及更新后的 `check_act_kind.py`）退出码 0；相关旧自检不回归；`npm run build` 过。
5. [ ] AGENT/README 写清本包已落地，并写明经济/背景编辑器/神话书/幸运花费仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下：`.venv\Scripts\python.exe scripts\check_....py`。
- 勿提交 `.env` 或密钥。

做完后汇报：三个 `kind` 命名、会话字段名、自检输出摘要、页面上三个入口如何点验。
