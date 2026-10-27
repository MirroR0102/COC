# Cursor 提示词：战斗遭遇深化 B（武器扩表 · 单发故障 · 装弹）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。本包是方向「战斗/遭遇深化」的**第二包（B）**：在 A 已落地的武器子集/敌方简表/遭遇接线之上，做步枪与霰弹扩表、价格/时代筛选字段、**单发射击接入故障值**、以及**显式装弹动作**（不是自动装填）。做完自检全绿后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 战斗遭遇深化 A 已 PASS（近战+手枪+20 膛霰弹、邪教徒/食尸鬼/深潜者、跑团页下拉、`combatant` 已带 `impaling`/`armor`、零新 kind）。本包按 A 文预告推进，仍**不做**完整表 XVII、60° 几何、食尸鬼特殊护甲/咬住、遭遇状态机（留给 C/D）。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/16-appendices.md` **表 XVII：武器列表**（本包只再摘下列 id）
- `资料/rulebook-kb/keeper/06-combat.md`：为枪支装弹耗战斗轮；**任何攻击检定结果 ≥ 该武器故障值 → 武器故障**（未命中目标）；转轮/泵动/栓动等故障多为卡壳，需 1D6 战斗轮 + 成功机械维修/射击检定（本包可先记结果与文案，完整「每轮重试」UI 可极简）
- 已落地：`backend/app/rules/weapons_data.py` / `weapons.py`（`list_weapons` / `get_weapon` / `apply_weapon(..., set_magazine=False)`）；`foes_*`；`GET /api/rules/weapons`、`/foes`、`POST /foes/spawn`
- 已落地战斗：`resolve_shot` **目前无 `malfunction` 参数**；`graph/game.py` 的 `kind=shot` 已会在有 `magazine` 时 `note_spent_round(..., 1)`，弹匣空走 `empty_magazine`，但**不会**按故障值打断
- 已落地弹幕：`resolve_autofire` / `resolve_semiauto` 已吃 `malfunction` / `magazine`——单发应对齐同一口径，**复用** `_malfunction_threshold` 等内部辅助，禁止另起一套阈值
- 跑团页：`Game.tsx` 装备武器下拉已写 `damage`/`impaling`/`malfunction`；射击请求体对 `autofire` 会带故障，对 **`shot` 仍可能未传故障**——本包必须修齐
- 硬约束：骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending`；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包做：**

1. 武器子集**扩表**（步枪 + 霰弹细分；为每条补 `price_1920s` / `price_modern` / `era` 等可筛字段；旧条目一并补齐）
2. **列表筛选**：`list_weapons` / `GET /api/rules/weapons` 支持按时代（或 `era` 标签）过滤；未知筛选不报 500
3. **单发射击故障**：`resolve_shot`（及 `kind=shot` 接线）在掷出/提交的攻击 d100 **≥ 故障值**时标记 `malfunctioned`，**不计命中伤害**；与弹幕路径语义一致
4. **装弹动作**：显式把弹匣补到武器 `capacity`（或装入 1 发的简化档）；默认耗「一个战斗轮/一个动作」的叙事结果；**禁止**在射击过程中自动装满（AGENT 仍写「自动装填未做」）
5. 霰弹**距离档**：20 膛 / 12 膛等带多档伤害的武器，提供按距离档解析当前 `damage` 的辅助（页面可选档），数值对照附录

**本包不做 / 后续预告：**

| 包 | 内容 |
| --- | --- |
| **C（预告）** | 更多怪物；食尸鬼「枪械伤害减半」等特殊护甲；咬住等怪物专用战技 |
| **D（预告）** | 遭遇状态机、多敌 AI、追逐、60° 几何、完整武器总表 |
| 另文 | 施法、花费幸运、日常消费记账 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有（A）

| 能力 | 路径 / 行为 |
| --- | --- |
| 武器子集 | `unarmed` `brass_knuckles` `small_club` `large_knife` `medium_knife` `revolver_38` `auto_38` `shotgun_20g`（20 膛默认近档伤害 `2D6`，全文档在 `note`） |
| 敌人简表 | `cultist`（synthetic）`ghoul` `deep_one` |
| API | `GET /api/rules/weapons[/{id}]`、`GET /api/rules/foes[/{id}]`、`POST /api/rules/foes/spawn` |
| 跑团页 | 「装备武器」「载入敌人」、可选行动顺序；`combatant()` 已传 `impaling`/`armor`/`malfunction` |
| 单发弹匣 | `kind=shot` 可扣 1 发并写 `magazine_left`；**无故障判定** |
| 自检 | `scripts/check_weapons_foes.py`、`check_combat_sanity.py` |

### 0.2 没有（本包要补）

- 步枪（栓动 .30-06、加兰德等）与 12 膛双管等未入库
- 武器条目缺少统一的价格/时代字段与列表筛选
- `resolve_shot` / `kind=shot` 不读故障值
- 无「装弹」动作（只能手改 NumberStepper / `set_magazine=True` 套用）
- 霰弹多距离档无法在页面一键切换当前结算用 `damage`

### 0.3 规则口径（本包锁死）

#### A. 扩表 id（数值必须对照表 XVII 原文）

在**保留 A 全部 id** 的前提下新增（展示名可用中文；字段名可微调）：

| id | 名称 | 技能 | damage | impaling | 射程 | 每轮 | 装弹量 | 故障 | 价格 20s/现代 | 时代标签 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rifle_3006_bolt` | .30-06(7.62mm) 栓动步枪 | 射击(步枪) | `2D6+4` | true | 110 码 | 1 | 5 | 100 | `$75/$175` | `1920s` `modern` |
| `rifle_garand_m1` | 加兰德 M1/M2 步枪 | 射击(步枪) | `2D6+4` | true | 110 码 | 1 | 8 | 100 | `-/$400` | `postwar` `modern`（原文「二战及以后」） |
| `shotgun_12g_double` | 12 膛双管霰弹枪 | 射击(霰弹枪) | 档位 `4D6/2D6/1D6` | false | `10/20/50` 码 | 1 或 2 | 2 | 100 | `$40/$200` | `1920s` `modern` |

