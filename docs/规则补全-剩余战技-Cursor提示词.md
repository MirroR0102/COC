# Cursor 提示词：规则补全 · 剩余战技（撞落 / 推出窗外 / 吸取属性 / 持续劣势）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **E1 → E2 → E3 → E4** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

对照规则真源：

- `资料/rulebook-kb/keeper/06-combat.md` 第 **6.3 战技**（成功目标列表：缴械、持续性劣势、脱离压制、撞落悬崖 / 推出窗户 / 推倒；条件合适时守秘人可让目标受伤）
- 同章 **表Ⅲ：其他类型的伤害**（坠落：每 10 英尺按落点材质取 1D3 / 1D6 / 1D10 等）
- `资料/rulebook-kb/keeper/14-monsters-gods.md`「怪物与战技」摘要及个别条目的吸取示例（仅作参数化参考，**不要**把整章怪物表写死进引擎）

数值结算只走 `backend/app/rules/`。本批**只写/改规则与自检与文档**，不改业务无关模块。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 战斗 `backend/app/rules/combat.py`（以仓库当前代码为准）

已有：

- `_EFFECTS = {"缴械": "disarmed", "击倒": "prone", "抱摔": "restrained", "拖拽": "moved"}`
- `_UNSUPPORTED = ["撞落", "推出窗外", "吸取属性", "持续伤害"]`  
  （注意：AGENT / 再估清单已改称 **持续劣势**；代码里仍挂旧名 **持续伤害**。本批实现时以规则书为准做**持续劣势状态**，并清理旧名。）
- `maneuver_dice_budget` / `resolve_maneuver(...)`：体格惩罚、成功等级比较与近战相同；寡不敌众可选字段已接；成功默认**不另造伤害**。
- `_apply_effect(target, effect, reason)`：只认 `_EFFECTS`；未实现名返回 `applied=False`，理由「该战技效果尚未实现，对抗结果仍然有效」；`maneuver_result.unsupported` 仍列出整份 `_UNSUPPORTED`。
- `apply_damage` / `roll_formula` / `draw` / `queue`：伤害与掷骰基础设施已有。
- `resolve_melee` / `resolve_shot` / `resolve_seek_cover` / `outnumbered_bonus`：**本批不要改行为**（除非为战技效果透传可选字段且缺省完全兼容）。

### 0.2 API `backend/app/api/rules.py`

- `ManeuverIn`：`attacker/defender/response/effect/defender_effect` + 奖罚 + 寡不敌众字段 + `seed/queue`。  
  **尚无**坠落高度/材质、吸取属性名与公式、持续劣势方向等可选字段。

### 0.3 自检 `backend/scripts/check_maneuver.py`

- 已覆盖：体格预算、缴械/击倒/抱摔/拖拽、反击伤害、战技对战技、API、KP pending、寡不敌众。
- **明确断言** `effect="撞落"` 时 `applied is False` 且名在 `unsupported` 中——本批实现后须**改掉**该断言，改为成功应用与（可选）坠落伤害用例。

### 0.4 规则书要点（实现口径，勿扩写）

**6.3 成功可达成的目标（与本批相关）：**

1. **持续性的劣势**：让目标在接下来的行动中承受 **1 枚惩罚骰**，**或**让所有盟友对该目标的行动获得 **1 枚奖励骰**（二选一，按场面）。可以是物理压制，也可以是被推倒——引擎用状态位表达即可，**不要**做成「每轮自动扣 HP」。
2. **撞落悬崖 / 推出窗户 / 推倒在地**：推倒已有「击倒」；撞落与推出窗外是带环境后果的位移。条件合适时守秘人可裁定受伤（例：从二楼掉下）。
3. **表Ⅲ 坠落**：按落点与「每 10 英尺」查表——淤泥等地 1D3、草地等 1D6、水泥等 1D10（见 06 表Ⅲ）。引擎提供公式查找 + 可选结算；**高度与材质由调用方传入**，不要猜场景。

**14 章吸取（参数化参考，非硬编码怪物）：**

