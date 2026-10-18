# Cursor 提示词：规则补全 A+B+C+D（连射第三惩罚→难度 / 寡不敌众 / 掩体 / 临时疯狂扣轮+表Ⅶ）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

对照规则真源：`资料/rulebook-kb/keeper/06-combat.md`、`keeper/08-sanity.md`（及奖罚相关的 `keeper/05-game-system.md`）。数值结算只走 `backend/app/rules/`。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 骰层 `backend/app/rules/dice.py`

已有：

- `net_dice` / `select_bonus_penalty` / `roll_bonus_penalty`：奖罚抵消；净惩罚取高、净奖励取低；`00` 先读 100。
- `skill_check(value, roll, difficulty="常规")`、`required_value`：难度**仅** `"常规"` / `"困难"` / `"极难"`（见 `_DIFFICULTY_LEVEL`）。
- `draw` / `roll_formula`：引擎掷骰；`queue` 供自检锁点。

**缺口：** 没有「惩罚枚数封顶为 2、溢出每枚把难度升一级」的通用 helper。难度阶梯尚未覆盖书中全自动所述的 **大成功 / 不可能** 两档。

### 0.2 战斗 `backend/app/rules/combat.py`

已有：

- `resolve_melee(attacker, defender, response, attacker_roll=None, defender_roll=None, rng=None, queue=None)`：**无** `bonus_dice` / `penalty_dice` 入参。
- `maneuver_dice_budget` / `resolve_maneuver(..., bonus_dice=0, penalty_dice=0, defender_effect=None, ...)`：体格惩罚、四效果 `缴械/击倒/抱摔/拖拽` → 状态位 `disarmed/prone/restrained/moved`；成功不另造伤害。
- `_UNSUPPORTED = ["撞落", "推出窗外", "吸取属性", "寡不敌众", "持续伤害"]`（以未实现战技效果名挂着；**寡不敌众实际是「其它战斗情况」，不是 effect 名**）。
- `resolve_shot(attacker, target, difficulty="常规", roll=None, rng=None, queue=None, bonus_dice=0, penalty_dice=0)`：单次射击；缺出目 `pending`；**无**寻找掩体、**无**半遮掩、**无**连射序列入参。
- 无 `outnumbered_*`、无 `resolve_seek_cover`。

### 0.3 理智 `backend/app/rules/sanity.py`

已有：

- `resolve_sanity` → `temporary_gate` / `indefinite` / `permanent`。
- `resolve_insanity_insight(intelligence, roll=None, rng=None, queue=None, *, auto=False)`：成功 → `temporary_insanity=True` + 引擎 `draw(10)` 得 `hours`；失败 → `suppressed`；缺出目 `pending`。

**缺口：** 无 `bout_rounds`、无表Ⅶ症状、无「扣轮」字段。硬约束第 6 条写明「临时疯狂扣轮仍未做」。

### 0.4 API `backend/app/api/rules.py`

- `POST /api/rules/combat/melee` → `MeleeIn`：无奖罚字段。
- `POST /api/rules/combat/maneuver` → `ManeuverIn`：有 `bonus_dice` / `penalty_dice`。
- `POST /api/rules/combat/shot` → `ShotIn`：仅 `attacker/target/difficulty/roll/seed/queue`；**模型未声明** `bonus_dice`/`penalty_dice`，且 handler **未传**给 `resolve_shot`（函数签名虽支持）。
- `POST /api/rules/sanity/insight` → `InsightIn`：无 bout/症状字段。
- 无 cover / bout 专用路由。

### 0.5 自检（路径在 `backend/scripts/`，不是仓库根 `scripts/`）

- `check_bonus_penalty.py`：奖罚抵消；**无**第三惩罚→难度。
- `check_maneuver.py`：体格、四效果、撞落 `applied=False`、API、KP pending。
- `check_combat_sanity.py`：近战/射击/伤害/濒死/理智门槛与洞察；**无**掩体/寡不敌众/症状/连射难度。

### 0.6 规则书要点（实现时必须对齐）

