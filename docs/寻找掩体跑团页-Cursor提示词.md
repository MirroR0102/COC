# Cursor 提示词：寻找掩体接到跑团页

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照真源：

- 规则已落地：`backend/app/rules/combat.py` → `resolve_seek_cover`；直连 `POST /api/rules/combat/seek-cover`；自检在 `scripts/check_combat_sanity.py`
- 条文：`资料/rulebook-kb/keeper/06-combat.md`「寻找掩体」——闪避检定；成功才让射击者承受惩罚；**无论成败**失去下一次攻击（多攻则失去全部攻击机会）；不改生命
- 半遮掩：`resolve_shot` / 弹幕的 `half_hidden`（已有）
- 硬约束：骰只走 `rules/*`；点骰 `await_roll`；同步 AGENT+README；`.cursor/rules/frontend-ui.mdc`
- **本批不改**掩体规则算法、材质护甲、弹幕公式

上一批（弹幕多目标 UI）建议先验收。本批消掉「规则有、跑团页没有」的寻找掩体。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 纯函数 | `resolve_seek_cover(actor, roll=None, ..., attacks_per_round=1, already_attacked_this_round=False)`：缺出目 `pending.kind` 为「寻找掩体」；成功 → `cover_penalty_on_shooter=True`；恒有 `lose_next_attack` / `attacks_lost` |
| 规则 API | `SeekCoverIn` + `POST /api/rules/combat/seek-cover` |
| 射击半遮掩 | 跑团射击/弹幕已有 `half_hidden` 勾选 |
| 发作拦战斗 | `_COMBAT_KINDS` 含 melee/shot/maneuver/semiauto/autofire；正整数 `bout_rounds` 拒绝 |

### 0.2 缺口

1. `graph/game.py` **没有** `kind=seek_cover`（或等价名）；`ActIn` / 前端无入口。
2. 会话**不**持久化「已找到掩体 / 下次射击应带半遮掩」；成败后「失去攻击机会」也无会话标记（可最小：只靠 resolution 文案 + 前端勾半遮掩）。
3. 无 `scripts/check_seek_cover_game.py`（名称可微调）。

### 0.3 规则口径（锁死）

1. 检定技能 = 闪避（`actor.dodge`）。
2. 成功 → `cover_penalty_on_shooter=True`（下一次对己方射击可由调用方传 `half_hidden` 或 +1 惩罚）。
3. 失败 → 无射击者惩罚标记，但仍失去攻击机会。
4. `attacks_per_round>1` → `lose_all_attacks` / `attacks_lost=attacks_per_round`。
5. **不改 HP**；不做材质护甲、不做延迟狙杀。

---

## 1. 目标（最少可玩）

1. **`POST /api/game/act` 支持 `kind=seek_cover`**（命名用下划线，与 `first_aid` 一致）：
   - 入参：`actor`（或复用调查员闪避字段）、`roll`、`click`、`attacks_per_round`、`already_attacked_this_round`、奖罚若规则层未接则本批可不加（函数签名当前无 bonus/penalty——**不要擅自改签名除非自检与文档同步**）。
   - 缺出目 → 只 `pending_roll` + `done`，不叙事。
   - `click=true` → 引擎掷玩家闪避 d100（普通百分骰，与急救等一致）。
   - 结算 vitals/resolution 带上 `cover_penalty_on_shooter`、`lose_next_attack`、`attacks_lost` 等；**生命不变**。
2. **跑团页**：行动里增加「寻找掩体」（可与跳过本轮并列）；可填每轮攻击次数（默认 1）；结果显示成败与失去攻击；成功时**建议自动勾上**「目标半遮掩」或给出克制提示，方便下一枪。
3. 正整数 `bout_rounds`：寻找掩体是否算「主动战斗动作」——口径：**与射击同样拒绝**（找掩体是战斗轮动作）。写入自检。
4. 自检新建脚本；`check_combat_sanity.py` 旧掩体断言仍绿。
5. AGENT/README：勾选「寻找掩体跑团页」；API 表补充 `kind=seek_cover`。

---

## 2. 实现顺序

### A. graph + ActIn

- `import resolve_seek_cover`。
- `_settle` / `_fill_click` / stub 叙事 /（如需）`_COMBAT_KINDS` 或单独拦截 bout。
- `ActIn` 增加 `attacks_per_round`、`already_attacked_this_round`（若尚未有）。

### B. 前端

- `Kind` / `KINDS` / `ActPayload` 加入 `seek_cover`。
- 提交 actor 用当前调查员闪避；pending 文案识别「寻找掩体」。
- 遵守 `frontend-ui.mdc`；`npm run build`。

### C. 自检 `check_seek_cover_game.py`

1. 无出目 → pending；会话 HP 不变。
2. click 成功 → `cover_penalty_on_shooter` true；失败亦 `lose_next_attack`。
3. `attacks_per_round=2` → `attacks_lost=2`。
4. `bout_rounds>0` → 400。
5. 直连 `/api/rules/combat/seek-cover` 仍可用（冒烟或复用旧测）。

### D. 文档

- AGENT/README 已落地；changelog；自检表加命令。
- 明确：半遮掩仍由下一次射击传入；本批可不强制会话字段 `cover_ready`（若做了要在文档写清并由 vitals 写回）。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/graph/game.py` | `kind=seek_cover` |
| `backend/app/api/game.py` | `ActIn` 字段 |
| `frontend/src/pages/Game.tsx` | 入口与展示 |
| `frontend/src/api/client.ts` | 类型 |
| `backend/scripts/check_seek_cover_game.py` | **新建** |
| `AGENT.md` / `README.md` | 已落地 |

---

## 4. 明确不做

- 不改 `resolve_seek_cover` 的成功/失败语义与生命不变保证
- 不做掩体材质、弹道穿透表、延迟行动
- 不做弹幕多目标、自救、消恐惧、ActKind 全面收紧（各有专文）
- 不让模型编闪避出目
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 出目与数值只走 `backend/app/rules/*`。
2. 无出目只 `pending`；`click=true` 后再结算。
3. 寻找掩体不改生命。
4. 完成可见行为后同步 AGENT + README。
5. 前端跟 `frontend-ui.mdc`。
6. 本批只做本文件范围。

---

## 6. 验收标准（可勾选）

1. [ ] 跑团可选寻找掩体 → 待掷 → 点骰；成功提示可半遮掩；生命不变。
2. [ ] 失败仍失去下次攻击；多攻失去全部机会。
3. [ ] 正整数战斗轮拒绝。
4. [ ] 新自检退出 0；`check_combat_sanity.py` 仍绿；`npm run build` 过。
5. [ ] AGENT/README 已更新。

---

## 7. 环境

- 后端 8000 / 前端 5173；自检在 `backend/`。
- 勿提交密钥。

做完后简短汇报：改动文件、复用函数、自检结果、页面如何点一次验收。