- 常见模式：战技抓住后，**每轮**按公式扣属性（如 STR `1D10+5`）或 HP；有的要先 POW 对抗（如星之彩）。
- 本批做**通用吸取**：调用方给出属性键与骰式；可选对抗检定。**不要**实现完整怪物 AI、多触手调度或整表条目。

### 0.5 上一批「明确不做」中与本批的关系

上一份 `docs/规则补全-战技掩体疯狂-Cursor提示词.md` 把「撞落 / 推出窗外 / 吸取属性 / 持续劣势」列为不做。  
**本批就是专门做这四项。** 其余不做项（全自动弹幕、表ⅧⅨⅩ、登录/库等）仍然不做。

---

## 1. 目标（本批验收范围）

按顺序实现 E1–E4。缺省行为必须与现有四效果一致：不传新可选字段时，旧调用结果不变。

### E1. 持续劣势（替换旧名「持续伤害」）

1. 规则书含义是**状态型劣势**，不是持续掉血。
2. 在 `_EFFECTS` 增加效果名 **`持续劣势`**（建议状态键 `disadvantaged=True`，或同等清晰英文键；文档与 AGENT 用中文效果名）。
3. 成功应用后，结果里写明劣势方向（调用方二选一，缺省须有文档约定，建议缺省为「目标承受 1 惩罚」）：
   - `disadvantage_mode="penalty_on_target"` → 标记目标后续行动应加 1 惩罚骰（引擎只**记账**，不自动改别人的下次 `resolve_*`，除非你做只读 helper 供调用方读取）；
   - `disadvantage_mode="bonus_vs_target"` → 标记盟友对该目标应加 1 奖励骰（同样只记账）。
4. 从 `_UNSUPPORTED` **移除** `"持续伤害"`；若有人仍传 `"持续伤害"`：要么映射为 `"持续劣势"` 并在 `reason` 注明旧名，要么明确 `ValueError`——二选一写进代码注释与自检，禁止静默当未实现。
5. **禁止**：每轮自动扣 HP、自动跳过行动、与「抱摔 / 击倒」强行合并成同一状态（可并存，但语义分开）。

### E2. 撞落

1. 效果名 **`撞落`** 加入 `_EFFECTS`（建议状态键如 `fallen` 或复用/叠加 `moved` + 专用标记 `knocked_off=True`；选定后全文一致）。
2. 战技对抗成功 → `applied=True`，标记状态；**默认仍不造伤害**（与缴械等一致）。
3. 可选坠落结算（调用方显式传入才扣血）：
   - 例如 `fall_feet: int | None = None`、`fall_surface: str | None = None`（材质名与表Ⅲ范例对齐：`淤泥` / `草地` / `水泥` 等；也可接受英文别名但须在文档写清）。
   - 提供纯函数 helper，例如 `fall_damage_formula(feet: int, surface: str) -> str`：按「每满 10 英尺」一段查表，多段则合成骰式（如 25 英尺水泥 → 两段 1D10 → 约定为 `2D10` 或分两次 `apply_damage`，**选定一种并在自检锁死**）。
   - 传入有效坠落参数且战技成功时：用现有 `roll_formula` + `apply_damage` 打在**被撞落的一方**；伤害骰走 `queue`/`rng`，与现有伤害一致。
4. 从 `_UNSUPPORTED` 移除 `"撞落"`。
5. 缺高度/材质 → 只改状态，`damage==0`。

### E3. 推出窗外

1. 效果名 **`推出窗外`**：与撞落同属「环境位移 + 可选坠落伤害」。
2. 实现上优先**复用** E2 的坠落 helper 与可选参数，避免两套表Ⅲ。
3. 状态标记与撞落可共用 `knocked_off`，或用 `through_window=True` 区分叙事；`maneuver_result.effect` 仍返回调用方传入的原名。
4. 从 `_UNSUPPORTED` 移除 `"推出窗外"`。
5. 同样：无坠落参数则只改状态不扣血。

### E4. 吸取属性