**A 连射第三惩罚→难度**（`06` 全自动射击的攻击检定）：

- 第二次及之后每次检定 +1 惩罚（或去掉 1 奖励）。
- 若将产生**第 3 枚**惩罚：停留在 **2** 枚惩罚，难度 +1 级：  
  **常规 → 困难 → 极难 → 大成功 → 不可能**。
- 本批做成 **dice 通用 helper**，供连射循环与 `resolve_shot` 调用；**不做**整段弹幕拆分。

**B 寡不敌众**（`06`「其它战斗情况」）：

- 目标本轮已做过闪避或反击后，本轮后续对其**近战**攻击检定获 **+1 奖励骰**；**不适用远程**。
- 多攻：需同等次数闪避/反击后才给奖励；神话免疫仅留 `immune_outnumbered` 布尔，不做第 14 章全表。
- 调用方传入本轮已用防御次数；引擎不自动记账。

**C 掩体**（`06` 射击调整）：

1. **寻找掩体**：闪避检定；成功 → 射击者承受 1 惩罚；**无论成败**失去下一次攻击机会（本轮已攻击则失下一轮；多攻则失去全部攻击机会）。成功后唯一选择是继续闪避直到下次攻击。
2. **掩体和遮蔽**：身体隐藏一半及以上 → 射击者 1 惩罚。材质护甲不做。

**D 临时疯狂扣轮 + 表Ⅶ**（`08`）：

- 同伴在场的即时症状持续 **1D10 战斗轮**（不是整段临时疯狂时长；小时仍是洞察成功后的 1D10 小时）。
- 表Ⅶ（投 1D10）：1 失忆 / 2 假性残疾 / 3 暴力倾向 / 4 偏执 / 5 人际依赖 / 6 昏厥 / 7 逃避行为 / 8 竭嘶底里 / 9 恐惧 / 10 躁狂。  
  9/10 本批只返回症状 id/摘要，**不**展开恐惧/躁狂 D100 百表。

---

## 1. 目标（本批必须全部做完）

按顺序实现 A、B、C、D。缺省行为保持兼容：旧调用不传新字段时结果与现在一致。

### A. 连射「第三惩罚→难度」通用规则

1. 在 `dice.py` 新增纯函数（命名建议，实现时二选一保持一致并写进文档）：
   - `cap_penalty_escalate_difficulty(difficulty: str, bonus_dice: int = 0, penalty_dice: int = 0) -> dict`  
     或等价名如 `apply_penalty_difficulty_cap(...)`。
2. 行为：
   - 先按现有语义理解「欲加」的奖罚（可与调用方已算好的 `bonus_dice`/`penalty_dice` 一起交给 helper；helper 内部用与 `net_dice` 兼容的方式得到净惩罚侧的「惩罚枚数」）。
   - **惩罚骰数值封顶 2**；每溢出 1 枚惩罚 → 难度升 1 级。
   - 难度阶梯：`常规` → `困难` → `极难` → `大成功` → `不可能`。已在 `不可能` 再溢出仍停在 `不可能` + 2 惩罚（或明确文档化的饱和规则，自检锁死）。
   - 返回至少：`difficulty`、`bonus_dice`、`penalty_dice`（封顶后）、`escalations`（升了几级）、以及可喂给 `net_dice`/`skill_check` 的字段。
3. 扩展 `required_value` / `skill_check`（或并列薄封装），使难度 `"大成功"` / `"不可能"` 可判定：
   - **大成功**难度：仅出目 `1`（大成功）算过关；其它皆失败（成功门槛按书：需要大成功）。
   - **不可能**：恒失败（`success=False`）；仍可报告 `level`（如大失败规则按 needed 处理时需有合理 `required`，自检写清）。
4. `resolve_shot` 增加可选入参（保持缺省不变），例如：
   - `accumulated_penalty: int = 0`（连射序列已叠加的惩罚枚数，或「第几次检定」由调用方换算成欲加惩罚），  
   - 和/或直接吃 helper 结果；
   - 最终用封顶后的 `difficulty` + 净奖罚掷骰/判定；`pending` 时把最终 `difficulty`/`bonus_dice`/`penalty_dice`/`net` 写进 `pending`。
