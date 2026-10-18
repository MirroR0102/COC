# Cursor 提示词：规则补全 · 全自动弹幕（分组 / 换目标耗弹 / 半中全中 / 故障）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **F1 → F2 → F3 → F4 → F5** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

对照规则真源：`资料/rulebook-kb/keeper/06-combat.md`「自动武器射击」「全自动射击的攻击检定」「处理各个攻击检定」「武器故障」及黑帮分子汤普森示例（约第 796–1034 行，页码约 97–99）。数值结算只走 `backend/app/rules/`。

**重要：** 上一批 **A（连射第三惩罚→难度）已落地**。本批**禁止重写** `cap_penalty_escalate_difficulty` / `skill_check` 的大成功·不可能难度语义；弹幕循环必须**复用**它们。本批只写/改规则、自检与文档，不改无关业务。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 骰层 `backend/app/rules/dice.py`（已齐，本批只调用）

已有且须复用：

- `cap_penalty_escalate_difficulty(difficulty, bonus_dice=0, penalty_dice=0) -> dict`  
  净惩罚超过 2 枚停在 2；每多出 1 枚难度按 **常规 → 困难 → 极难 → 大成功 → 不可能** 升一级；到顶饱和。返回 `difficulty` / `bonus_dice` / `penalty_dice` / `net` / `escalations` 等。
- `_DIFFICULTY_LADDER`、`required_value`、`skill_check`：已支持 `"大成功"` / `"不可能"`。
- `net_dice` / `roll_bonus_penalty` / `draw` / `roll_formula` / `queue`。

**本批不要**再造一套「第三惩罚升难度」逻辑。

### 0.2 射击 `backend/app/rules/combat.py` · `resolve_shot`

已有（单次射击）：

```text
resolve_shot(attacker, target, difficulty="常规", roll=None, rng=None, queue=None,
             bonus_dice=0, penalty_dice=0, accumulated_penalty=0, half_hidden=False)
```

- 把 `penalty_dice + accumulated_penalty + (1 if half_hidden)` 交给 `cap_penalty_escalate_difficulty`，再 `skill_check`。
- 缺玩家出目 → `pending`；极难难度下非常规大成功则不贯穿（与书「极难难度弹幕最好只命中不贯穿」同口径）。
- `_with_shot_dice` 回写最终难度与净骰。

**缺口（本批要补）：** 没有「一轮全自动」编排——弹幕分组、每组弹数上限、多目标、换目标浪费弹、成功半中/极难全中+半贯穿、故障判定。`resolve_shot` 仍是**单次检定**；弹幕应在其上循环调用（或薄封装），不要把整段弹幕逻辑塞进 `resolve_shot` 的默认路径以致破坏旧单发契约。

### 0.3 API `backend/app/api/rules.py`

- `ShotIn`：`attacker/target/difficulty/roll/bonus_dice/penalty_dice/accumulated_penalty/half_hidden/seed/queue`。
- `POST /api/rules/combat/shot` → `resolve_shot`。
- **尚无**全自动/弹幕专用入参或路由。

### 0.4 自检

- `backend/scripts/check_autofire_difficulty.py`：只锁 **惩罚封顶升难度** + 单次 `resolve_shot` 吃 `accumulated_penalty`。本批**不要删改**其既有断言语义；弹幕用例放新建脚本（或同文件新增独立段落，且旧断言仍绿）。

### 0.5 AGENT 口径

- **已落地**：连射惩罚封顶升难度、掩体、寡不敌众、临时疯狂扣轮、剩余战技等。
- **未接仍含**：「全自动弹幕拆分」。

### 0.6 规则书要点（实现必须对齐，勿扩写）

出处：`keeper/06-combat.md`「自动武器射击」起。

**模式区分：**

| 模式 | 书中口径 | 本批 |
|------|----------|------|
| 全自动 | 扣一次扳机连续开火至松扳机或弹尽；声明发数 ≤ 载弹量；拆成多组弹幕，每组分别攻击检定 | **做** |
| 短点射 | 一次扣扳机 2 或 3 发；视为**一组**弹幕；弹数由**武器**决定，**与技能无关** | **做**（参数化 `burst_size` 2/3；不做武器表死查） |
| 半自动多次单发 | 与手枪连射相同：每发分别检定且各承受 1 惩罚 | **明确不做**专用循环（调用方可多次调现有 `resolve_shot(penalty_dice=1)`） |

**弹幕容量（全自动）：**

- 每组弹数上限 = `floor(射击技能 / 10)`，但**不少于 3**（书：不论技能多低，全自动弹幕不少于 3 发）。
- 例：技能 47 → 上限 4；技能 63 → 上限 6；技能 40 → 上限 4（黑帮分子示例）。
- 玩家可声明**小于上限**的组弹数（例：省弹每目标 4 发而非满 6）。
- 短点射：组弹数 = 武器的 2 或 3，不受技能 /10 约束。