1. 效果名 **`吸取属性`** 加入可应用列表；从 `_UNSUPPORTED` 移除。
2. 通用参数（名称可微调，但自检与 API 与文档一致），例如：
   - `drain_characteristic: str`（`STR`/`CON`/`POW`/`DEX`/`APP`；是否允许 `HP`/`SAN` 须在实现时二选一——**建议本批只允许五维属性**，HP 继续走普通伤害/`apply_damage`，避免和啮咬吸血条目缠在一起）
   - `drain_formula: str`（如 `1D10`、`1D10+5`，走现有公式解析）
   - `drain_permanent: bool = True`（14 章多数吸取写明不可恢复；记在结果里即可，不强制做长期恢复系统）
   - 可选：`opposed_pow: bool = False`——为真时先做双方 POW 对抗（缺出目仍 `pending`）；仅当吸取方胜才扣属性（对齐星之彩一类；人类互吸可不传）。
3. 成功路径：引擎掷 `drain_formula` → 从目标人物字典扣减对应属性（键名与项目现有人物字段一致，如小写 `str`/`con` 或大写——**先读现有 person 字典约定，禁止混用**）→ 结果暴露 `drained`、`drain_roll`、剩余值。
4. 属性降到 0 的后续（死亡、昏迷等）：若现有引擎对 STR/CON 归零无统一规则，本批只扣到不低于 0，并在 `reason`/字段注明「归零后果交调用方」；**不要** silently 发明新死亡表。
5. **不要**：写死黑山羊幼崽/星之彩/钻地魔虫整段条目；不要做「每轮自动挂机吸取」循环——调用方每轮再调一次 `resolve_maneuver` 或你提供的 `apply_drain(...)` 小函数即可。

### API 与 KP

- `ManeuverIn`（及 handler）透传 E1–E4 所需可选字段；缺省与旧客户端兼容。
- `POST /api/rules/combat/maneuver`：新效果成功时 `maneuver_result.applied=True`，`unsupported` 列表不再包含已实现名。
- `game`/`run_turn` 的 `kind=maneuver`：若已透传 `effect`，确保新字段从 payload 进 `resolve_maneuver`；缺出目仍只 `pending_roll`，不叙事。
- 前端大改**不做**；若 KP 图为凑齐字段只需最小透传，可做。

---

## 2. 文件清单（预计会改）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/combat.py` | `_EFFECTS` / `_UNSUPPORTED`；`_apply_effect` 或专用分支；坠落 helper；吸取结算；`resolve_maneuver` 可选参数 |
| `backend/app/api/rules.py` | `ManeuverIn` + handler 透传 |
| `backend/app/graph/game.py`（仅当 payload 未透传时） | maneuver 分支最小透传 |
| `backend/scripts/check_maneuver.py` | 改掉「撞落未实现」断言；新增 E1–E4 用例 |
| `AGENT.md` + `README.md` | **强制**同步（见第 6 节） |

可选：若坠落/吸取逻辑变长，可拆 `backend/app/rules/maneuver_effects.py` 并由 `combat.py` 导入——保持「数值只在 rules」硬约束即可。

---

## 3. 明确不做（写进实现，禁止顺手做）

- 全自动弹幕拆分（每轮子弹数=技能/10、目标分配）
- 表Ⅷ / Ⅸ / Ⅹ、不定性疯狂疗程、恐惧/躁狂 D100 全表
- 用户登录、MySQL、Chroma、健康检查 `stage` 升级
- 建卡大模型顾问、前端大改 / 大重构
- 战利品规则、追逃专章完整实现
- 把「持续劣势」做成每轮掉血或 DOT（除非某条**明确**要求——6.3 本条不要求）
- 把 14 章所有怪物战技条目逐条硬编码
- 会话/回合自动记账持续劣势或坠落（调用方传入即可）
- 材质护甲、窗户玻璃单独伤害表（表Ⅲ坠落足够；玻璃单列不做）
- **改硬约束原句**：出目只在 rules；缺出目 pending；目标前 KP 图不掷玩家骰

---

## 4. 验收标准（勾选）

### E1 持续劣势

- [ ] `effect="持续劣势"` 成功 → `applied=True`，目标带劣势状态位；`damage==0`
- [ ] `_UNSUPPORTED` 不再含 `持续伤害` / 已实现的持续劣势名
- [ ] 旧名 `持续伤害` 有明确映射或报错（有自检）
- [ ] **没有**每轮自动扣 HP 的逻辑