5. API：`ShotIn` 补上 `bonus_dice`/`penalty_dice`（本来函数就有）及本批连射相关可选字段，**真正传给** `resolve_shot`。
6. 自检：扩展 `check_bonus_penalty.py`，或新建 `backend/scripts/check_autofire_difficulty.py`（二选一，AGENT 写清路径）。

### B. 寡不敌众

1. 纯函数（建议名 `outnumbered_bonus(...)` 或 `melee_outnumbered_bonus`），入参至少：
   - `defenses_used_this_round: int`（本轮已用闪避/反击次数）
   - `defender_attacks_per_round: int = 1`
   - `immune_outnumbered: bool = False`
   - 返回攻击方是否获得 **+1 奖励骰**（0 或 1）。
2. 规则：`not immune` 且 `defenses_used_this_round >= defender_attacks_per_round` → +1；否则 0。远程不适用（`resolve_shot` **不要**自动加）。
3. `resolve_melee` / `resolve_maneuver` 接受可选入参（如 `defenses_used_this_round`、`defender_attacks_per_round`、`immune_outnumbered`，或直接 `outnumbered_bonus_dice`），并入攻击方奖罚预算后再 `net_dice`。
   - `resolve_melee` 需新增 `bonus_dice`/`penalty_dice`（及上述字段），缺省 0，行为与旧版一致。
4. 从 `_UNSUPPORTED` **移除** `"寡不敌众"`（它不是战技 effect；实现后不应再出现在「未实现效果」列表里）。撞落等其余项保留。
5. API：`MeleeIn` / `ManeuverIn` 透传可选字段。
6. 自检：扩展 `check_maneuver.py` 与/或 `check_combat_sanity.py`——例：本轮已闪避 1 次后，第二次近战攻击方净骰含 +1 奖励；射击即使 `defenses_used` 很大也不加。

### C. 掩体

1. 新增 `resolve_seek_cover(actor, roll=None, rng=None, queue=None, *, attacks_per_round: int = 1, already_attacked_this_round: bool = False)`（参数名可微调，但语义必须齐全）：
   - 玩家缺出目 → `pending`（`kind` 建议 `"闪避"` 或 `"寻找掩体"`，与现有 pending 风格一致，自检锁死）。
   - 闪避检定成功 → `cover_penalty_on_shooter=True`（或等价标记）。
   - **无论成败** → `lose_next_attack=True`；若 `attacks_per_round > 1`，表示失去全部攻击机会（返回字段如 `attacks_lost` / `lose_all_attacks`）。
   - 不造成伤害、不改 HP。
2. `resolve_shot` 增加 `half_hidden: bool = False`（或 `cover_penalty: bool = False`）：为真则射击者 **+1 惩罚骰**（再经 A 的封顶 helper，若同时有连射惩罚）。
   - 寻找掩体成功带来的「射击者 +1 惩罚」由调用方在下一次 `resolve_shot` 传入（本批不强制会话记账）。
3. API：新路由 `POST /api/rules/combat/seek-cover`（推荐），或在现有路由旁路；`ShotIn` 增加 `half_hidden`（及已有奖罚字段）。
4. 自检：扩展 `check_combat_sanity.py` 或新建 `check_cover.py`。

### D. 临时疯狂扣轮 + 表Ⅶ

1. 扩展 `resolve_insanity_insight` **或**新增 `resolve_madness_bout`（可在 insight 成功后由 API 串联调用）：
   - 当 `temporary_insanity` 为真：引擎再掷 **1D10** → `bout_rounds`；再掷 **1D10** → 表Ⅶ `symptom_roll`。
   - 映射 `symptom_id` / `symptom_summary`（中文短名即可，对齐表Ⅶ 1–10）。
   - 9/10：`symptom_id` 为 `恐惧` / `躁狂`，可带 `needs_phobia_roll` / `needs_mania_roll` 布尔；**不**实现百表。
   - 压抑记忆（失败）时不掷 bout/症状；`hours` 仍为 `None`。
   - `queue`：在现有「小时」之后追加轮数与症状骰（文档写明弹出顺序，自检用固定 queue 断言）。