**攻击检定顺序（每组弹幕或每个新目标各一次）：**

1. **第一次**检定：按通常射击（距离定难度 + 其它调整：瞄准奖励、半遮掩惩罚、寻找掩体惩罚等，由调用方并入 `bonus_dice`/`penalty_dice`/`half_hidden`/`difficulty`）。
2. **第二次及之后**：每次再 **+1 惩罚**（或去掉 1 奖励）。若将产生第 3 枚惩罚 → **停在 2 惩罚并把难度升 1 级**（书原文）。  
   → 实现时用已有 `cap_penalty_escalate_difficulty`；序列第 *n* 次检定的「连射累计惩罚」语义与现 `accumulated_penalty` 对齐（第 1 次 = 0，第 2 次 = 1，…），再叠加本目标上的掩体等惩罚。
3. 换新目标也要**分别掷骰**；累计惩罚按「本轮已做的攻击检定次数」递增，**不**因换目标清零（见 63% 技能打三目标示例：第 1/2/3 目标分别 0/1/2 惩罚）。

**换目标浪费弹药：**

- 目标须在合理角度内（约 60°）——引擎可只接受调用方保证，或留布尔/备注字段；**不做**几何演算。
- 枪口在目标间移动：每米/码浪费 **1 发**。这是**额外消耗**，**不影响**弹幕容量、攻击检定、是否加惩罚（书明文）。

**命中处理（对应该组弹数 `n`）：**

- **攻击成功（非常规极难贯穿档）**：命中弹数 = `max(1, floor(n / 2))`；每发单独减护甲后累加伤害（可实现为对命中弹数循环 `_strike_damage`/`apply_damage`，或等价合计且自检锁死）。
- **极难成功**：全部 `n` 发命中；其中前半 `max(1, floor(n / 2))` 发造成**贯穿**；每发减护甲。  
  若该次检定的**难度等级已是极难**，则本组最好结果也只是命中、**不能贯穿**（与现 `resolve_shot` 的 `extreme_impale` 口径一致，弹幕层必须遵守）。
- **失败**：0 发命中（若同时触发故障，见下）。

**武器故障：**

- 任一攻击检定出目 **≥ 武器故障值**（表 XVII，本批由调用方传入 `malfunction`/`fault` 整数）→ 本次未命中，且**枪根本没开火**。
- 转轮 / 中折 / 手动枪机：多为哑弹（本批可用 `fault_kind="dud"` 或由调用方传入种类）。
- 杠杆式等卡壳：修理需 **1D6 战斗轮** + 成功的机械维修或射击检定；每轮可试一次——本批可返回 `jam_rounds`（引擎 `draw(6)`）与 `needs_repair=True`，**不做**跨回合自动修理状态机。
- 出目同时是**大失败**时：书允许守秘人在故障与其它后果（命中队友、自伤）间选择——本批返回 `fumble=True` + `malfunction=True`（若达标），**不**自动替 KP 选定队友伤害；可选字段留给调用方。

**示例锚点（自检建议锁死）：**

- 技能 63、基础射程、对单目标多组 6 发：第 1 组常规；第 2 组 1 惩罚；第 3 组 2 惩罚；第 4 组 2 惩罚 + 难度升到困难。
- 技能 40、每目标 4 发 × 三目标：三次检定累计惩罚 0/1/2；目标间距 3 米 × 两段空隙 = 浪费 6 发（总耗弹 = 12 + 6）。
- 半遮掩 + 第三次检定本应 3 惩罚 → 封顶 2 惩罚且难度升一级（已有 helper；弹幕编排须走出同样结果）。

---

## 1. 目标（本批验收范围）

缺省保持兼容：不走新弹幕 API / 不传新字段时，单次 `resolve_shot` 与现行为完全一致。

### F1. 弹幕容量与分组规划（纯函数）

新增（命名可微调，但文档与自检一致），例如：

- `autofire_burst_capacity(skill: int) -> int`：`max(3, skill // 10)`。
- `plan_autofire_barrages(...)`（或拆成更小纯函数）：根据 `mode`（`full_auto` / `short_burst`）、技能、声明总发数或每目标发数、目标列表、目标间距（米/码）、可选弹匣剩余，产出：
  - 各组：`bullets`、`target_id`（或索引）、`check_index`（本轮第几次攻击检定，从 1 起）、`accumulated_penalty`（供 `resolve_shot`，通常为 `check_index - 1`）、
  - 组间 `wasted_ammo`、
  - `total_ammo_spent`（命中用弹 + 浪费；不超过载弹量时截断规则须写清并自检）。