### E2 / E3 撞落与推出窗外

- [ ] 无坠落参数：成功只改状态，`damage==0`，HP 不变
- [ ] 有 `fall_feet` + `fall_surface`：成功后按表Ⅲ公式扣血；固定 `queue` 可复现
- [ ] `fall_damage_formula`（或同等 helper）对 10/20 英尺 × 淤泥/草地/水泥 与书一致
- [ ] 两者都从 `_UNSUPPORTED` 移除；`check_maneuver` 旧「撞落未实现」断言已删除并换成正向用例

### E4 吸取属性

- [ ] 成功：按公式扣指定属性；结果含扣除量；HP 默认不被本效果当属性吸（若你允许 HP，须有单独自检与文档）
- [ ] 缺出目 pending；`queue` 可锁吸取骰
- [ ] 可选 POW 对抗：失败不扣属性
- [ ] 不引入怪物表依赖

### 回归

```powershell
cd C:\Users\LENOVO\Desktop\AI-Projects\COC\backend
.\.venv\Scripts\python.exe scripts\check_maneuver.py
.\.venv\Scripts\python.exe scripts\check_rules_core.py
.\.venv\Scripts\python.exe scripts\check_bonus_penalty.py
.\.venv\Scripts\python.exe scripts\check_autofire_difficulty.py
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
.\.venv\Scripts\python.exe scripts\check_kp.py
```

`check_maneuver.py` 必须覆盖：持续劣势成功、撞落无伤害、撞落带坠落伤害、推出窗外复用坠落、吸取属性、（可选）POW 对抗失败不吸、API 至少一条新效果。

---

## 5. 硬约束提醒（违反=回滚）

1. 出目与数值结算**只在** `backend/app/rules/`（及其拆出的 rules 子模块），禁止 LLM/前端/`Math.random`/图节点造 HP、属性扣除、坠落骰、吸取骰。
2. 战技缺玩家出目 → 只返回 `pending` / `pending_roll`；目标前 KP 图不替玩家掷。
3. 战技成功默认不另造伤害；坠落/吸取仅在调用方显式要求（或效果本质就是吸取）时由引擎掷公式。
4. 成功等级比较规则不变；体格差 ≥3 仍无法发动。
5. 每完成可合并的一批，**同时**更新 `AGENT.md` 与 `README.md`。
6. 用户未要求不要 `git push` / 改 git config / `--force`。

---

## 6. 做完后同步文档（强制）

同时改 `AGENT.md` 与 `README.md`，口径一致：

- **当前状态 / 已落地**：写明四效果已实现——持续劣势（状态，非 DOT）、撞落、推出窗外（可选表Ⅲ坠落）、吸取属性（参数化公式）。
- **未接 / 再估**：去掉这四项；保留全自动弹幕、表ⅧⅨⅩ、登录/MySQL/Chroma、不定性疯狂疗程等。
- **硬约束**：若曾写「撞落等未做」，删掉或改成已做说明。
- **主要 API**：`ManeuverIn` 新增可选字段表（劣势方向、fall_feet/surface、drain_* 等）。
- **自检**：`check_maneuver.py` 通过条件更新（不再要求撞落 unsupported）。
- **`_UNSUPPORTED`**：文档与代码列表一致；旧称「持续伤害」如何处理写清。

---

## 7. 实施顺序与收尾

1. 只读本提示词 + 当前 `combat.py` / `check_maneuver.py` / `keeper/06` 6.3 与表Ⅲ + `keeper/14`「怪物与战技」摘要，确认命名再改代码。
2. **E1 → E2 → E3 → E4**，每步能跑自检相关断言。
3. 全绿后同步两份文档。
4. 向用户汇报：改了哪些文件、自检命令与结果、确认未越界（弹幕/表ⅧⅨⅩ/登录库/前端大改/硬约束）。

成功标准：E1–E4 均可勾选；边界清楚；`check_maneuver.py` 与回归脚本全绿；`AGENT.md`+`README.md` 已同步。
