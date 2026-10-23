# Cursor 提示词：弹幕多目标 UI（gap）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照真源：

- 规则与跑团接线**已落地**：`resolve_autofire` / `plan_autofire_barrages`；`POST /api/game/act` `kind=autofire`；自检 `scripts/check_autofire_barrage.py`、`check_autofire_game.py`
- 条文：`资料/rulebook-kb/keeper/06-combat.md`「换目标浪费弹药」——目标间距每米/码浪费 1 发，**不加惩罚、不改组弹数**
- 硬约束：`AGENT.md`——出目只走 `rules/*`；玩家骰须 `pending` / `pending_roll` 后点击；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`
- **本批不改**弹幕公式、弹匣写回、半自动、疗程、幕间

上一批（全自动弹幕跑团页）已验收。本批只消掉「跑团页仍只能打单个目标」。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有（直接复用）

| 能力 | 路径 / 行为 |
| --- | --- |
| 多目标规则 | `plan_autofire_barrages` / `resolve_autofire` 已接受 `targets[]`，每目标可带 `bullets`、`gap`、`half_hidden`；短点射强制单目标 |
| 浪费弹 | 相邻目标间距 `gap` 累加进 `wasted_ammo`，不进惩罚序列 |
| 跑团 act | `kind=autofire`：缺组出目只 `pending_roll`；`click` 一次一组；整轮无 pending 才写 `magazine_left` |
| 跑团页 | `shotMode` 含 `full_auto` / `short_burst`；**目前**只组装 `targets: [单行对方]`，有「本目标发数」、半遮掩、故障；**没有**目标列表与间距 UI |
| 自检先例 | `check_autofire_barrage.py` 已有三目标 gap 用例；`check_autofire_game.py` 覆盖会话弹匣 |

### 0.2 缺口（本批要补）

1. 跑团页全自动无法声明 **2+ 目标**，也无法填目标间 **gap**。
2. 结果区未必按目标/组别清楚展示浪费弹与各目标伤害（可增强，但以「能提交多目标且规则层结果正确」为硬门槛）。
3. 前端 `Kind` 联合类型仍偏旧（不含 `autofire` 等）——**本批不必做全面 ActKind 收紧**（另有提示词）；仅保证本批用到的类型不报错。

### 0.3 复用清单（禁止重写算法）

- `resolve_autofire`、`plan_autofire_barrages`、`note_spent_round`、`empty_magazine`
- 现有 `_settle_autofire` / `_click_autofire` / `_autofire_targets`
- 会话弹匣与 vitals 写回路径

---

## 1. 目标（最少可玩）

1. **全自动**模式下，跑团页可编辑目标列表（建议 1–3 个，上限可定 3 以免 UI 堆砌）：
   - 每行：显示名（或复用「对方」衍生）、声明发数 `bullets`、与上一目标间距 `gap`（米/码，整数 ≥0；**第一目标 gap 忽略或强制 0**）、可选半遮掩。
   - 提交 `kind=autofire`、`mode=full_auto`、`targets=[...]`；奖罚/难度/故障/弹匣仍走现有字段。
2. **短点射**仍只能单目标；UI 在短点射时隐藏或禁用多目标编辑，并提示「短点射只有一组」。
3. 结果区至少能看出：总耗弹、浪费弹、各组出目、各目标是否受伤；待掷仍按组点「掷骰」。
4. **不改**规则层命中/惩罚公式；后端 act 若已透传 `targets`，本批可零改或只做展示字段对齐。
5. 自检：扩展或新建轻量脚本（如 `check_autofire_multitarget_ui.py` **或**在 `check_autofire_game.py` 增一段），用 act 提交双目标+gap，断言 `wasted_ammo` 与弹匣扣减；旧单目标用例仍绿。
6. 文档：AGENT/README 写明「跑团全自动可多目标+gap」；勾选本小缝。

---

## 2. 实现顺序

### A. 前端（主战场）

- 在 `shotMode === 'full_auto'` 下增加目标列表编辑（克制：表格或简易增减行，勿花哨卡片堆）。
- `payloadFor`：由列表组装 `targets`，勿再写死单元素（单目标时列表长度为 1 即可，保持兼容）。
- 默认 gap：第一目标 0；后续默认可为 0，由用户填。
- 半遮掩：可每目标一勾，或保留全局勾选并写入每一行——二选一写进文档，行为一致即可。
- 视觉遵守 `frontend-ui.mdc`；`npm run build` 须过。

### B. 后端冒烟（仅必要时）

- 确认 `_autofire_targets` 不丢 `gap`/`bullets`；不要为 UI 另造字段名。
- 若 stub 叙事只提单目标，改一两句「多目标/浪费弹」即可，不编出目。

### C. 自检

至少：

1. act 双目标、`gap=3`，计划浪费 ≥3（与规则层一致）；整轮结束后弹匣正确。
2. 短点射带 2 目标应被拒绝（400 或规则 ValueError 映射），与 `plan_autofire_barrages` 一致。
3. 单目标旧路径仍绿；`check_autofire_barrage.py`、`check_autofire_game.py` 仍绿。

### D. 文档

- AGENT/README：本条已落地；changelog 一句；自检命令若有新脚本则入表。
- **不要**把寻找掩体、自救、消恐惧写成已做。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `frontend/src/pages/Game.tsx` | 多目标+gap UI 与 payload |
| `frontend/src/api/client.ts` | 如需收紧 `targets` 元素类型 |
| `backend/app/graph/game.py` | 仅必要时：叙事/透传核对 |
| `backend/scripts/check_autofire_game.py` 或新建脚本 | 多目标 act 冒烟 |
| `AGENT.md` / `README.md` | 已落地 |

---

## 4. 明确不做

- 不重写弹幕分组、半中/贯穿、故障、惩罚封顶
- 不做 60° 几何、武器表、自动装填、商店
- 不做寻找掩体接线、幕间自救、精神分析消症、ActKind 全面收紧（各有专文）
- 不让 LLM / 前端 `Math.random` 编出目
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与命中发数只走 `backend/app/rules/*`。
2. 每一组弹幕：无出目只 `pending`；`click` 或显式 `rolls` 后再结算。
3. `gap` 只浪费弹药，不加惩罚。
4. 弹匣字段名与半自动相同；待掷不扣弹。
5. 完成用户可见行为后必须更新 AGENT.md 与 README.md。
6. 本批只做本文件范围。

---

## 6. 验收标准（可勾选）

1. [ ] 跑团全自动可加第二目标并填间距 → 待掷按组点骰 → 结果含浪费弹，弹匣整轮后扣减。
2. [ ] 短点射不能提交多目标。
3. [ ] 相关自检退出 0；旧弹幕/弹匣脚本仍绿。
4. [ ] `npm run build` 通过。
5. [ ] AGENT/README 已写明多目标+gap，未误改其它待办。

---

## 7. 环境

- 后端 `127.0.0.1:8000`；前端 Vite `5173`。
- 自检在 `backend/` 下用 `.venv\Scripts\python.exe scripts\...`。
- 勿提交 `.env` 密钥。
- 视觉：`.cursor/rules/frontend-ui.mdc`。

做完后简短汇报：改动文件、是否改动后端、自检命令与结果、用户如何在跑团页打两目标验收。
