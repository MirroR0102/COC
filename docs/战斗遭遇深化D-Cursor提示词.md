# Cursor 提示词：战斗遭遇深化 D（遭遇回合状态机）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。本包是方向「战斗/遭遇深化」的**第四包（D）**：在 A–C 已落地的武器子集、装弹故障、食尸鬼减半/咬住、妖鬼/拜亚基之上，做**最小遭遇回合状态机**（开遭遇 → 按 `turn_order` 排顺序 → 推进当前行动者 / 下一轮）。做完自检全绿后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 战斗遭遇深化 A/B/C 已 PASS。C 文与 AGENT 仍写「遭遇状态机、60°、完整武器总表、自动装填、追逐、多敌 AI」未做。本包**只取其中最小一项：遭遇回合状态机**；其余仍刻意不做。

对照规则真源（**以条文为准，禁止凭记忆编流程**）：

- `资料/rulebook-kb/keeper/06-combat.md`：战斗顺序——敏捷从高到低；持平则格斗技能高者先；准备开火的枪在排序时敏捷 +50
- 已落地：`turn_order(combatants)` 在 `backend/app/rules/combat.py`（纯函数，返回 id 列表）
- 已落地：`POST /api/rules/combat/order`；跑团页「本轮行动顺序」只展示一行文案，**不写会话、不推进回合**
- 已落地会话：`encounter: { foes: [...], notes }`（`store._encounter` 最多 8 个敌人快照，**只有 foes/notes**，无 round / order / active）
- 已落地：`combat_status` 记战技/咬住等；`bout_rounds` 拦攻击；`kind=wait` 只减发作轮，**不是**遭遇推进
- 硬约束：骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending`；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

---

## 给 Kimi K2.7 / Other models（必读）

本仓库已有稳定分层。**必须先打开并模仿**下列现码的命名、分层、写回与 `pending`/`await_roll` 模式，再动手；**禁止**另起风格、新架构、新框架、新状态库，或把结算挪到前端 / LLM。

1. **规则纯函数**：`backend/app/rules/*.py`（本包优先扩 `combat.py` 旁新建 `encounter.py`，或同目录极窄模块；数据常量若需要另文件）。对照 `weapons.py` / `foes.py` / `development.py`：输入 dict → 输出结果 dict；缺玩家骰只返回 `pending`（本包推进**通常无玩家骰**）。
2. **图结算**：`backend/app/graph/game.py` 的 `play` 分支按 `kind` 调规则，把结果放进 resolution；`narrate` 只在出目之后。有 `pending` 时不进叙事。本包新 kind 无骰时：直接结算写回，固定句叙事即可。
3. **HTTP**：`backend/app/api/game.py` 的 `ActKind` Literal + `ActIn`；`backend/app/api/rules.py` 只转发规则模块。新增 kind 必须同步 `ActKind`、前端 `ACT_KINDS` / `ActPayload.kind`、`scripts/check_act_kind.py`。
4. **会话写回**：`backend/app/sessions/store.py` 的校验清洗（参考 `_encounter`）；`apply_engine_events` / 图写回只接受引擎已算出的字段。`PUT` **不能**抬生命、属性、技能、理智，也不能用手改把「当前行动者」改成作弊结果以外的任意结算——本包若允许 `PUT` 改 encounter 结构，须与现有 foes 清洗同风格，且**不**因此改调查员 HP。
5. **前端**：`frontend/src/pages/Game.tsx` + `frontend/src/api/client.ts`。跟现有「载入敌人 / 本轮行动顺序 / wait / reload」同一套 `postAct` / SSE 解析；遵守 `.cursor/rules/frontend-ui.mdc`（shadcn、暗色、克制动效）。
6. **自检**：新建 `backend/scripts/check_encounter_turn.py`（名字写死），风格对齐 `check_weapons_foes.py` / `check_foes_c.py` / `check_act_kind.py`：断言字段与推进，不启浏览器、不调外网模型。
7. **硬约束不变**：禁止 `Math.random`、LLM 编顺序或伤害；禁止本包顺手做 60°、完整武器表、自动装填、追逐、多敌 AI 自动选闪避/反击。

若某一步与现码冲突：**跟现码**，并在结果/注释写清；不要「重构一整层再实现 D」。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有（A–C）

| 能力 | 路径 / 行为 |
| --- | --- |
| 武器 11 件 + era / 故障 / reload / 霰弹档 | `weapons_data.py` / `weapons.py`；`kind=reload` |
| 敌人 cultist / ghoul / deep_one / ghast / byakhee | `foes_data.py` / `foes.py`；食尸鬼 `firearm_damage_half`；咬住 `bite_hold` / `escape_bite`；拜亚基 `blood_drain_hold` |
| 行动顺序纯函数 | `combat.turn_order`；`POST /api/rules/combat/order` |
| 跑团页 | 「装备武器」「载入敌人」「本轮行动顺序」；`combatant()` 已传 `impaling`/`armor`/`malfunction` |
| 会话 encounter | 仅 `{ foes, notes }`，刷新回填敌人表单；**不推进回合** |
| Act kind | 已收紧字面量（含 reload；**无** encounter_*） |
| 自检 | `check_weapons_foes.py`、`check_foes_c.py`、`check_combat_sanity.py`、`check_act_kind.py`、`check_maneuver.py` |

### 0.2 没有（本包要补）

- 会话里没有 `round` / `order` / `active_id`（或等价索引）
- 没有「开始遭遇 / 下一行动者 / 下一轮」的规则函数与跑团接线
- 「本轮行动顺序」按钮只临时展示，刷新即丢，且不标谁正在行动
- 死亡或倒地后不会从顺序里自动跳过（因为根本没有持久顺序）

### 0.3 规则口径（本包锁死）

#### A. 遭遇状态字段（扩展现有 `encounter`，不要另起顶层名）

在保留 `foes` + `notes` 的前提下增加（字段名可微调，但须写进 README / 自检）：

| 字段 | 含义 |
| --- | --- |
| `round` | 当前战斗轮，从 **1** 起 |
| `order` | 本轮行动 id 列表（字符串），由 `turn_order` 生成 |
| `active_index` | 当前行动者在 `order` 中的下标（0-based）；或用 `active_id` 二选一，**文档与自检写死一种** |
| `combatants`（推荐） | 参战快照列表：至少含调查员 + foes 的 id/dex/fight/firearm_ready/dead 等排序所需字段；也允许「调查员单独 + foes」在开始时拼进 `turn_order` 入参而不持久化完整列表——若选后者，每次推进须能重新拼出与开始时一致的 id |

清洗：扩展 `store._encounter`（或等价），未知字段丢弃或拒绝要有明确行为；`foes` 仍最多 8；**不要**经 encounter 改写调查员 `hp` 公式。

#### B. 开始遭遇

1. 纯函数（推荐名）`start_encounter(combatants: list[dict], *, notes: str = "") -> dict`：
   - 过滤已 `dead` 的不进入初始 order（与 `turn_order` 一致）
   - `round = 1`
   - `order = turn_order(combatants)`（**复用**现有函数，禁止重写一套敏捷公式）
   - `active_index = 0`（若 order 为空则明确报错或返回空遭遇）
2. 跑团接线（推荐，写死一种）：
   - **允许新 kind：`encounter_start`**：无玩家骰、不改 HP 结算公式；把结果写入会话 `encounter`；叙事固定句如「遭遇开始，第 1 轮，轮到 {id}」。
   - 或零新 kind：规则 API `POST /api/rules/combat/encounter/start` + 前端 `updateSession`——若选此路，须在自检与 README 写清，且仍要把状态持久化到 `encounter`。
3. 参战名单：至少「当前玩家侧人物 + 会话 foes（或页面对手）」；玩家 id 建议固定为会话调查员 id 或 `"investigator"` / 页面已有 id，**与 order 里用的 id 一致**。

#### C. 推进行动者 / 下一轮

1. 纯函数（推荐名）`advance_encounter(encounter: dict, combatants: list[dict] | None = None) -> dict`：
   - 若 `active_index + 1 < len(order)`：下标 +1
   - 否则：`round += 1`，用**当前存活** combatants **重新** `turn_order` 得到新 `order`，`active_index = 0`
   - 若当前 `order[active_index]` 对应人物已 `dead`（或 hp≤0 且标记 dead）：自动再推进，直到找到存活者或整轮无人可动（整轮无人则 round+1 重排；连续空轮须有明确终止或 `kp_note`，自检锁一种）
2. 接线：新 kind **`encounter_next`**（或与 start 共用 `kind=encounter` + `action=start|next`——若用单 kind，Act 字面量只加一个 `encounter`，用字段区分；**推荐两个 kind 更清晰**：`encounter_start` / `encounter_next`）。无玩家骰。
3. **不要**在推进时自动替敌人选闪避/反击或自动出手（多敌 AI 明确不做）。
4. **不要**在推进时改生命、扣弹、清咬住（咬住仍走现有 maneuver）；仅更新遭遇日程字段。

#### D. 与现有战斗的关系

1. 近战/射击/战技/弹幕/掩体/装弹 **公式不改**；玩家仍自己点行动。
2. UI 应高亮或文案标明「当前行动者：{id}」「第 N 轮」。
3. `kind=wait`（发作跳过）语义不变；本包不要把 wait 改成「跳过遭遇槽位」。若当前行动者是调查员且用户想跳过自己的遭遇行动，用 `encounter_next`（叙事可写「放弃本行动」），与发作 `wait` 分开。
4. 正整数 `bout_rounds` 仍拒绝攻击类 kind；不拦 `encounter_start` / `encounter_next`（与交谈类似：日程推进不是攻击）。

#### E. API / 前端

1. 若有直连预览：`POST /api/rules/combat/encounter/start` 与 `/next`（可选；跑团主路径仍建议走 `POST /api/game/act` 以便写会话与时间线）。
2. 跑团页：
   - 「开始遭遇」：收集玩家 + 已载入敌人（或 session.encounter.foes）→ `encounter_start`
   - 展示：轮次、顺序列表、当前行动者
   - 「下一行动者」→ `encounter_next`
   - 保留原「本轮行动顺序」按钮亦可（只读预览），但主路径以会话状态为准
3. 同步 `ActKind` / `ACT_KINDS` / `check_act_kind.py`。

---

## 1. 目标（最少可玩）

1. 开始遭遇后会话 `encounter` 含 `round=1`、非空 `order`、指向第一名行动者。
2. 连续「下一行动者」走完一轮后 `round` 变为 2，并重排存活者。
3. 已 dead 的 id 不会停在当前行动者上（自动跳过或重排，自检锁死）。
4. 不改近战/射击/减半/咬住/装弹公式；相关旧自检不回归。
5. 跑团页能开始遭遇、看见轮次与当前行动者、点下一行动者；`npm run build` 过。
6. AGENT/README：D 已落地；写明 60°、完整武器总表、自动装填、追逐、多敌 AI、完整图鉴仍未做。

---

## 2. 实现顺序

### A. 纯函数 + store 清洗

- `start_encounter` / `advance_encounter`（名字可微调）复用 `turn_order`。
- 扩展 `_encounter` 接受并清洗新字段；旧档只有 foes/notes 时，未开始遭遇则缺 round/order 视为「未开战」。
- 自检：固定三人 dex 排序；推进三次跨轮；dead 跳过。

### B. graph / API / Act kind

- `encounter_start` / `encounter_next`（或选定的单 kind）进 `ActKind` 与 `game.py` 分支；写回会话。
- 直连 rules 预览可选。
- `check_act_kind.py` 纳入新字面量。

### C. 前端

- 开始遭遇 / 下一行动者 / 展示轮次与顺序；遵守 `frontend-ui.mdc`。
- 刷新会话后能回填遭遇日程（不只 foes）。

### D. 文档

- AGENT/README 勾 D、保留未做边界；提示词路径：`docs/战斗遭遇深化D-Cursor提示词.md`。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/encounter.py`（推荐新建）或扩 `combat.py` | `start_encounter` / `advance_encounter` |
| `backend/app/sessions/store.py` | `_encounter` 清洗 round/order/active_* |
| `backend/app/graph/game.py` | 新 kind 分支与写回 |
| `backend/app/api/game.py` | `ActKind` / `ActIn` |
| `backend/app/api/rules.py` | 可选直连 start/next |
| `frontend/src/api/client.ts` | `ACT_KINDS`、encounter 类型 |
| `frontend/src/pages/Game.tsx` | 开始遭遇 / 下一行动者 / 展示 |
| `backend/scripts/check_encounter_turn.py` | **新建** |
| `backend/scripts/check_act_kind.py` | 新 kind |
| `AGENT.md` / `README.md` | D 已落地 + 边界 |

---

## 4. 明确不做

- **60° 弹幕几何**、完整表 XVII、自动装填、换弹夹多状态机
- **追逐**（keeper/07）、载具、脱离检定状态机
- **多敌 AI**：自动选闪避/反击/咬住、自动代打一整轮攻击
- 完整怪物图鉴、拜亚基每日回血、施法、花费幸运、日常消费记账
- 改武器数值、单发故障、装弹、食尸鬼减半、咬住公式、幕间与疗程
- 把 `wait`（发作）与遭遇推进混成一个 kind
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；顺序必须复用 `turn_order`，禁止前端自己排敏捷。
2. 推进与开始**无玩家骰**时不要假造 `pending_roll`；有检定的战斗行动仍走原 kind 的 pending。
3. 同步更新 `AGENT.md` 与 `README.md`。
4. 前端遵守 `.cursor/rules/frontend-ui.mdc`。
5. 本批只做本文件的遭遇回合状态机；不要顺手开 60° / 完整总表 / AI / 追逐。
6. 先模仿现有 `rules` / `graph` / `api` / `Game.tsx` / `check_*.py` 模式（见文首「给 Kimi」节）。

---

## 6. 验收标准（可勾选）

1. [ ] `start_encounter` 后 `round==1`，`order` 与 `turn_order` 一致，当前行动者是 order 首项。
2. [ ] 连续 `advance` 走完一轮后 `round==2`，并按存活者重排；自检锁死。
3. [ ] 标记 dead 的参战者不停留在当前行动者；旧档仅 foes/notes 不崩溃。
4. [ ] 跑团页可开始遭遇、显示轮次/顺序/当前行动者、点「下一行动者」写回会话；刷新可回填。
5. [ ] `check_encounter_turn.py` 退出码 0；`check_act_kind.py`、`check_weapons_foes.py`、`check_foes_c.py`、`check_combat_sanity.py` 不回归；`npm run build` 过。
6. [ ] AGENT/README 写清 D 已落地，并写明：60° 几何、完整武器总表、自动装填、追逐、多敌 AI、完整图鉴仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下用 `.venv\Scripts\python.exe scripts\check_encounter_turn.py`（并再跑上文旧自检）。
- 勿提交 `.env` 或密钥；勿把 `资料/` 大段正文粘进可分发代码。

做完后汇报：选用的 kind 名称、encounter 新字段名、是否提供直连 rules API、dead 跳过策略、自检摘要、页面上如何「载入食尸鬼 → 开始遭遇 → 打一枪 → 下一行动者」走完跨轮。