短点射：一组，`bullets` ∈ {2,3}，与技能无关。

### F2. 单组弹幕结算（命中弹数 + 伤害）

在 F1 规划出的**一组**上结算一次攻击检定：

- 复用 `resolve_shot`（或抽取与其共享的检定核心），传入该组的 `difficulty` / `bonus_dice` / `penalty_dice` / `accumulated_penalty` / `half_hidden` / `roll`。
- 根据成功等级与最终难度，计算 `hits`、`impales`（贯穿发数），再对目标结算伤害（每发减护甲）。
- 玩家缺出目：整组（或整轮编排）返回 `pending`，**不得**先掷敌人侧以外的玩家骰。

建议入口名（二选一，保持一致）：`resolve_autofire_barrage` 或 `resolve_barrage_group`。

### F3. 一轮全自动编排

`resolve_autofire`（名称可定）：接受射击者、目标序列（每目标可带自身 `half_hidden`/`penalty_dice`/`bonus_dice`）、模式、声明火力、故障值、弹药等；内部 F1 规划 → 按序 F2 结算；返回：

- 各组结果列表、总耗弹、浪费弹、是否故障/卡壳、（可选）中止后续组（故障后本轮不再继续开火——与示例「卡壳后逃离」一致，默认故障即停止后续组）。
- 固定 `queue` 可复现黑帮分子式多组结果。

### F4. 武器故障钩子

- 入参 `malfunction`（故障值，int；缺省 `None`/`0` 表示本批不检故障，保持旧射击可测性）。
- 出目 ≥ 故障值 → `malfunctioned=True`，该组 `hit=False`、伤害 0，并标记枪未开火；后续组默认跳过。
- 卡壳：引擎掷 `1D6` → `jam_rounds`；哑弹不掷修理轮数（或 `jam_rounds=0`）。
- **不要**实现完整表 XVII 武器库；种类用可选枚举/`fault_kind` 字符串。

### F5. API + 自检 + 文档

- 新增 `POST /api/rules/combat/autofire`（或等价路径），Pydantic 模型覆盖 F3 所需字段；旧 `/combat/shot` **不动默认语义**。
- 新建 `backend/scripts/check_autofire_barrage.py`（名可微调）：覆盖容量、浪费弹、半中/全中、惩罚序列升难度、故障中止、pending、API 烟测。
- 同步 `AGENT.md` + `README.md`。

---

## 2. 文件清单（预计会改）

| 路径 | 动作 |
|------|------|
| `backend/app/rules/combat.py` | 新增弹幕规划/结算/编排；**复用** `cap_penalty_escalate_difficulty` 与现有 `resolve_shot` 或共享核心；不破坏单发缺省 |
| `backend/app/rules/dice.py` | **原则上不改**；仅当发现弹幕必需的极小纯函数更适合放骰层时才加，且不得改 `cap_penalty_escalate_difficulty` 既有语义 |
| `backend/app/api/rules.py` | 新增 Autofire 入参模型与路由；透传 `seed`/`queue` |
| `backend/scripts/check_autofire_barrage.py` | **新建**本批主自检 |
| `backend/scripts/check_autofire_difficulty.py` | 仅回归；保持全绿，勿削弱 A 的断言 |
| `AGENT.md` / `README.md` | 强制同步（见 §6） |

可选：若伤害「每发减甲」需要小 helper，仍放 `combat.py`（或现有 `apply_damage` 旁），不要新开无关包。

---

## 3. 明确不做（写进实现，禁止顺手做）

- **重写**惩罚封顶升难度 / 大成功·不可能判定（必须调用现有 dice helper）。
- 手枪连射 / 半自动「每发 1 惩罚」的专用整轮 API 或前端连射 UI（书中另条；调用方多次 `resolve_shot` 即可）。
- 表 XVII 全武器列表入库；自动从枪名查故障值 / 点射弹数。
- 60° 射界几何、地图坐标、掩体材质护甲穿透。
- 装填一轮 / 换弹匣 / 弹链两轮的行动经济引擎（可在结果里附注释字段，不做回合强制）。
- 故障后的自动修理检定循环、命中队友/自伤的自动选目标。
- 战斗轮 DEX+50 持枪顺序引擎改造（已有 `turn_order` 则勿顺手大改）。
- 表ⅧⅨⅩ、不定性疯狂疗程、用户登录、MySQL、Chroma、`stage` 升级、建卡 LLM 顾问、前端大改。
- 会话自动扣减弹匣库存（返回 `ammo_spent` 即可，由调用方记账）。
- **改硬约束**：骰点只走 rules；玩家缺出目 pending；出目前 KP 不叙事成败。