2. 返回字段建议：保留现有字段，并增加 `bout_rounds`、`symptom_roll`、`symptom_id`、`symptom_summary`（失败时这些为 `None`）。
3. API：扩展 `InsightIn`/`/sanity/insight` 响应；或新增 `POST /api/rules/sanity/bout`。缺智力出目仍只 `pending`。
4. 本批只产出状态字段；**不**做战斗轮引擎强制跳过玩家行动。
5. 自检：`check_combat_sanity.py` 用固定 `queue` 断言轮数与症状编号；确认骰由引擎掷、调用方不能编造。

---

## 2. 文件清单（预期会改）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/dice.py` | A：封顶+升难度 helper；扩展难度阶梯与 `skill_check`/`required_value` |
| `backend/app/rules/combat.py` | B：寡不敌众 helper + melee/maneuver 入参；C：`resolve_seek_cover` + shot 半遮掩；A：shot 吃封顶；`_UNSUPPORTED` 去掉寡不敌众 |
| `backend/app/rules/sanity.py` | D：扣轮 + 表Ⅶ |
| `backend/app/api/rules.py` | 透传新字段；shot 真正传入奖罚；seek-cover 与/或 bout 路由 |
| `backend/scripts/check_bonus_penalty.py` 和/或新建 `check_autofire_difficulty.py` | A 验收 |
| `backend/scripts/check_maneuver.py` | B（及回归） |
| `backend/scripts/check_combat_sanity.py` 和/或 `check_cover.py` | B/C/D |
| `AGENT.md` + `README.md` | 强制同步（见第 6 节） |

非必须但允许：极小 KP/图适配——**仅当**新 API 字段要进 `pending_roll` 且旧契约会坏时；禁止前端大改。

---

## 3. 明确不做（写进实现，禁止顺手做）

- 撞落 / 推出窗外（含坠落伤害式）
- 吸取属性通用钩子 + 怪物条目
- 「持续劣势」多轮状态机（勿把 AGENT 旧称「持续伤害」做成每轮扣 HP）
- 全自动弹幕拆分（每组弹数=技能/10、换目标耗弹、命中一半/全部、故障表）
- 手枪三连射整轮循环专用 API / 前端连射 UI
- 表Ⅷ 总结症状全文、表Ⅸ/Ⅹ 恐惧与躁狂 D100 全文
- 不定性疯狂治疗、潜在疯狂再触发完整状态机
- 战斗轮引擎强制跳过玩家行动（D 只返回字段）
- 会话/回合自动记账寡不敌众或掩体（调用方传入即可）
- 神话生物免疫完整表（仅 `immune_outnumbered` 布尔）
- 掩体材质护甲穿透、「延迟行动狙杀现身」时机引擎
- MySQL / Chroma / 用户登录 / 健康检查 `stage` 升级
- 建卡大模型顾问、前端大改（除非 API 契约必须的最小改动）
- **改硬约束口径**：骰点只走 rules；缺出目 pending；玩家 click；出目前 KP 不叙事成败

---

## 4. 验收标准（可勾选）

### A

- [ ] helper：惩罚封顶 2；溢出使难度按 常规→困难→极难→大成功→不可能 升级
- [ ] `skill_check`（或封装）能判定 `大成功` / `不可能` 难度
- [ ] `resolve_shot` 可选吃累计惩罚并返回最终难度与净骰；缺省行为不变
- [ ] `ShotIn` 能传 `bonus_dice`/`penalty_dice` 且生效
- [ ] 自检通过：

```powershell
cd C:\Users\LENOVO\Desktop\AI-Projects\COC\backend
.\.venv\Scripts\python.exe scripts\check_bonus_penalty.py
# 若新建了专用脚本则再跑：
.\.venv\Scripts\python.exe scripts\check_autofire_difficulty.py
```

