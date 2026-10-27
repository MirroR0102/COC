# Cursor 提示词：战斗遭遇深化 A（武器子集 · 敌方简表 · 遭遇接线）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。本包是方向「战斗/遭遇深化」的**第一包（A）**：最小可玩，只做武器表**子集**、敌方/怪物**简易表**、以及把它们接到现有战斗结算路径。做完自检全绿后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 幕间补全 A–D 已 PASS。下一方向是「战斗/遭遇深化」。AGENT 已写明刻意未做：**完整武器总表**、**60° 弹幕几何**、**自动装填**、**完整怪物图鉴**、掩体材质护甲等。本包在这些边界之内，先做出「选武器 / 选敌人 → 用现有近战射击结算」的最小闭环。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/06-combat.md`（战斗流程；武器归属与伤害指向表 XVII）
- `资料/rulebook-kb/keeper/16-appendices.md` **表 XVII：武器列表**（只摘子集，勿整表入库）
- `资料/rulebook-kb/keeper/14-monsters-gods.md`（只摘本包列出的敌人；用**平均值**，不做掷骰生成个体）
- 已落地战斗：`backend/app/rules/combat.py`（`resolve_melee` / `resolve_shot` / `resolve_semiauto` / `resolve_autofire` / `turn_order` / `apply_damage`）；人物字典靠调用方填 `damage`、`impaling`、`db`、`armor`、`fight`/`shoot`/`dodge` 等
- 已有直连：`POST /api/rules/combat/order`（行动顺序）
- 跑团页：`frontend/src/pages/Game.tsx` 的 `PersonFields` 现靠手填「伤害骰」等；`combatant()` **目前写死 `armor: 0`，且未传 `impaling`**
- 硬约束：骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending` / `pending_roll`；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包做：**

1. 武器表**子集**（数据 + 查询 + 套用到人物字典）
2. 敌方/怪物**简易表**（平均值 → 可直接喂给现有战斗函数的人物字典）
3. **遭遇接线**：跑团页可选武器/敌人填入表单；确保近战/射击请求带上武器与护甲字段；可选展示 `turn_order`；会话可记一份额外遭遇名单（只读展示生命）

**本包不做 / 后续包预告：**

| 包 | 内容 |
| --- | --- |
| **B（预告）** | 武器子集扩表（步枪/霰弹细分、价格时代筛选）；故障值进单发射击；弹匣容量与装弹动作 |
| **C（预告）** | 更多怪物；食尸鬼「枪械伤害减半」等特殊护甲；咬住等怪物专用战技 |
| **D（预告）** | 遭遇状态机（轮次推进、多敌 AI 自动选反击/闪避）、追逐、60° 几何、完整武器总表 |
| 另文 | 施法、花费幸运、日常消费记账（幕间遗留） |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 近战 / 射击 / 半自动 / 全自动 / 掩体 / 战技 | `rules/combat.py` + `kind=melee|shot|semiauto|autofire|seek_cover|maneuver` |
| 伤害骰式 | 人物字典字段 `damage`（字符串，如 `1D3`、`1D10`）；极限/贯穿走 `_strike_damage` |
| 贯穿标记 | `impaling: bool`（调用方提供；枪械通常为真） |
| 伤害加值 | `db: {dice, sides, flat}`；**枪械不加 DB**（引擎已处理射击路径） |
| 护甲 | `armor` 整数，先减伤害最少到 0 |
| 行动顺序 | `turn_order`；`POST /api/rules/combat/order` |
| 跑团对手栏 | `Game.tsx` 的 `PersonFields`：手填伤害骰、生命、敏捷、体格、格斗/闪避/射击；「对方由引擎代掷」 |
| 会话战斗状态 | `combat_status` 可记战技状态；`vitals` 可带多方 `hp` |
| Act kind | 已收紧字面量；**本包优先不新增 kind**（见下） |

### 0.2 没有（本包要补）

- 无内置武器目录；页面不能一键套用「.38 左轮 → damage/impaling/故障/装弹量」
- 无内置敌人模板；每次遭遇要手填食尸鬼/深潜者全部数值
- `Game.tsx` 的 `combatant()` 未传 `impaling`，护甲恒 0 → 选了贯穿武器或带皮甲的敌人也结算不对
- 无 `scripts/check_weapons_foes.py`（或拆成两个脚本；文档写死名字）

### 0.3 规则口径（本包锁死）

#### A. 武器子集（表 XVII 摘录）

只收录下列 id（字段名可微调，但 **数值必须对照附录原文**，禁止估数）：

| id | 名称（展示） | 技能提示 | damage | impaling | 基础射程 | 每轮 | 装弹量 | 故障值 | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `unarmed` | 徒手/拳脚 | 格斗(斗殴) | `1D3` | false | 接触 | 1 | — | — | 加 DB（近战路径） |
| `brass_knuckles` | 黄铜指虎 | 格斗(斗殴) | `1D3+1` | false | 接触 | 1 | — | — | +DB |
| `small_club` | 小型棍棒（警棍） | 格斗(斗殴) | `1D6` | false | 接触 | 1 | — | — | +DB |
| `large_knife` | 大型刀具 | 格斗(斗殴) | `1D8` | true | 接触 | 1 | — | — | +DB |
| `medium_knife` | 中型刀具 | 格斗(斗殴) | `1D4+2` | true | 接触 | 1 | — | — | +DB |
| `revolver_38` | .38/9mm 左轮手枪 | 射击(手枪) | `1D10` | true | 15 码 | 1(3) | 6 | 100 | **不加 DB**；可半自动 1–3 |
| `auto_38` | .38/9mm 自动手枪 | 射击(手枪) | `1D10` | true | 15 码 | 1(3) | 8 | 99 | 同上 |
| `shotgun_20g` | 20 膛径霰弹枪（若附录分行不清，改用条文明确的一档霰弹并在 `kp_note` 写清原文名称与伤害） | 射击(霰弹枪) | **按附录该行原文** | 按原文 | 按原文 | 按原文 | 按原文 | 按原文 | 本包若核对费时，**允许本包暂缓霰弹**，自检与文档写「7 件近战+手枪已收录，霰弹留 B」 |

实现要求：

1. 数据静态写在 `backend/app/rules/`（类似 `occupations_data.py`），**运行时不读 `资料/`**。
2. `list_weapons()` / `get_weapon(id)`；未知 id 明确报错。
3. `apply_weapon(person: dict, weapon_id: str) -> dict`：返回**新字典**，写入至少 `damage`、`impaling`；若为火器再写 `malfunction`（故障值）；建议 `magazine`（装弹量）仅当请求 `set_magazine=true` 才写入，**默认不覆盖会话已有弹匣**。
4. **不要**在本包改 `resolve_shot` 的贯穿/DB 公式；只保证调用方字段正确。
5. 近战武器的「+DB」仍由现有近战路径的 `db` 字段提供，不要把 `+DB` 写进 `damage` 字符串里重复加。

#### B. 敌方简易表（平均值）

只收录下列 id（平均值来自第十四章；禁止发明未列出的神祇级敌人）：

| id | 名称 | 关键平均值（须核对原文） | 战斗相关 | 理智损失（展示/sanity 提示用） |
| --- | --- | --- | --- | --- |
| `cultist` | 邪教徒/暴徒（**人造模板**） | STR/CON/SIZ/DEX/POW 用普通人常用值即可：建议 STR50 CON50 SIZ50 DEX50 POW50；HP=10；体格 0；DB 无；格斗 50；闪避 25；射击 40；damage 徒手 `1D3`；armor 0 | 每轮 1 攻 | 无（凡人） |
| `ghoul` | 食尸鬼 | STR80 CON65 SIZ65 DEX65 INT65 POW65；HP13；DB 1D4；体格 1；MOV9；格斗 40；闪避 40；每轮攻击 **3**；伤害 `1D6`（+DB）；armor **本包先记 0** | 见下「不做」 | `0/1D6` |
| `deep_one` | 深潜者 | STR70 CON50 SIZ80 DEX50 INT65 POW50；HP13；DB 1D4；体格 1；MOV8；格斗 45；闪避 25；每轮 1 攻；伤害 `1D6`；**armor 1** | — | `0/1D6` |

实现要求：

1. `list_foes()` / `get_foe(id)` / `spawn_foe(id) -> dict`：产出可直接传入 `resolve_melee` / `resolve_shot` 的人物字典（含 `id`、`hp`、`max_hp`、`dex`、`con`、`str`、`pow`、`fight`、`dodge`、`shoot`、`damage`、`build`、`db`、`armor`、`impaling`、`auto` 默认 true、`attacks_per_round`）。
2. `db` 用引擎已有结构，例如 1D4 → `{"dice":1,"sides":4,"flat":0}`；无加值 → 全 0。
3. **食尸鬼「枪械与抛射伤害减半」本包不做自动结算**；条目 `kp_note` / `specials` 里写明文案即可，留给包 C。
4. **食尸鬼咬住战技**本包不做；玩家仍可用通用 `kind=maneuver`。
5. `cultist` 是便利模板，须在数据里标 `source: "synthetic"`，AGENT 写明「非第十四章条目」。

#### C. 遭遇接线（最小）

1. **前端**：跑团页增加
   - 「装备武器」下拉（调查员）：选中后把 `damage`/`impaling`（及可选故障）填进玩家侧；火器可提示装弹量。
   - 「载入敌人」下拉（对手）：选中后用 `spawn_foe` 的字段填满 `PersonFields`（含 `auto=true`、体格、护甲对应到请求）。
   - 可选只读：「本轮行动顺序」按钮 → 调已有 `POST /api/rules/combat/order`（或薄封装），把当前玩家+对手（及会话遭遇名单）送去排序并展示。
2. **`combatant()` 必须修正**：传入 `impaling`（来自人物或武器）、`armor`（来自人物，默认 0）、火器相关时带上 `malfunction`（若页面有状态）。否则本包数据毫无意义。
3. **会话（推荐，轻量）**：`encounter: { foes: [ {id, template, hp, max_hp, ...} ], notes?: str }`；「载入敌人」时可 `updateSession` 写入一份快照；**不要**新发明一套战斗状态机。生命仍以当次 `act` 返回的 `vitals` / 页面本地 Person 为准；会话遭遇名单用于刷新后回填。
4. **不要新增 `kind`**（优先）。若确需统一写回，只允许只读型 `kind=encounter` 且**无玩家骰、不改生命公式**；非法扩展其它 kind。默认推荐：**零新 kind**。
5. 结算仍只走现有 `melee` / `shot` / `semiauto` / `autofire` / `maneuver` / `seek_cover`；骰只在 `rules/*`。

---

## 1. 目标（最少可玩）

1. 规则数据与纯函数：`weapons_data` + `weapons.py`，`foes_data` + `foes.py`（文件名可微调）。
2. 直连 API（推荐）：
   - `GET /api/rules/weapons`、`GET /api/rules/weapons/{id}`
   - `GET /api/rules/foes`、`GET /api/rules/foes/{id}`（或 `POST /api/rules/foes/spawn`）
   - 行动顺序继续用已有 `POST /api/rules/combat/order`
3. 跑团页可选武器/敌人；`combatant()` 带上 `impaling` 与 `armor`。
4. 自检锁定表内数值与套用结果；旧 `check_combat_sanity.py` 不回归。
5. AGENT/README：本包进行中→完成后勾选；写明完整武器总表 / 60° / 特殊护甲 / 怪物战技仍未做。

---

## 2. 实现顺序

### A. 数据 + 纯函数 + 自检锁点

- `get_weapon("revolver_38")["damage"] == "1D10"` 且 `impaling is True`，故障 100，装弹 6。
- `apply_weapon` 后人物 `damage`/`impaling` 正确；近战刀 `impaling True`；徒手 `impaling False`。
- `spawn_foe("ghoul")`：hp/max_hp=13，fight=40，build=1，db 为 1D4，attacks_per_round=3。
- `spawn_foe("deep_one")`：armor=1，fight=45，damage `1D6`。
- 未知 id 抛错或返回 404（API）。

### B. API

- 列表接口返回 id、中文名、摘要字段（不要把整章怪物正文塞进 JSON）。
- 不在 API 层掷骰。

### C. 前端接线

- 下拉载入；修正 `combatant()`。
- 用食尸鬼 + 徒手 / .38 走一遍：近战待掷→点掷；射击命中扣血（深潜者应先扣 armor）。
- `npm run build`；遵守 `frontend-ui.mdc`。

### D. 文档

- AGENT「战斗遭遇深化 A」进行中→已落地；预告 B/C/D；刻意未做边界保留。
- README 人类摘要 + API 表补 GET 行；自检命令写入清单。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/weapons_data.py` | **新建** 子集常量 |
| `backend/app/rules/weapons.py` | **新建** list/get/apply |
| `backend/app/rules/foes_data.py` | **新建** 简表常量 |
| `backend/app/rules/foes.py` | **新建** list/get/spawn |
| `backend/app/api/rules.py` | GET 武器/敌人 |
| `frontend/src/pages/Game.tsx` | 下拉 + `combatant()` 修字段 |
| `frontend/src/api/client.ts` | 列表客户端（若已有模式则跟随） |
| `backend/scripts/check_weapons_foes.py` | **新建** |
| `AGENT.md` / `README.md` | 进行中→已落地 |

---

## 4. 明确不做

- **完整**表 XVII 武器总表；弓、机枪、爆炸物、价格经济联动
- **60° 弹幕几何**、自动装填、换弹夹耗轮（AGENT 已列）
- 食尸鬼枪械伤害减半、咬住持续伤、感染等特殊能力自动结算
- 第十四章全书怪物、外神、召唤/驱逐、怪物法术
- 多敌人 AI、自动代选闪避/反击、完整遭遇状态机、追逐（keeper/07）
- 改现有近战/射击/弹幕/战技公式；改幕间与疗程
- 新增施法、花费幸运、日常消费
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编伤害或怪物属性。
2. 武器/敌人数值必须能对照 `16-appendices` / `14-monsters-gods`；人造 `cultist` 须标注。
3. 玩家攻击检定仍 `pending` 后点掷；敌人 `auto=true` 时由引擎代掷（已有）。
4. 同步更新 `AGENT.md` 与 `README.md`。
5. 前端遵守 `.cursor/rules/frontend-ui.mdc`。
6. 本批只做本文件；不要顺手开包 B/C/D 或整表导入。

---

## 6. 验收标准（可勾选）

1. [ ] `GET` 武器列表含本包约定子集；`revolver_38` / `large_knife` / `unarmed` 字段与附录一致。
2. [ ] `spawn_foe("ghoul")` / `deep_one` / `cultist` 数值与本文件表一致；深潜者 `armor=1`。
3. [ ] 跑团页可选武器与敌人填入表单；发起近战/射击时请求体带正确 `damage`、`impaling`、`armor`。
4. [ ] 深潜者被非贯穿近战命中时护甲生效（在现有 `apply_damage` 语义下可测）。
5. [ ] `check_weapons_foes.py`（及未破坏的 `check_combat_sanity.py`）退出码 0；`npm run build` 过。
6. [ ] AGENT/README 写清本包已落地，并写明：完整武器总表、60° 几何、食尸鬼特殊护甲/咬住、更多怪物、遭遇状态机仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下：`.venv\Scripts\python.exe scripts\check_weapons_foes.py`。
- 勿提交 `.env` 或密钥；勿把 `资料/` 正文粘进仓库代码注释以外的可分发位置。

做完后汇报：武器/敌人 id 列表、`combatant()` 新增字段、是否零新 kind、自检摘要、页面上如何点选武器与敌人各打一轮。
