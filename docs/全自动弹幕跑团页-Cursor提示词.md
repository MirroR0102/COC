# Cursor 提示词：全自动弹幕接到跑团页

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照真源：

- 规则已落地：`backend/app/rules/combat.py` 的 `autofire_burst_capacity` / `plan_autofire_barrages` / `resolve_barrage_group` / `resolve_autofire`；直连 `POST /api/rules/combat/autofire`；自检 `scripts/check_autofire_barrage.py`、`check_autofire_difficulty.py`
- 弹匣会话模式（**必须复用，勿另起字段**）：半自动已落地的 `investigator.magazine`、`magazine_left` / `ammo_spent` vitals 写回、`note_spent_round` / `empty_magazine`、跑团页弹匣展示
- 硬约束：`AGENT.md`——出目只走 `rules/*`；玩家骰须 `pending` / `pending_roll` 后点击；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`
- 条文口径见 keeper/06-combat（全自动分组、短点射、换目标浪费弹、半中/极难全中、故障停火）；**本批不改规则算法**

上一批（幕间成长）已验收。本批只消掉「再估：全自动弹幕跑团页按钮」。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有（直接复用）

| 能力 | 路径 / 行为 |
| --- | --- |
| 弹幕规则 | `resolve_autofire`：`mode=full_auto\|short_burst`；`targets[]` 可带 `bullets` / `gap` / `half_hidden`；可选 `burst_size`（短点射 2\|3）、`bullets_per_target`、`magazine`、`malfunction`、`fault_kind`、`rolls`；缺出目时 `pending.kind` 为「弹幕」，含 `check_index` |
| 惩罚封顶 | 第 n 组 `accumulated_penalty = n-1`，再走 `cap_penalty_escalate_difficulty`（与半自动同一套） |
| 规则 API | `POST /api/rules/combat/autofire`（`AutofireIn`）；**不写会话** |
| 弹匣会话 | `investigator.magazine`；`api/game.py` 有会话时强制用会话弹匣覆盖请求体；`store._apply_vitals` 见 `magazine_left` 就写回；前端 `Game.tsx` 已从会话读弹匣、见 vitals 刷新 |
| 半自动范本 | `kind=semiauto`：`_click_semiauto` 一次只补下一发出目；`_semiauto_roll_events`；整轮无 pending 才扣弹；`PUT` 可改弹匣但不能抬生命 |

### 0.2 缺口（本批要补）

1. **KP / act 没有 `kind=autofire`**：`graph/game.py` 的 `_COMBAT_KINDS` 只有 melee/shot/maneuver/semiauto；`_settle` / `_fill_click` / stub 叙事都不认识弹幕。
2. **`ActIn` 缺弹幕字段**：没有 `mode` / `burst_size` / `targets` / `bullets_per_target` / `malfunction` / `fault_kind` 等（半自动用的是单 `target` + `shots`）。
3. **耗弹不写回会话**：`resolve_autofire` 的 `_autofire_body` 目前顶层有 `ammo_spent` / `wasted_ammo`，但**常常没有**可供 vitals 使用的顶层 `magazine_left`（`plan` 里可能有）。半自动靠结果自带或 `note_spent_round`；全自动经 act 时须对齐同一写回约定：**仅整轮无 pending 时写 `magazine_left`**；待掷不得先扣。
4. **跑团页**：`shotMode` 只有 `single | semiauto`，没有全自动 / 短点射入口；不能声明每目标发数、短点射 2/3、可选故障值。

### 0.3 复用清单（实现时点名调用，禁止重写算法）

- `resolve_autofire`、`plan_autofire_barrages`、`resolve_barrage_group`、`autofire_burst_capacity`
- `cap_penalty_escalate_difficulty`（点掷时算本组净骰）
- `note_spent_round`、`empty_magazine`（弹匣写回与空匣）
- 会话弹匣注入与 `_apply_vitals` 的 `magazine_left` 路径（半自动已通，autofire 只要 vitals 带上字段即可）
- 症状惩罚：半自动已走 `_apply_symptom_penalty`；autofire 须同样先并入 `penalty_dice` 再累计组惩罚

---

## 1. 目标（最少可玩）

1. **`POST /api/game/act` 支持 `kind=autofire`**
   - 请求：复用会话 `magazine`；`mode` 默认 `full_auto`；短点射时 `burst_size` 为 2 或 3；`targets` 至少能表达当前「对方」一人（可带 `bullets`、`gap`、`half_hidden`）；可选 `bullets_per_target`、`malfunction`、`fault_kind`、`rolls`、`difficulty`、奖罚骰、半遮掩。
   - 缺某一组出目 → 只返回 `pending_roll`（`kind` 弹幕 / `check_index`）+ `done`，**不叙事、不扣弹**。
   - `click=true`：**一次只补下一组**还缺的出目（对齐 `_click_semiauto`），已给出的 `rolls` 前缀保留；骰型按该组最终净奖励/净惩罚（含累计惩罚与症状惩罚）走现有 `roll_d100` / `roll_bonus_penalty`。
   - 整轮结算后：vitals 带伤害相关 people、`ammo_spent`、`wasted_ammo`、（若追踪弹匣）`magazine_left`；会话弹匣减少；故障停火时后续组不打。
2. **跑团页**
   - 射击方式增加：**全自动**、**短点射**（文案克制；可与「单发 / 手枪连射」并列）。
   - 全自动：可填「本目标声明发数」（默认可用技能十分之一提示，但数值仍由服务端 `capacity` 约束）；单目标先打通即可。若做多目标，须能填间距 `gap`（浪费弹不加惩罚）——多目标为加分，**单目标必须可用**。
   - 短点射：只能选 2 或 3 发，单一目标。
   - 显示当前弹匣；整轮结束后用 vitals 刷新；结果区能看出目、组别、命中/伤害、耗弹、剩余、故障/截断原因。
   - 临时疯狂正整数战斗轮：autofire 与 shot/semiauto 一样拒绝。
3. **自检** 新建 `backend/scripts/check_autofire_game.py`（名称可微调，文档写清）：覆盖 pending→click、弹匣写回、空匣、短点射、会话路径；**不要破坏**既有 `check_autofire_barrage.py` / `check_semiauto_ammo.py`。
4. **文档** AGENT/README：本条从「再估/进行中」勾成已落地；写明 `kind=autofire`、复用函数、弹匣写回；直连 `/api/rules/combat/autofire` 仍可不写会话（与现文案一致）。

---

## 2. 实现顺序

### A. graph + ActIn 接线（不改弹幕公式）

- `import resolve_autofire`（及需要的 `empty_magazine` / `note_spent_round`）。
- `_COMBAT_KINDS` 加入 `autofire`。
- `_prepare` 透传：`mode`、`burst_size`、`targets`、`bullets_per_target`、`malfunction`、`fault_kind`、`rolls`、`magazine` 等。
- `_settle`：`kind=autofire` → 组装 `attacker` + `targets`（若前端只传单个 `target`，可在 graph 内规范成单元素 `targets`，但不要静默丢 `bullets`/`gap`）→ `resolve_autofire(...)`。
- **弹匣**：
  - 会话整数 `magazine < 1` → `empty_magazine`（或与规则层截断语义一致的空轮结果），不瞎打。
  - 整轮 `pending is None` 且追踪弹匣时：保证结果带 `magazine_left`（优先小改 `_autofire_body` 在结算时写出；或在 graph 里对无 pending 结果调用 `note_spent_round(result, magazine, ammo_spent)`，**禁止** pending 时扣弹）。
  - `magazine is None` 的旧档：不出现 `magazine_left`，与半自动一致。
- `_fill_click`：实现 `_click_autofire`——按计划组数 / `check_index` 只追加下一枚玩家出目；累计惩罚用「下一组下标」。
- pending / 已结算的 roll 事件：带上 `check_index`、`bullets`、等级等，便于前端展示（可参考 `_semiauto_roll_events`）。
- `stub_narrator`：一两句克制转述（耗弹、截断、故障），不编造出目。
- 成长标记：若整轮至少一组命中且净奖励不大于 0，可与射击一样尝试标记「射击」（复用现有 `_attach_skill_mark` 口径；不要为弹幕另发明技能名逻辑）。

### B. 前端

- `shotMode` 扩展；提交 `kind: 'autofire'` 与 `mode` / `burst_size` / `targets`（或约定的单目标字段，与后端对齐）。
- 弹匣展示与 vitals 刷新路径复用现有 state。
- pending 文案识别「弹幕」与 `check_index`（第几组）。
- 视觉遵守 `frontend-ui.mdc`：深色克制，不要彩虹或花哨动效。
- `npm run build` 须过。

### C. 自检

`check_autofire_game.py` 至少覆盖：

1. 无出目 → 仅 `pending_roll`+`done`；GET 会话弹匣不变。
2. `click=true` 或显式 `rolls` 补齐后结算；`ammo_spent` / `magazine_left` 正确写回。
3. `magazine` 不足时截断或空匣；与 `plan_autofire_barrages` 语义一致。
4. `short_burst` + `burst_size` 2/3；多组 `full_auto` 时第 n 组累计惩罚为 n-1（可抽规则层已测过的数据，act 层抽一条冒烟即可）。
5. `bout_rounds>0` 拒绝 autofire。
6. 直连 `/api/rules/combat/autofire` 仍绿（调用现有脚本或最小冒烟）。

### D. 文档

- AGENT/README：勾选已落地；删掉「跑团页还没有按钮 / 耗弹不写回」表述；changelog 记一笔；自检命令表加上新脚本。
- 明确：**不改**疗程、幕间成长、半自动公式、登录/MySQL。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/graph/game.py` | `kind=autofire`、点掷、叙事、vitals 弹匣 |
| `backend/app/api/game.py` | `ActIn` 增补弹幕字段 |
| `backend/app/rules/combat.py` | **仅当需要**：结算结果顶层补齐 `magazine_left`（不改分组/命中公式） |
| `frontend/src/pages/Game.tsx` | 射击方式 + 参数 + 展示 |
| `frontend/src/api/client.ts` | 类型 |
| `backend/scripts/check_autofire_game.py` | **新建** |
| `AGENT.md` / `README.md` | 进行中 → 已落地 |