同时：

1. **回头给 A 旧枪**补上同结构的 `price_1920s` / `price_modern`（或单一 `price` 字符串 + 解析）、`era: list[str]`；近战可 `era` 含 `any` 或同样两时代。数值仍以附录为准；缺现代价写 `null`。
2. `shotgun_20g`：增加 `damage_bands`（或等价结构）与 `range_bands_yards: [10,20,50]`；默认仍可用近档 `2D6`。提供 `select_weapon_band(weapon_id, band_index) -> damage`（纯函数）。
3. **不要**一次导入表 XVII 剩余全部步枪/机枪/弓。

#### B. 单发故障

1. 当请求提供 `malfunction`（或人物/武器上的故障值）且攻击 d100 **≥** 该值：结果 `malfunctioned: true`，`hit: false`，不扣目标 HP；宜带简短 `fault_kind`/`note`（卡壳等，可沿用弹幕已有枚举或文案）。
2. 故障检定与命中检定用**同一**攻击骰（与规则「检定结果 ≥ 故障值」一致）；不要另掷一颗「故障骰」。
3. `pending` 阶段仍只锁技能值；点掷/`click` 后才应用故障。
4. 有 `magazine` 时：故障是否仍扣 1 发——**与现有弹幕口径对齐**并在自检里写死；推荐「已击发尝试则扣 1，空仓仍走 empty」。
5. **不要**在本包重做半自动/全自动故障公式。

#### C. 装弹

1. 规则摘要：为左轮/步枪/霰弹等装满通常要**一个战斗轮**；机枪要两轮（本包无新机枪可只写注释）。允许「花一个动作塞 1 发」的简化档（结果注明可能带来后续惩罚骰——若本包不做惩罚骰，写在 `kp_note` 即可）。
2. 推荐实现（二选一，文档写死一种）：
   - **允许唯一新 kind：`reload`**：无玩家骰、不改 HP 公式；入参 `weapon_id` 或 `capacity` + 当前 `magazine`；返回 `magazine`/`magazine_left` 与「耗一轮」叙事字段；会话写回与半自动弹匣相同路径。
   - 或 **零新 kind**：`POST /api/rules/weapons/reload` 纯函数预览 + 前端 `updateSession({ magazine })` + 时间线本地插一条说明。若选此路，ACT_KINDS 不动。
3. **禁止**射击成功后自动 `magazine = capacity`。
4. 跑团页：「装弹」按钮（装满到 `capacity`）；可选「塞 1 发」。装弹后刷新弹匣 Stepper / 会话。

#### D. 价格 / 时代筛选

1. `list_weapons(era: str | None = None)`：`era` 为 `1920s` / `modern` / `postwar` 等标签；无标签参数则返回全部。
2. `GET /api/rules/weapons?era=1920s` 同样过滤；非法 era 返回空列表或 400（选一种写进自检）。
3. 前端：武器下拉旁可选时代过滤（可极简）。

---

## 1. 目标（最少可玩）

1. 扩表三件入库；旧枪有价格/时代字段；`shotgun_*` 可选距离档。
2. `resolve_shot` + `kind=shot` 支持故障；自检锁：骰 = 故障值 → 故障且不扣血。
3. 装弹可把弹匣补满（或 +1）并写回会话；射击不会自动装满。
4. `check_weapons_foes.py`（或新建 `check_weapons_b.py` 并被文档引用）+ 既有战斗自检不回归；`npm run build` 过。
5. AGENT/README：B 进行中→已落地；写明完整总表 / 60° / 食尸鬼特殊 / 遭遇状态机 / **自动装填**仍未做。