---

## 4. 验收标准（勾选）

### F1 容量与规划

- [ ] `floor(skill/10)` 与下限 3：`47→4`、`63→6`、`20→3`、`40→4`
- [ ] 短点射组弹数仅为 2 或 3，与技能无关
- [ ] 多目标间距浪费弹：3 米 × 2 段空隙 = 6；浪费**不**增加 `accumulated_penalty`、不改变组弹数上限
- [ ] 声明小于上限的组弹数被尊重

### F2 / F3 结算与编排

- [ ] 第 n 次检定 `accumulated_penalty == n-1`，并经 `cap_penalty_escalate_difficulty` 得到与书例一致的难度（含第 4 组：2 惩罚 + 困难）
- [ ] 常规成功：命中 `max(1, n//2)`；极难成功：全中且半贯穿；难度已是极难时不贯穿
- [ ] 每发减护甲；固定 `queue` 可断言总伤
- [ ] 故障后默认不再结算后续组
- [ ] 玩家 `auto=False` 且缺出目 → `pending`（至少第一组）

### F4 故障

- [ ] 出目 ≥ `malfunction` → 未命中 + `malfunctioned`；卡壳种有 `jam_rounds` ∈ [1,6]（`queue` 可锁）
- [ ] `malfunction` 缺省时不改变旧单发射击行为

### F5 API 与回归

- [ ] 新路由可提交多目标弹幕并返回分组结果
- [ ] `POST /api/rules/combat/shot` 旧用例仍绿

```powershell
cd C:\Users\LENOVO\Desktop\AI-Projects\COC\backend
.\.venv\Scripts\python.exe scripts\check_autofire_barrage.py
.\.venv\Scripts\python.exe scripts\check_autofire_difficulty.py
.\.venv\Scripts\python.exe scripts\check_bonus_penalty.py
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
.\.venv\Scripts\python.exe scripts\check_rules_core.py
.\.venv\Scripts\python.exe scripts\check_kp.py
```

（未改 KP 图时 `check_kp.py` 至少确认射击 pending 契约未破；改了 `game.py` 则必须绿。）

---

## 5. 硬约束提醒（违反=回滚）

1. 出目、伤害、故障轮数、弹幕命中发数**只在** `backend/app/rules/` 计算；禁止 LLM / 前端 / `Math.random` / 图节点编造。
2. 玩家射击检定缺出目 → 只返回 `pending` / `pending_roll`；出目前 KP 不得叙述命中或故障成败。点掷 `click=true` 由引擎按净奖罚掷十位。
3. 惩罚封顶升难度**只通过**现有 `cap_penalty_escalate_difficulty`；禁止平行实现。
4. 单发 `resolve_shot` 缺省契约不变；弹幕为显式新入口。
5. 完成本批必须同步 `AGENT.md` 与 `README.md`。
6. 用户未要求不要 `git push` / 改 git config / `--force`。

---

## 6. 做完后同步文档（强制）

同时改 `AGENT.md` 与 `README.md`，口径一致：

- **当前状态 / 已落地**：写明全自动弹幕已落地——分组（技能/10 下限 3）、短点射 2/3、换目标浪费弹、半中/极难全中与半贯穿、故障/卡壳；**复用**连射惩罚封顶升难度。
- **未接 / 再估**：去掉「全自动弹幕」；保留表ⅧⅨⅩ、不定性疯狂疗程、登录/MySQL/Chroma、战利品等。
- **主要 API**：补充 `POST /api/rules/combat/autofire`（或实际路径）字段表；注明旧 `/combat/shot` 仍为单次射击。
- **自检**：写上 `check_autofire_barrage.py` 通过条件；保留 `check_autofire_difficulty.py` 为惩罚封顶回归。
- **硬约束**：弹幕出目与伤害同属 rules；故障骰由引擎掷。

---

## 7. 实施顺序与收尾

1. 只读本提示词 + 当前 `dice.py`（`cap_penalty_escalate_difficulty`）+ `combat.resolve_shot` + `check_autofire_difficulty.py` + `keeper/06` 自动武器段，确认命名再改代码。
2. **F1 → F2 → F3 → F4 → F5**；每步能跑新自检相关断言。
3. 全绿后同步两份文档。
4. 向用户汇报：改了哪些文件、自检命令与结果、确认复用了升难度 helper、确认未越界（半自动专用 API / 武器全表 / 表ⅧⅨⅩ / 登录库 / 前端大改）。

成功标准：F1–F5 均可勾选；不做边界清楚；`check_autofire_barrage.py` 与回归脚本全绿；`AGENT.md`+`README.md` 已同步；**未**重写 `cap_penalty_escalate_difficulty`。
