# Cursor 提示词：跑团页战技下拉补全 + 临时疯狂跳过战斗行动

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C** 顺序实现；每完成一项跑对应自检/构建，全部通过后再同步 AGENT.md 与 README.md。

对照：

- 规则真源：资料/rulebook-kb/keeper/06-combat.md 第 6.3 战技；keeper/05 / 理智章关于临时疯狂发作（bout）期间行动受限的叙述（本批只做「战斗类行动不可主动发起」，不做不定性疯狂疗程）。
- 硬约束：AGENT.md「硬约束」——出目与数值只走 ackend/app/rules/*；玩家骰须 pending 后点击；会话写回不得由 LLM 编造数值。

本批**以前端接线 + KP/会话最小强制**为主。规则引擎里战技 E1–E4 已实现，**不要重做** 
esolve_maneuver / 坠落 / 吸取公式。

---

## 0. 现状（只读结论，禁止臆造）

### 0.1 规则与 API（已有，本批复用）

- ackend/app/rules/combat.py：_EFFECTS 已含 缴械/击倒/抱摔/拖拽/持续劣势/撞落/推出窗外；吸取属性 走 pply_drain；_UNSUPPORTED 已为空。
- POST /api/rules/combat/maneuver 的 ManeuverIn **已有**可选字段：
  - disadvantage_mode（默认 penalty_on_target）
  - all_feet / all_surface
  - drain_characteristic / drain_formula / drain_permanent / opposed_pow / ttacker_pow_roll / defender_pow_roll
- 
esolve_insanity_insight 已返回 out_rounds（表Ⅶ 时为 1D10；表Ⅷ 症状路径可为 None）。**目前没有**「bout 中禁止战斗行动」的强制逻辑。
- 会话默认只可靠写回生命/理智等既有字段；AGENT.md「未接」写明：持续劣势、撞落、吸取属性**不会**自动记到下一轮。

### 0.2 前端跑团页（缺口）

rontend/src/pages/Game.tsx：

- kind 含 maneuver；效果下拉**仅** 缴械/击倒/抱摔/拖拽（己方 effect 与对方 defenderEffect 两处相同）。
- uildPayload 在 maneuver 时只传 ttacker/defender/response/effect/defender_effect/bonus_dice/penalty_dice，**未传** disadvantage_mode / 坠落 / 吸取字段。
- 生命展示只提 prone/disarmed/restrained/moved，**未展示** disadvantaged/knocked_off/through_window 及吸取结果摘要。
- **没有**读取或展示 out_rounds；也没有在 bout 中禁用近战/射击/战技提交。

### 0.3 上一批边界

docs/规则补全-剩余战技-Cursor提示词.md 明确「前端大改不做」。**本批就是专门做跑团页接线 + bout 跳过。**

本批**不做**：恐惧/躁狂自动惩罚骰、半自动整轮/弹匣、stage 改名、不定性疯狂疗程、掩体护甲自动扣血。

---

## 1. 目标

### A. 战技下拉与可选字段

1. 己方效果、对方战技效果两个 <select> 增加选项（顺序建议）：
   - 原有：缴械、击倒、抱摔、拖拽
   - 新增：持续劣势、撞落、推出窗外、吸取属性
2. 按所选效果显示最少必要控件（未选中时不要占一堆空字段）：
   - **持续劣势**：disadvantage_mode 二选一（文案清晰）：目标承受 1 惩罚 / 盟友对该目标 1 奖励；默认 penalty_on_target。
   - **撞落 / 推出窗外**：可选 all_feet（非负整数）、all_surface（至少提供 淤泥/草地/水泥；可允许留空=只改状态不扣血）。
   - **吸取属性**：drain_characteristic（STR/CON/POW/DEX/APP）、drain_formula（文本，如 1D10）、drain_permanent（默认 true）、可选 opposed_pow 开关。POW 对抗出目仍走现有 pending/点击流程，**禁止**前端自骰。
3. uildPayload（及任何组装 ActPayload 处）把上述字段透传给 POST /api/game/act；缺省与旧行为兼容（不选新效果时 payload 与现在一致）。
4. 若 KP graph/game.py 的 kind=maneuver 分支尚未把这些可选字段传入 
esolve_maneuver，做**最小透传**；已透传则不要改结算语义。
5. 掷骰结果/生命卡片：展示新状态位与吸取摘要（有则显示，无则静默）。不要发明新 SSE 事件名；沿用 
oll / itals / 现有 maneuver 嵌套字段。

### B. 临时疯狂发作：强制跳过战斗行动

口径（锁死）：

1. 当行动主体（调查员）处于**临时疯狂发作**且剩余 out_rounds > 0 时：
   - **禁止主动发起** melee / shot / maneuver（以及若存在的同级「攻击/战技」入口）。
   - **仍允许**：	alk、skill（非战斗）、sanity、insight、irst_aid、medicine（急救/医学是否允许保持与规则书一致——本批允许，因非攻击）。
2. 拦截位置（两层都要，避免只藏按钮）：
   - **前端**：bout 中禁用上述 kind 的提交按钮，并给一句短说明（如「临时疯狂发作中，本轮无法主动攻击或使用战技」）。
   - **后端**：
un_turn / _settle 在结算前若检测到 bout 中且 kind 为战斗类，返回明确错误或结构化拒绝（**不要**假装 pending 出目）；不得由 LLM 叙事代替拒绝。
3. out_rounds 来源与递减：
   - insight（智力检定进临时疯狂）成功路径已产出 out_rounds：须写入会话人物/状态（字段名与现有 session schema 对齐；若尚无字段则新增并在 AGENT 写明）。
   - 每完成一轮「可行动的战斗时间」或你在自检中定义的明确触发（建议：每次成功结算完一次非 pending 的 melee|shot|maneuver 尝试被拒绝不扣；**主动跳过/等待**或 KP 推进回合时递减 1）——选定一种简单、可测的递减规则，写进代码注释与自检，**禁止**静默永不递减。
   - 表Ⅷ 等 out_rounds is None 的路径：不启用本强制跳过（只靠症状文案）；不要误伤。
4. **禁止**：自动替玩家改选 talk；自动清算恐惧/躁狂惩罚（下一批）；把不定性疯狂疗程混进本批。

### C. 会话最小记状态（战技结果）

1. 战技成功且 pplied 后，把目标（及必要时攻击方）上的状态位写回会话人物，至少包括：disarmed/prone/restrained/moved/disadvantaged/knocked_off/through_window，以及吸取导致的属性变化（若结果里已有）。
2. 缺省仍兼容旧存档：无新字段视为 false/缺席。
3. **不要**做跨场景的长期「疗程」系统；只保证同一会话后续行动能读到这些位（例如后续近战可读 disadvantaged 提示——本批不强制自动改 penalty_dice，但状态必须能读到；自动加惩罚骰属下一批恐惧/躁狂或后续增强）。

---

## 2. 文件清单（预计会改）

| 路径 | 改动 |
| --- | --- |
| rontend/src/pages/Game.tsx | 下拉选项、条件字段、payload、bout 禁用与文案、状态展示 |
| rontend/src/api/client.ts（若类型需要） | ActPayload 补可选字段类型 |
| ackend/app/graph/game.py | maneuver 可选字段透传；bout 战斗拒绝；bout 递减钩子（若放这里最干净） |
| ackend/app/api/game.py 或 sessions 相关 | 会话读写新状态 / out_rounds |
| ackend/scripts/check_*.py | 新增或扩展自检（见下） |
| AGENT.md / README.md | 同步本批已接、更新「未接」 |
| docs/ 本文件 | 已存在则保持与实现一致 |

可新建例如 ackend/scripts/check_bout_skip.py 与扩展 check_maneuver.py 的 API/图路径用例；不要删既有绿测。

---

## 3. 明确不做

- 恐惧/躁狂自动给战斗加惩罚骰
- 半自动「每发一惩罚」整轮接口、手枪连射 UI、弹匣自动扣除
- GET /api/health 的 stage 从 skeleton 改名
- 不定性疯狂疗程、表ⅧⅨⅩ 扩展（已有则勿改语义）
- 重写 
esolve_maneuver / 坠落表 / 吸取公式
- 登录、MySQL、Chroma、建卡顾问
- git push（除非用户另说「推送」）

---

## 4. 验收标准（可勾选）

1. [ ] 跑团页战技效果可选：持续劣势、撞落、推出窗外、吸取属性；对方战技下拉同步。
2. [ ] 选持续劣势出现 mode；选撞落/推出窗外可填高度与材质；选吸取出现属性与公式；不选则 payload 无多余必填。
3. [ ] POST /api/rules/combat/maneuver 与 POST /api/game/act（maneuver）对新效果 pplied=True（在提供吸取必填参数时）；缺出目仍 pending_roll，点掷骰后结算。
4. [ ] 人物 out_rounds > 0 时：前端无法提交 melee/shot/maneuver；后端直接拒绝同 kind（有明确错误信息）。
5. [ ] out_rounds is None（非发作轮次路径）不误拦。
6. [ ] 战技状态与 out_rounds 写入会话后，重新加载会话仍可读。
7. [ ] 相关自检脚本退出码 0；前端 
pm run build 通过。
8. [ ] AGENT.md「当前状态」写明本批已接；「未接」去掉已完成的下拉与 bout 跳过表述；README.md API/UI 摘要同步。

---

## 5. 环境

- 后端：ackend/.venv，入口 pp.main:app，端口 8000。
- 前端：rontend/，Vite 5173。
- 不要把本机临时 .env 密钥写入仓库。

做完后在对话里用简短清单汇报：改了哪些文件、自检命令与结果、文档是否已改。