---

## 2. 实现顺序

### A. 数据 + 纯函数

- 扩 `weapons_data.py`；`get_weapon("rifle_3006_bolt")["damage"]=="2D6+4"` 且 `capacity==5`、`malfunction==100`、`impaling is True`。
- `rifle_garand_m1`：`capacity==8`；`shotgun_12g_double` 近档伤害解析为 `4D6`，`impaling is False`。
- `select_weapon_band("shotgun_20g", 1) == "1D6"`（若 0-based 近/中/远）。
- `apply_weapon` 仍默认不覆盖已有 `magazine`。

### B. 单发故障接线

- 扩展 `resolve_shot(... , malfunction: int | None = None)`（或从 `attacker["malfunction"]` 读取，但 API/act 请求体须能显式传入）。
- `graph/game.py` 的 `kind=shot` 传入 `action["malfunction"]`；前端 `shot` 请求带上当前故障值。
- 自检：固定 queue/roll 使骰 ≥ 故障 → `malfunctioned` 且目标 hp 不变。

### C. 装弹

- 按选定方案实现；跑团页可点「装弹」；会话 `magazine` 更新。
- 自检：装满后 `magazine == capacity`；射击路径不自动 refill。

### D. API / 前端 / 文档

- 列表 `?era=`；README API 表补行；AGENT 勾 B、预告 C。
- 前端遵守 `frontend-ui.mdc`；克苏鲁暗色、克制动效。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/weapons_data.py` | 扩表 + 价格/时代/霰弹档 |
| `backend/app/rules/weapons.py` | list 筛选、band 选择、reload 纯函数（若需要） |
| `backend/app/rules/combat.py` | `resolve_shot` 接故障 |
| `backend/app/graph/game.py` | `kind=shot` 传 malfunction；可选 `kind=reload` |
| `backend/app/api/rules.py` / `game.py` | query `era`；reload 入参（若走 API/act） |
| `frontend/src/pages/Game.tsx` | 时代过滤、距离档、装弹按钮、shot 带故障 |
| `frontend/src/api/client.ts` | 类型 / ACT_KINDS（仅当新增 reload） |
| `backend/scripts/check_weapons_foes.py` 或 `check_weapons_b.py` | 锁扩表与故障/装弹 |
| `AGENT.md` / `README.md` | B 已落地 + 边界 |

---

## 4. 明确不做

- 完整表 XVII、机枪、爆炸物、弓、价格与幕间经济自动扣款
- **自动装填**、换弹夹耗轮的完整多状态机、故障后每轮重试维修的完整 UI（可只返回「需 1D6 轮 + 维修检定」文案）
- 食尸鬼枪械减半、咬住、更多怪物、遭遇 AI、追逐、60° 几何
- 改近战/战技/疗程/幕间成长公式
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编武器属性。
2. 扩表数值必须能对照附录表 XVII；时代/价格照抄附录「20s/现代」列。
3. 玩家射击检定仍 `pending` 后点掷；故障用同一攻击骰。
4. 同步更新 `AGENT.md` 与 `README.md`。
5. 前端遵守 `.cursor/rules/frontend-ui.mdc`。
6. 本批只做本文件；不要顺手开包 C/D 或整表导入。

---

## 6. 验收标准（可勾选）

1. [ ] 新 id `rifle_3006_bolt` / `rifle_garand_m1` / `shotgun_12g_double` 字段与附录一致；A 旧 id 仍在且不回归。
2. [ ] `GET /api/rules/weapons?era=1920s`（或文档写死的参数）只返回含该时代标签的武器。
3. [ ] `kind=shot`：攻击骰 ≥ 故障值 → `malfunctioned`，目标 HP 不变；正常命中仍扣血（深潜者护甲语义不回退）。
4. [ ] 装弹可将 `magazine` 补到 `capacity`（或 +1 档可用）；射击成功不会自动装满。
5. [ ] 霰弹可选距离档并改变用于结算的 `damage`。
6. [ ] 相关自检退出码 0；`check_combat_sanity.py` 不回归；`npm run build` 过。
7. [ ] AGENT/README 写清 B 已落地，并写明：完整武器总表、自动装填、60°、食尸鬼特殊、遭遇状态机仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下用 `.venv\Scripts\python.exe`。
- 勿提交 `.env` 或密钥；勿把 `资料/` 大段正文粘进可分发代码。

做完后汇报：新增武器 id 列表、单发故障如何接线、装弹选了 kind 还是 API+session、时代筛选参数名、自检摘要、页面上如何选步枪/霰弹档并打一轮故障用例。
