# Cursor 提示词：幕间成长（AGENT「战利品」）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 AGENT.md 与 README.md。

**命名对齐：** AGENT.md / README.md 里未勾的「**再估：战利品**」对本批而言 = **COC7 经验奖励 / 调查员幕间成长（Development Phase）的技能成长检定**，不是 DnD 式掉落物或商店。完成后把该条目勾成已落地，并写清「战利品 = 幕间成长」。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- 资料/rulebook-kb/keeper/05-game-system.md **§5.11 经验奖励：幕间成长**（勾成长标记、检定、+1D10、擦标记、神话/信用永不标记、90%+ 理智奖励）
- 资料/rulebook-kb/keeper/16-appendices.md「调查员幕间成长」摘要；词条「成长标记 (Tick)」「调查员幕间成长」
- 相关（本批**只读不实现**）：同章「幕间成长中的其他活动」、幸运花费不得标记（05 后文）、学习训练 4 个月（investigator/09）
- 硬约束：AGENT.md——出目与数值只走 ackend/app/rules/*；玩家骰须 pending / pending_roll 后点击；完成须同步 AGENT + README；前端跟 .cursor/rules/frontend-ui.mdc

上一批（不定性疯狂疗程）已验收。本批专门消掉「再估：战利品」。再下一批才是：全自动弹幕接到跑团页。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 百分骰与技能检定 | ackend/app/rules/dice.py → skill_check / 
oll_d100 / 
et_dice；出目由调用方或点掷填入 |
| 技能底值与名称 | ackend/app/rules/skills.py（含 MYTHOS、CREDIT 常量） |
| 跑团技能/战斗 | graph/game.py：kind 含 skill / melee / maneuver / shot / semiauto / first_aid / medicine / sanity / insight / treatment / wait / talk |
| 会话调查员 | sessions/store.py：skills 为列表（建卡常见 {name,label,total}）；**禁止**客户端 PATCH 直接改 skills/stats/san 等（_reject_sheet_edits）；引擎事件经 _apply_vitals 写回 hp/san/疗程字段等 |
| 信用评级 | 仅建卡与职业范围校验；**没有**幕间经济回顾 |
| 前端跑团 | rontend/src/pages/Game.tsx：技能值手填或从会话摘要带入；**无**成长标记展示、**无**幕间成长按钮 |

### 0.2 没有（本批要补）

- **没有任何**「成长标记 / Tick」「技能成长检定」「幕间成长」纯函数或 API。
- 成功使用技能后**不会**自动勾标记；会话**无** skill_marks（或等价字段）。
- _apply_vitals **不会**写回技能总值或标记。
- 跑团页**无**幕间成长入口；**无** scripts/check_development.py（名称可微调，须在文档写清）。

### 0.3 规则口径（本批锁死；摘自 keeper/05 §5.11 + 附录）

**A. 成长标记（游玩中）**

1. 调查员**成功**使用某技能后，在该技能旁勾选成长标记（无论本场景成功几次，**每个技能最多一个标记**）。
2. **使用了奖励骰则不能获得标记**（口径：结算时 
et_dice 的 **net > 0** 即净奖励 → 不标记；净 0 或净惩罚仍可标记）。
3. **对抗检定**：双方都可能「某种程度成功」，但**只有胜者**获得其使用技能的标记。
4. **克苏鲁神话**与**信用评级**：**永远**不获得成长标记（角色卡无对应方框）。
5. 条文另写：花费幸运改出目则不获标记——仓库**尚无**幸运花费玩法；本批在纯函数里预留 used_luck: bool = False，为真则不标记，**不要**借机实现整套幸运系统。

**B. 幕间成长（模组/章节间歇，由玩家或 KP 主动发起）**

1. 取出所有带标记的技能；**每个标记只做一次**成长检定。
2. 对每个技能：玩家骰 **1D100**。
   - 若出目 **高于当前技能值**，**或** 出目 **> 95**：技能改善 → 引擎骰 **1D10**，**立即**加到当前技能值（**允许超过 100%**；与建卡上限 99 不同）。
   - 若出目 **≤ 当前技能值**：无成长。
3. 全部检定结束后：**擦去所有成长标记**。
4. **90% 自信奖励**：某技能在**本次**加值之后 ≥ 90，且加值**之前** < 90 → 引擎骰 **2D6** 加到当前理智（不超过常识上限时：san 不得超 99 或会话已有上限字段——若无单独上限则 min(san+gain, 99)，并在原因里写清）。已是 90+ 且本次仍加值：**本批不重复**发 2D6（避免每个幕间刷理智）。
5. 不改善、检定失败：**无其他惩罚**。

**C. 本批不做的「幕间其他活动」（条文有、产品不做）**

自救回 SAN、信用评级/经济回顾、习惯恐惧 −1、改背景/关键连接、4 个月训练自动标记、阅读神话书标记、幸运回复检定——一律**不做**；可在结果里留 kp_note 字符串提示「条文还有其他幕间活动，未实现」。

---

## 1. 目标（最少可玩）

1. **规则纯函数**（新建如 ackend/app/rules/development.py，名称可微调）：
   - eligible_for_mark(skill_label, *, success, net_bonus, opposed_won, used_luck=False) -> bool
   - dd_mark(marks: list[str], skill_label) -> list[str]（去重；神话/信用直接拒绝或 no-op + reason）
   - 
esolve_improvement_check(skill_value, roll) -> dict（是否成长；不掷 1D10）
   - pply_skill_gain(skill_value, gain_1d10) -> dict
   - 
esolve_development_phase(entries, rolls, rng/queue) -> dict：entries 为 {label, value, marked}；玩家出目列表与标记技能对齐；引擎用 queue/rng 掷每个成功项的 1D10 与可能的 2D6 SAN；返回新技能值、擦除后的 marks、san_delta、逐项明细、骰池消耗。
2. **游玩中自动标记**：graph/game.py 在 skill / melee（胜者侧技能）/ shot / first_aid / medicine 等**非奖励净骰**的成功结算后，在 resolution / vitals 带上 skill_mark（或 marks_add），由 store 写入会话。无法从行动可靠解析技能名时：允许请求体传 skill_label；缺省则本动不标记并在 reason 说明（不要猜错技能）。
3. **会话写回**：investigator.skill_marks: list[str]；成长后更新对应 skills[].total（按 label/name 匹配）。扩展 _investigator / _apply_vitals，**仍禁止**客户端直接 PATCH 改技能点。
4. **跑团入口**：kind=development（或等价）——无出目时 pending 列出待检技能与当前值；click=true 由引擎为每项掷玩家 d100（或接受 
olls: int[]）；再结算加值与擦标记。前端 Game.tsx：展示当前标记列表 +「幕间成长」按钮；流程走完后刷新技能值/理智；视觉遵守 rontend-ui.mdc。
5. **直连规则 API**：如 POST /api/rules/development（及可选 POST /api/rules/development/mark 仅测资格）；不改登录/MySQL。
6. **自检** ackend/scripts/check_development.py + AGENT/README 勾选同步。

---

## 2. 实现顺序

### A. 纯函数 + 自检骨架

- 新建 development.py；用例对齐哈维例子（条文）：潜行 20 出 08 → 不涨；图书馆 55 出 68 → +1D10（queue 钉死 3）→ 58。
- 塞西尔例：剑 85 出 97 → +8 → 93，且触发 2D6 SAN（queue 钉死）。
- 断言：神话/信用不可标记；net>0 不可标记；对抗非胜者不可标记；>95 即使技能≥96 也可成长；成长后可 >100；结束后 marks 空。

### B. 会话 + graph/API 接线

- store 读写 skill_marks；vitals 应用 skills_patch / san。
- 成功行动自动 marks_add（见上）。
- kind=development 两阶段 pending → 结算；pi/rules.py + pi/game.py 透传字段。

### C. 前端

- 标记列表（只读）+ 幕间成长；pending 时点掷；结果区显示每项出目/是否+1D10/新总值/是否+SAN。
- 不要彩虹渐变；文案克制（「幕间成长」「成长标记」即可）。

### D. 文档

- AGENT/README：去掉「再估：战利品」未勾状态 → **已落地 · 幕间成长（原「战利品」）**；写清口径、字段、kind、API、自检命令；**明确不做**掉落/商店/经济/自救等。
- 待办里下一批仍写：全自动弹幕跑团页按钮（若尚在未接）。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| ackend/app/rules/development.py | **新建** 标记资格 + 成长检定 + 幕间结算 |
| ackend/app/graph/game.py | 成功行动打标；kind=development |
| ackend/app/api/rules.py / game.py | 路由与请求体 |
| ackend/app/sessions/store.py | skill_marks + 技能总值写回 |
| rontend/src/pages/Game.tsx / pi/client.ts | UI 与类型 |
| ackend/scripts/check_development.py | **新建** |
| AGENT.md / README.md | 「战利品」→ 幕间成长已落地 |

---

## 4. 明确不做

- **物品掉落 / 背包 / 战利品箱 / 商店 / 交易 / 完整经济与信用评级幕间回顾**
- 自救回 SAN、习惯恐惧、改背景与关键连接、训练四月、幸运花费与幸运回复整套
- 全自动弹幕跑团按钮与弹匣写回（**下一批**）
- 改登录 / MySQL / Chroma；让 LLM 编出目或改技能点/理智
- 建卡阶段放开技能 >99（幕间成长允许 >100，建卡仍 99）
- git push（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 ackend/app/rules/*（本批归于 development / dice 族）。
2. 玩家侧成长检定 d100：无出目只 pending，点击或显式 
olls 后再结算；**1D10 / 2D6 由引擎掷**。
3. 奖励净骰成功不打标；神话与信用永不打标。
4. KP / 叙事不得编造出目或私改 skills / san。
5. 完成用户可见行为后必须更新 AGENT.md 与 README.md。

---

## 6. 验收标准（可勾选）

1. [ ] 纯函数与 §5.11 / 附录一致（含哈维、塞西尔例子；>95 分支；擦标记；神话/信用；净奖励不标记）。
2. [ ] 跑团成功技能（无净奖励）后会话出现对应 skill_marks；幕间成长后技能总值与理智按结果写回，标记清空。
3. [ ] 跑团页可走完「看标记 → 幕间成长 → 点掷 → 看每项结果」；
pm run build 通过。
4. [ ] ackend/.venv/Scripts/python.exe scripts/check_development.py 退出 0；相关旧自检仍绿。
5. [ ] AGENT/README 已说明「战利品 = 幕间成长」并勾选已落地；未把掉落/经济写成已做。

---

## 7. 环境

- 后端 pp.main:app @ 127.0.0.1:8000；前端 Vite @ 5173。
- 自检在 ackend/ 下跑；不要把 .env 密钥提交进库。
- 视觉：.cursor/rules/frontend-ui.mdc。

做完后简短汇报：改动文件、自检命令与结果、文档是否已改、用户如何点一次幕间成长验收。