### B

- [ ] 已防御达标后近战 +1 奖励；远程不加；`immune_outnumbered` 为真不加
- [ ] `resolve_melee` / `resolve_maneuver` 缺省与旧行为一致
- [ ] `_UNSUPPORTED` 不再含「寡不敌众」
- [ ] 自检：

```powershell
.\.venv\Scripts\python.exe scripts\check_maneuver.py
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
```

### C

- [ ] `resolve_seek_cover`：成功标记射击惩罚；无论成败失下次（或多攻全部）攻击机会；玩家缺出目 pending
- [ ] `resolve_shot(half_hidden=True)`（或等价）射击者 +1 惩罚
- [ ] 自检（扩展或新建）通过，且旧射击用例仍绿

### D

- [ ] insight 成功后有引擎掷的 `bout_rounds`（1–10）与表Ⅶ `symptom_id`；失败无 bout
- [ ] 固定 `queue` 可断言具体轮数与症状编号；9/10 不展开百表
- [ ] `hours` 行为保持；缺智力出目仍 pending
- [ ] 自检：

```powershell
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
```

### 回归

```powershell
.\.venv\Scripts\python.exe scripts\check_rules_core.py
.\.venv\Scripts\python.exe scripts\check_bonus_penalty.py
.\.venv\Scripts\python.exe scripts\check_maneuver.py
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
.\.venv\Scripts\python.exe scripts\check_kp.py
```

（若本批未改图且时间紧，`check_kp.py` 至少确认 pending 契约未破；改了 `game.py` 则必须绿。）

---

## 5. 硬约束提醒（违反即回归）

1. 骰点与数值结算**只走** `backend/app/rules/{dice,combat,sanity,...}.py`，禁止 LLM/前端/`Math.random`/图节点编造出目、伤害、理智损失、扣轮、症状编号。
2. 玩家骰（战技、射击、闪避/寻找掩体、理智、临时疯狂智力检定）**缺出目只返回 pending**；出目前 KP 不得叙事成败。点掷是 `click=true`，由引擎按净奖罚掷十位。
3. 敌人攻击骰、伤害骰、重伤/濒死体质、理智损失骰、临时疯狂 **1D10 小时** 与本批 **1D10 扣轮 / 表Ⅶ 症状骰**，一律由引擎掷。
4. 急救成功不得生成攻击。
5. 完成本批后必须同步 `AGENT.md` 与 `README.md`（见下）。
6. 用户未要求则不要 `git push` / 改 git config / `--force`。

---

## 6. 做完后同步文档（强制）

同时改 `AGENT.md` 与 `README.md`，口径一致：

- **当前状态 / 已完成**：写明 A–D 已落地（连射惩罚封顶升难度、寡不敌众、寻找掩体+半遮掩、临时疯狂扣轮+表Ⅶ）。
- **未接 / 待办**：撞落、推出窗外、吸取属性、持续劣势、全自动弹幕、表ⅧⅨⅩ、登录/MySQL/Chroma 等仍未做。
- **硬约束**：把「临时疯狂扣轮仍未做」改成已做口径（扣轮与表Ⅶ由引擎掷；战斗轮强制跳过仍可标未接）。
- **主要 API**：补充 shot 奖罚/半遮掩/连射相关可选字段、seek-cover、insight/bout 新字段。
- **自检**：写上新增或扩展的脚本名与通过条件。
- **战技段落**：寡不敌众从「未实现效果」挪到已实现战斗情况；`_UNSUPPORTED` 列表与文档一致。

---

## 7. 实施顺序与收尾

1. 只读本提示词 + 上述源文件 + `keeper/06`、`keeper/08` 相关段，确认命名后再改代码。
2. **A → B → C → D**；每步跑对应自检。
3. 全绿后同步两份文档。
4. 用中文向用户汇报：改了哪些文件、验收命令输出、明确没做的边界。

成功标准：A–D 均有可勾选验收点；不做边界清楚；自检全绿；`AGENT.md`+`README.md` 已同步。