---

## 4. 明确不做

- **不重写**弹幕分组、半中/贯穿、浪费弹、故障 1D6 等规则表或算法（已有 `check_autofire_barrage.py`）
- **不改**不定性疯狂疗程、幕间成长、半自动连射公式
- 不做完整武器表、多弹匣管理、换匣动作、商店或经济
- 不让 LLM / 前端 `Math.random` 编出目或私改弹匣/生命
- 不改登录 / MySQL / Chroma
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与伤害、命中发数只走 `backend/app/rules/*`。
2. 每一组弹幕检定：无出目只 `pending`；点击或显式 `rolls` 后再结算；卡壳 1D6 由引擎掷。
3. 弹匣字段名与半自动相同：`magazine` / `magazine_left` / `ammo_spent`；旧档无字段不扣弹。
4. 惩罚封顶与症状惩罚先并入再累计，禁止前端自己「升难度」。
5. 完成用户可见行为后必须更新 AGENT.md 与 README.md。

---

## 6. 验收标准（可勾选）

1. [ ] 跑团页可选全自动或短点射 → 待掷点骰 → 结算后伤害与（若有）弹匣写回会话。
2. [ ] 待掷时弹匣不变；整轮结束后减少；`PUT` 仍可改弹匣、不能抬生命。
3. [ ] `backend/.venv/Scripts/python.exe scripts/check_autofire_game.py` 退出 0；`check_autofire_barrage.py` 与 `check_semiauto_ammo.py` 仍绿。
4. [ ] `npm run build` 通过。
5. [ ] AGENT/README 已勾「全自动弹幕跑团页」已落地，且未把疗程/幕间写成未做或误改。

---

## 7. 环境

- 后端 `app.main:app` @ 127.0.0.1:8000；前端 Vite @ 5173。
- 自检在 `backend/` 下跑；不要把 `.env` 密钥提交进库。
- 视觉：`.cursor/rules/frontend-ui.mdc`。

做完后简短汇报：改动文件、复用了哪些现有函数、自检命令与结果、文档是否已改、用户如何在跑团页点一次全自动验收。
