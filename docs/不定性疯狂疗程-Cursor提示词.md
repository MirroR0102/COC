# Cursor 提示词：不定性疯狂疗程

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/08-sanity.md`「不定性疯狂」「8.4 疯狂的治疗与恢复 / 从不定性疯狂恢复」
- `资料/rulebook-kb/keeper/16-appendices.md`「从疯狂中恢复」摘要表（私人/家庭护理、收容机构）
- `资料/rulebook-kb/keeper/04-skills.md`「精神分析」：可作每月治疗的可选检定入口；**单独精神分析不加速**不定性疗程本身
- 硬约束：`AGENT.md`——出目与数值只走 `backend/app/rules/*`；玩家骰须 `pending` / `pending_roll` 后点击；完成须同步 AGENT + README

上一批（恐惧/躁狂惩罚骰、半自动弹匣、前端 shadcn）已验收。本批专门消掉「再估 / 未接」里的：**不定性疯狂疗程**。

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 理智损失与门槛 | `backend/app/rules/sanity.py` → `resolve_sanity(...)`：返回 `temporary_gate`、`permanent`、`indefinite`、`lost_today`。一日内损失 ≥ `fifth_value(day_start)` 且 `san > 0` → `indefinite=True`（需调用方传入 `day_start` / `lost_today`） |
| 临时疯狂智力检定 | 同文件 `resolve_insanity_insight`；表Ⅶ/Ⅷ、`bout_rounds`、症状、`needs_phobia_roll` / `needs_mania_roll` |
| 表ⅨⅩ | `resolve_phobia_roll` / `resolve_mania_roll` + `sanity_tables.py`；**本批禁止重做表** |
| 恐惧/躁狂惩罚 | `symptom_penalty.py`；依赖会话 `underlying_insanity`、`phobias`/`manias`、触发勾选 |
| 会话潜在疯狂标记 | `investigator.underlying_insanity`（`store.set_underlying_insanity` / `PUT`）；跑团页勾选文案已写「只作标记，不是疗程」 |
| 跑团理智/智力 | `POST /api/game/act` `kind=sanity` / `insight`；前端 `Game.tsx` 有当前理智、损失公式、展开表勾选、发作轮提示 |
| API 直连 | `POST /api/rules/sanity`、`/sanity/insight`、`/sanity/phobia`、`/sanity/mania` |
| 自检先例 | `scripts/check_combat_sanity.py`（含 `indefinite` 断言）、`check_sanity_tables.py`、`check_symptom_penalty.py`、`check_bout_skip.py` |

### 0.2 没有（本批要补）

- **没有任何**「私人护理 / 收容机构」每月疗程结算函数或 API。
- 会话**不**持久化 `day_start` / `lost_today`；`indefinite=True` **不会**自动把 `underlying_insanity` 写成 true（目前靠前端勾选或 `PUT`）。
- `kind` 列表**没有**疗程行动；跑团页**没有**「进行本月疗程」入口。
- **没有** `scripts/check_indefinite_treatment.py`。

### 0.3 规则口径（本批锁死；摘自附录 + 08-sanity）

**触发（已有判定，接线补齐）：**

- 一日内理智损失达到**当日起始理智**的五分之一 → 不定性疯狂（`resolve_sanity` 的 `indefinite`）。
- 陷入后进入**潜在疯狂**状态，直到疗程治愈；对应会话布尔 **`underlying_insanity=true`**（与已有惩罚骰语义对齐，不要另造第二套「潜在」开关名，除非文档写清别名并全局替换）。

**每月疗程（最少可行产品）：** 未再受进一步精神创伤的前提下，每月可选一种护理并结算一次。

**私人/家庭护理（每月 1D100，引擎掷）：**

| 出目 | 结果 |
| --- | --- |
| 01–95 | 成功：回复 **1D3** 理智；随后做一次**理智检定**（玩家出目 / `click=true`）；成功 → **脱离**不定性/潜在疯狂；失败 → 理智已加，但本月未治愈，下月可再试 |
| 96–00 | 失败：拒绝治疗，损失 **1D6** 理智；并标记「下月无进展」（见字段） |

**收容机构（每月 1D100，引擎掷；默认成功阈 50，允许请求传入 `asylum_threshold` 且限制在 5–95）：**

| 出目 | 结果 |
| --- | --- |
| 01–threshold | 成功：同私人护理的「+1D3 + 理智检定是否脱离」 |
| threshold+1–95 | 无疗效（不加不减） |
| 96–00 | 同私人护理失败：−1D6，下月无进展 |

**可选替代（附录「或小于精神分析技能」）：** 若请求提供治疗方 `psychoanalysis` 技能值，可用**精神分析技能检定**代替上表百分骰判定「本月是否进入成功分支」（大失败按技能规则：病人 −1D6 且本段治疗关系结束——本批至少实现：大失败 → −1D6 且 `treatment_blocked_next=true`；成功 → 走「+1D3 + 随后理智检定」；普通失败 → 无疗效）。**精神分析本身不单独缩短「需要几个月」的叙事**；本批用「每月点一次疗程」表达时间推进，不模拟完整精神病院。

**明确不做的规则枝：** 强制收容诉讼、爬墙逃跑、幕间成长自动痊愈（可在结果里留 `kp_may_clear_at_downtime` 布尔提示，但**不要**自动清标记）、习惯恐惧累计、用精神分析单独消恐惧症/躁狂症（表ⅨⅩ条目保留，消症另批）。

---

## 1. 目标（用户可见）

1. 理智检定在传入/会话已有「日起始理智 + 今日已损」时，一旦 `indefinite=True`，会话 **`underlying_insanity` 自动为 true**（前端勾选仍可手动，但不再是唯一入口）。
2. 跑团页在潜在疯狂下可选 **护理类型**（私人护理 / 收容机构），点 **「进行本月疗程」**：
   - 若上月失败导致「下月无进展」→ 本月直接拒绝或空转并说明原因（自检锁死）；
   - 否则引擎掷疗程百分骰（或精神分析技能路径）；
   - 成功分支的 **+1D3** 由引擎掷；**随后脱离用的理智检定**必须走玩家 `await_roll` / `click=true`（缺出目只 `pending`）；
   - 治愈成功 → `underlying_insanity=false`，清理疗程临时字段；恐惧/躁狂列表**不**自动清空。
3. 数值变化写回会话体征（`san`）与标记；`PUT` 仍**不能**手抬理智。
4. 视觉沿用 `.cursor/rules/frontend-ui.mdc` 克苏鲁暗色：克制控件，不另起皮肤、不堆彩虹卡片。

---

## 2. 建议实现顺序

### A. 规则层（纯函数，先自检）

在 `backend/app/rules/sanity.py`（或新建 `insanity_treatment.py` 再由 sanity 导出，二选一写进 AGENT）新增例如：

```text
resolve_indefinite_treatment_month(
  *,
  care: "private" | "asylum",
  current_san: int,
  maximum_san: int = 99,
  treatment_roll: int | None = None,   # 疗程 d100；None 且非 click 路径则由引擎掷
  asylum_threshold: int = 50,          # 仅 asylum；夹紧 5–95
  psychoanalysis: int | None = None, # 若给出则走技能检定替代百分表
  psychoanalysis_roll: int | None = None,
  blocked_this_month: bool = False,
  rng=..., queue=...,
) -> dict
```

返回至少（字段名可微调，自检与 AGENT 锁死）：

- `pending`：若精神分析替代且缺玩家出目 → `{kind, value}`；疗程 d100 / 损失骰 / 回复骰由引擎掷，**不要** pending 引擎骰
- `care`、`treatment_roll`、`branch`: `success` | `none` | `harm`
- `san_gain` / `san_loss` / `san`（结算后理智）
- `needs_recovery_san_check`: bool（成功分支为 true）
- `recovered`: 仅在调用方完成理智检定后另函数写入，或本函数分两步：
  - **推荐两步**：本函数只负责「月检 + 加减理智」；另提供 `resolve_indefinite_recovery_check(current_san, roll, ...)` → `recovered: bool`（成功则脱离）
- `blocked_next_month`: bool（harm 分支为 true）
- 禁止 LLM；禁止前端 `Math.random`

另补小 helper（若尚无）：`should_mark_underlying(indefinite: bool) -> bool` 或在会话写回处直接：`if result.get("indefinite"): underlying=True`。

### B. 会话写回与 API / KP 图

会话 `investigator` 建议字段（缺省兼容旧档）：

| 字段 | 含义 |
| --- | --- |
| `underlying_insanity` | 已有；不定性未愈时为 true |
| `san_day_start` | 可选；本日起始理智，供 `day_start` 缺省 |
| `san_lost_today` | 可选；本日已损，与 `resolve_sanity` 的 `lost_today` 对齐写回 |
| `treatment_blocked_next` | 上月 harm 后，下一次疗程跳过实质结算 |
| `treatment_care` | 最近一次护理类型（展示用，可空） |

- `apply_engine_events`：理智结果若 `indefinite` → 置 `underlying_insanity=True`；写回 `san`、`san_lost_today`；疗程结果写回理智与上述标记；**治愈**时 `underlying_insanity=False` 且清 `treatment_blocked_next`。
- `POST /api/rules/sanity/treatment`（名称可微调）：直连规则，便于自检。
- `POST /api/game/act` 增加 `kind`：建议 `treatment`（或 `insanity_treatment`）。流程：
  1. 月检（引擎骰或精神分析 pending→click）；
  2. 若 `needs_recovery_san_check`，再进入理智检定 pending（可用同一 turn 的二次 pending，或约定前端再提交 `kind=sanity` 且带 `recovery_from_treatment=true`——**二选一，自检与 AGENT 写死一种**；推荐：**同 kind 内两阶段**，第一阶段完成后事件带 `needs_recovery_san_check`，前端再点掷骰提交 `roll`/`click` 完成脱离检定）。
- 透传：`care`、`asylum_threshold`、`psychoanalysis`、会话覆盖的 blocked / san。
- LangGraph：`kind=treatment` 走规则节点；叙事仅复述已结算字段；默认固定句即可。

### C. 前端（`frontend/src/pages/Game.tsx` + `api/client.ts`）

- 潜在疯狂为 true 时显示疗程区：护理类型下拉、可选「精神分析技能值」、收容阈值（默认 50）、按钮「进行本月疗程」。
- 若 `treatment_blocked_next`：按钮禁用或点击后只显示「本月无进展」，并在一次成功空转后由规则/写回清除阻挡（口径：阻挡消费掉一个月 → `treatment_blocked_next=false`，自检锁死）。
- 沿用现有 SSE：展示 `san`、分支说明、是否待掷脱离检定；点「掷骰」完成玩家骰。
- 文案克制；改掉「只作标记，不是疗程」为如实描述（仍可手动勾选，但注明理智检定触发不定性时会自动打开）。
- **不改**登录页、大厅皮肤体系；遵守 `frontend-ui.mdc`。

### D. 自检与文档

新建 `backend/scripts/check_indefinite_treatment.py`，至少覆盖：

1. 私人护理 queue 出 01–95 → `branch=success`，`san` +1D3（queue 固定回复骰），`needs_recovery_san_check=True`。
2. 脱离检定成功 → `recovered` / 会话 `underlying_insanity is False`。
3. 脱离检定失败 → 仍潜在疯狂，理智保持加值后数值。
4. 私人护理 96–00 → −1D6，`treatment_blocked_next=True`；下一月被挡后清除阻挡且无加减。
5. 收容 01–50 / 51–95 / 96–00 三分支；自定义 `asylum_threshold=30` 时边界正确。
6. `resolve_sanity(..., day_start=50, lost_today=6)` 且损失使 `indefinite=True` 时，带 `session_id` 的 act 写回后 `underlying_insanity is True`。
7. 缺玩家脱离出目 → 只有 `pending`，不提前清标记。
8. 回归：`check_combat_sanity.py`、`check_symptom_penalty.py`、`check_bout_skip.py` 仍退出 0；前端 `npm run build` 通过。

文档：把 AGENT「未接 / 再估」里本项改为已落地摘要；README「当前待办」同步。**在提示词已写、实现未完前不要勾成已完成。**

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/sanity.py` 和/或新建 `insanity_treatment.py` | 疗程 + 脱离检定纯函数 |
| `backend/app/graph/game.py` | `kind=treatment` 结算与两阶段 pending |
| `backend/app/api/rules.py` | `POST .../sanity/treatment` |
| `backend/app/api/game.py` | 请求体字段透传 |
| `backend/app/sessions/store.py` | 写回 underlying / day 计数 / blocked |
| `frontend/src/pages/Game.tsx` | 疗程 UI |
| `frontend/src/api/client.ts` | 类型 |
| `backend/scripts/check_indefinite_treatment.py` | 新建 |
| `AGENT.md` / `README.md` | 状态同步 |

---

## 4. 明确不做

- 战利品、全自动弹幕跑团按钮、习惯恐惧、幻觉/现实认知整套
- 强制收容法庭、越狱、整本精神病院经营模拟、幕间成长自动痊愈写回
- 重做表ⅦⅧⅨⅩ；改登录 / MySQL / Chroma；让 LLM 编骰点或加减理智
- 用疗程顺手「治好」恐惧症/躁狂症条目
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`（本批疗程函数归于 sanity 规则族）。
2. 玩家侧理智脱离检定、以及精神分析替代路径的技能出目：无出目只 `pending`，点击后再结算。
3. 疗程百分骰、1D3 回复、1D6 伤害由**引擎**掷。
4. KP / 叙事不得编造出目或改 `san`。
5. 完成用户可见行为后必须更新 `AGENT.md` 与 `README.md`。

---

## 6. 验收标准（可勾选）

1. [ ] 规则纯函数与附录/08-sanity 表一致（私人 01–95/96–00；收容三档；阈值可调 5–95）。
2. [ ] `indefinite` 写回后会话为潜在疯狂；治愈后清除；恐惧/躁狂列表仍在。
3. [ ] 跑团页可走完「选护理 → 月检 →（成功则）点掷脱离理智」；blocked 月行为正确。
4. [ ] `backend/.venv/Scripts/python.exe scripts/check_indefinite_treatment.py` 退出 0；相关旧自检仍绿；`npm run build` 通过。
5. [ ] AGENT/README 已把「不定性疯狂疗程」从再估/未接改为已落地，并写清 API/`kind`/字段。

---

## 7. 环境

- 后端 `app.main:app` @ `127.0.0.1:8000`；前端 Vite @ `5173`。
- 自检在 `backend/` 下跑；不要把 `.env` 密钥提交进库。
- 视觉：`.cursor/rules/frontend-ui.mdc`（深色克苏鲁气质、克制圆角/阴影/动画）。

做完后简短汇报：改动文件、自检命令与结果、文档是否已改、用户如何点一次疗程验收。
