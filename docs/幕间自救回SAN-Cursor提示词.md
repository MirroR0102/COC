# Cursor 提示词：幕间自救回 SAN

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/08-sanity.md`「8.4 … 4.自救」（约心理治疗之后）
- `资料/rulebook-kb/keeper/05-game-system.md`「幕间成长中的其他活动」→ 指向自救
- AGENT 幕间成长旁白：**自救回理智、信用评级、习惯恐惧、背景、训练、神话书未做**——本批只做**自救回 SAN**（含关键连接的最小可用分支）
- 硬约束：骰只走 `rules/*`；理智检定为玩家骰 → `pending` / `click`；引擎掷回复的 1D6；同步 AGENT+README；`frontend-ui.mdc`
- 封顶：当前理智不超过最大理智（条文：`99 - 克苏鲁神话`；若会话无神话技能则用请求/字段 `mythos` 或 `san_max`，与幕间成长封顶口径对齐）

幕间成长（`kind=development`）已落地。本批是其「其他活动」之一，**不要**塞进 `resolve_development_phase` 里搅乱技能成长。

---

## 0. 现状

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 幕间技能成长 | `rules/development.py`；`kind=development`；会话 `skill_marks` |
| 理智检定 | `resolve_sanity`；`kind=sanity` |
| 不定性标记 | `underlying_insanity`；疗程可清除 |
| 会话写回 | `_apply_vitals`；`PUT` 不能抬 san |

### 0.2 没有

- 无「自救」纯函数 / API / `kind`
- 会话通常**无** `key_connection` / 背景支柱字段（本批需最小模型）
- 无 `scripts/check_self_help.py`（名称可微调）

### 0.3 规则口径（本批锁死；摘自 08-sanity 自救）

1. 调查员在背景中选一条作心理支柱，花费时间与之相关；**不能**选恐惧症、躁狂症、创伤、克苏鲁神话相关条目。
2. 时机：两次冒险之间或幕间成长时（产品上：跑团页主动点「自救」即可，不强制与 `development` 同一次请求）。
3. 玩家做一次**理智检定**（玩家出目 / `click`）。
4. **失败**：失去 **1** 点理智；并提示修改该背景（`background_note` / `kp_note`）；若使用了关键连接，则**失去关键连接**。
5. **成功**：回复 **1D6** 理智（引擎掷），不超过上限。
6. **使用关键连接**：理智检定获 **1 枚奖励骰**；成功时除 1D6 回复外，若处于不定性/潜在疯狂 → **脱离**（清 `underlying_insanity`）；失败则改背景且失去关键连接。
7. 大成功（出目 01）：可指定新的关键连接（本批：请求带 `new_key_connection` 文本或布尔「重建」+文案字段即可）。
8. 成功自救后，一条背景在幕间**可能**转为新关键连接——本批允许可选字段 `promote_to_key_connection`；不做复杂背景编辑器。

**明确不做：** 信用评级/经济、习惯恐惧 −1、四月训练、神话书、守秘人整队奖励骰。

---

## 1. 目标（最少可玩）

1. 规则纯函数（新建如 `backend/app/rules/self_help.py`）：
   - 校验支柱标签非法（恐惧/躁狂/神话/创伤关键字或显式 `forbidden`）
   - `resolve_self_help(...)`：在已有玩家理智出目后结算；缺出目返回 `pending`；成功时从 rng/queue 取 1D6；处理关键连接奖励骰（用现有 `net_dice` / `skill_check` / 理智检定路径，**不要**前端自己判成败）
2. `POST /api/rules/self-help`（可选但推荐）+ **`kind=self_help`** 接入 `act`。
3. 会话字段（最小）：`key_connection: str | null`；可选 `background_anchor: str`；san 写回；成功+关键连接时可清 `underlying_insanity`。
4. 跑团页：克制表单——支柱描述、是否动用关键连接、当前理智/神话或 san_max；点「自救」→ 待掷 → 结果展示 ±SAN 与连接变化。
5. `PUT` 仍不能手抬理智。
6. 自检 + AGENT/README（写明：幕间「自救」已做；其它幕间活动仍未做）。

---

## 2. 实现顺序

### A. 规则层 + 自检锁点

- queue 锁住 1D6；奖励骰用现有骰层。
- 失败 −1；成功 +1D6 封顶；关键连接成功清潜在疯狂；关键连接失败丢连接。

### B. act + 会话

- pending.kind 文案如「自救」；click 掷理智检定（有奖励骰时走净骰十位，与技能检定一致）。
- vitals 写 san、key_connection、underlying_insanity。

### C. 前端

- 独立按钮或幕间区旁入口；遵守 `frontend-ui.mdc`。
- `npm run build`。

### D. 文档

- AGENT 修正「自救…都没做」→ 自救已做、其余仍无。
- README 人类摘要一句。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/self_help.py` | **新建** |
| `backend/app/api/rules.py` | 可选直连 |
| `backend/app/graph/game.py` / `api/game.py` | `kind=self_help` |
| `backend/app/sessions/store.py` | 字段写回 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI + 类型 |
| `backend/scripts/check_self_help.py` | **新建** |
| `AGENT.md` / `README.md` | 已落地 |

---

## 4. 明确不做

- 不改幕间技能成长公式
- 不做经济、习惯恐惧、训练、神话书
- 不做完整背景故事编辑器 / 人际关系图谱
- 不与不定性「每月护理疗程」混成同一按钮（疗程已有 `kind=treatment`）
- 精神分析消恐惧/躁狂另文
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 数值只走 `rules/*`。
2. 理智检定无出目只 pending；1D6 回复由引擎掷。
3. 同步 AGENT + README。
4. `frontend-ui.mdc`。
5. 本批只做本文件范围。

---

## 6. 验收标准（可勾选）

1. [ ] 跑团可自救 → 待掷 → 成功 +1D6（封顶）或失败 −1。
2. [ ] 动用关键连接：成功可脱离潜在疯狂；失败失去连接。
3. [ ] 非法支柱（恐惧/躁狂/神话）被拒绝。
4. [ ] 自检退出 0；`npm run build` 过；`PUT` 仍不能抬 san。
5. [ ] AGENT/README 已区分「自救已做 / 其它幕间活动未做」。

---

## 7. 环境

- 后端 8000 / 前端 5173；自检在 `backend/`。
- 勿提交密钥。

做完后汇报：函数名、会话字段、自检结果、页面验收步骤。
