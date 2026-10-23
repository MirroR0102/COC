# Cursor 提示词：半自动连射整轮 + 弹匣会话扣除

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照：

- `资料/rulebook-kb/keeper/06-combat.md`：半自动射击（多次单发射击）与手枪连射相同——**每次射击分别检定，并且承受一个惩罚骰**（第二发起累计；与现有 `accumulated_penalty` + 第三枚升难度规则对齐）。
- 硬约束：`AGENT.md`——出目只走 `rules/*`；缺出目只 `pending_roll`，玩家点击后再结算；禁止 LLM/前端自骰。

上一批恐惧/躁狂惩罚已验收。本批消掉「未接」中的：**半自动「每发一个惩罚」没有单独的整轮接口，手枪连射界面也没有。弹匣不自动从会话扣除。**

---

## 0. 现状（禁止臆造）

### 0.1 规则引擎已有

- `resolve_shot(..., accumulated_penalty=0, ...)`：把连射累计惩罚与半遮掩等合并后再 `cap_penalty_escalate_difficulty`。
- `resolve_autofire` / `plan_autofire_barrages`：**全自动/短点射**；文档已写明半自动「每发一个惩罚」**不在** autofire 里循环，应逐发 `resolve_shot`。弹匣在 autofire 计划里只算本轮耗弹，**不写回会话**。
- KP `graph/game.py`：有 `kind=shot`，**无** `autofire` / `semiauto` 整轮节点；跑团页射击 UI 只有单发难度等，无连发发数、无弹匣显示。

### 0.2 本批要补的缺口

1. **整轮半自动接口**：一次声明本轮打几发（及目标），按发次自动设 `accumulated_penalty = 发序-1`（第 1 发 0，第 2 发 1，…），逐发走 `resolve_shot`（或等价封装），不要让调用方手填每一发的累计惩罚。
2. **跑团页手枪连射 UI**：可选发数、看清每发惩罚/难度升档提示；提交走新 kind 或明确 API。
3. **弹匣写回会话**：射击/半自动/全自动（若本批接到 act）结算后，按实际 `ammo_spent`（或成功打出的发数口径，自检锁死）扣减会话人物/武器上的弹药字段，并写回；弹药不足时截断后续射击并在结果里说明。

---

## 1. 目标

### A. 规则：`resolve_semiauto`（名称可微调）

建议签名概念：

- 输入：`attacker`、`target`（本批默认**单一目标**；多目标若做，须按规则书手枪连射口径写清，推荐本批单目标）、`shots: int`（≥1）、每发可选 `rolls: list[int|None]`、共享 `difficulty/bonus_dice/penalty_dice/half_hidden/seed/queue`、可选 `magazine: int|None`。
- 行为：
  1. 若给了 `magazine`，本轮可打发数 `min(shots, magazine)`；截断须在结果里 `truncated`/`ammo_spent`/`magazine_left` 说清。
  2. 对第 i 发（0-based）调用 `resolve_shot(..., accumulated_penalty=i, roll=rolls[i] if provided)`。
  3. **缺任一一发出目**：整轮停在 pending（推荐 pending 标明 `shot_index` / 已结算前缀结果），**不得**用 RNG 填玩家骰；与硬约束一致。也可设计为「每发一次 act 续跑」，但必须有明确会话或 pending 状态机，自检覆盖。
  4. 故障：若本批不接表XVII故障，明确不做；不要假装卡壳。
- **不要**改 `resolve_shot` 在 `accumulated_penalty=0` 时的旧行为。
- 可选薄封装 `POST /api/rules/combat/semiauto`。

### B. KP / 会话

- `kind=semiauto`（或文档统一名）进入 `run_turn`：透传字段；pending/出目/vitals/narration 与现有 SSE 事件兼容（可在 roll/vitals 数据里带 `shot_index`、`ammo_spent`）。
- 会话人物增加或复用弹药字段（建议 `ammo` 或 `magazine` 整数，与 AGENT 用词一致；旧存档缺省视为「不扣弹」或 `null`=不追踪，自检锁死一种）。
- 结算成功路径（无 pending）后：`magazine_left` 写回会话；`PUT` 仍不能靠写会话抬生命/属性（弹药可否手工改写：允许下调或 KP 装填，禁止用 PUT 刷高生命的既有规则不变）。
- 全自动 `resolve_autofire`：若已从 act 暴露，本批至少让其 `ammo_spent` 也能写回同一弹药字段；若 act 尚未接 autofire，可只做 semiauto+shot 单发扣弹，并在 AGENT 注明 autofire 写回仍未接。

### C. 跑团页

- 射击模式：单发 | 半自动连射（文案可用「手枪连射/半自动」）。
- 半自动：发数步进器（合理上限，如 1–3 或武器声明；无武器表时用通用上限并在 hint 说明）。
- 显示：第 2 发起带惩罚、第 3 发可能升难度（复用现有封顶文案，勿手算矛盾）。
- 显示当前弹匣（会话有值时）；提交后刷新。
- 缺骰仍出现「掷骰」按钮；禁止前端 Math.random。

### D. 自检与文档

新建 `backend/scripts/check_semiauto_ammo.py`（名可微调）：

1. 3 发半自动：第 1/2/3 发 `accumulated_penalty` 分别为 0/1/2（或结果中等价字段）。
2. 缺第 2 发出目 → pending，不结算后续。
3. `magazine=2` 声明 3 发 → 只打 2 发，耗弹 2，`magazine_left=0`。
4. 经 `POST /api/game/act` + 会话：打完后 GET 会话弹药减少。
5. 单发 `shot` 若启用扣弹，弹药 -1；`magazine is null` 不追踪时行为与旧版兼容。

更新 `AGENT.md` / `README.md`：写入已接；「未接」去掉半自动整轮与弹匣两句。

---

## 2. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/combat.py` | `resolve_semiauto`（及必要辅助） |
| `backend/app/api/rules.py` | 可选 semiauto 路由 |
| `backend/app/graph/game.py` | `kind=semiauto`；扣弹写回钩子 |
| `backend/app/api/game.py` / sessions | 弹药字段读写 |
| `frontend/src/pages/Game.tsx` | 连射 UI、弹匣 |
| `frontend/src/api/client.ts` | 类型 |
| `backend/scripts/check_semiauto_ammo.py` | 新建 |
| `AGENT.md` / `README.md` | 同步 |

---

## 3. 明确不做

- 完整武器表 XVII、故障卡壳表、换弹动作时间轴
- 不定性疯狂疗程、`stage` 改名（下一批）
- 改全自动弹幕分组算法语义（只可接写回弹药）
- `git push`（除非用户说推送）

---

## 4. 验收标准

1. [ ] 半自动整轮按发累计惩罚；缺骰 pending。
2. [ ] 跑团页能选半自动发数并完成点骰流程。
3. [ ] 会话弹匣在结算后自动减少；不足则截断。
4. [ ] 自检退出 0；`npm run build` 通过。
5. [ ] AGENT/README「未接」已更新。

---

## 5. 环境

后端 `app.main:app` @8000；前端 Vite @5173。勿提交 `.env` 密钥。

做完后简短汇报：改动文件、自检命令与结果、文档是否已改。
