# Cursor 提示词：幕间补全 C（背景编辑器）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 幕间补全。A（幸运回复 · 习惯恐惧 · 四月训练）与 B（经济回顾）已落地。本文件是**第三包（C）**：只做幕间**背景故事编辑**与**关键连接**的玩家侧管理。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/03-creating-investigator.md` **3.4 第四步：创造背景**（六种：形象描述、思想/信念、重要之人、意义非凡之地、宝贵之物、特质；游戏中追加伤口&疤痕、恐惧症&躁狂症、神话典籍、法术&魔法物品、第三类接触；**关键背景连接**）
- `资料/rulebook-kb/keeper/05-game-system.md`「幕间成长中的其他活动」→ **修改调查员背景**（玩家可自由修改或增添背景故事栏，但有限制；关键连接只能在幕间由玩家改；恐惧/躁狂只能经治疗移除）
- `资料/rulebook-kb/keeper/08-sanity.md` 自救段（使用 / 失去 / 替换关键连接的细则已由 `self_help` 落地；本包**不要**重写自救公式，只提供可编辑的背景数据与关键连接字段）
- 仓库对照：`backend/app/rules/self_help.py`（`key_connection` / `background_anchor`）、`sessions/store.py` 写回与症状数组、`kind=psycho_cure` 删恐惧/躁狂
- 硬约束：AGENT 口径；数值变更只走 `backend/app/rules/*`；玩家骰 / pending 规则同前；同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包目标：** 会话里有可结构的背景条目；跑团页可增改玩家条目、指定关键连接；引擎拒绝擅自删改守秘人锁定项与恐惧/躁狂；不消恐惧躁狂、不读神话书。

**本包不做 / 后续包预告：**

| 包 | 内容 |
| --- | --- |
| **D（预告）** | 神话典籍泛读 / 精读、失去神话技能、法术与魔法物品表 |
| 已落地 | A 幸运/习惯恐惧/训练；B 经济回顾；自救；精神分析消恐惧/躁狂 |
| 仍未做 | 花费幸运改出目；日常消费记账；商店 / 掉落；熟人检定 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 自救 | `rules/self_help.py`；`kind=self_help`；会话 `key_connection`、`background_anchor` |
| 消恐惧/躁狂 | `kind=psycho_cure`；会话 `phobias` / `manias` 按 id 删除 |
| 经济 / 成长 / 训练等 | 幕间区已有对应按钮 |
| Act kind 字面量 | 含 `economy` / `self_help` / `psycho_cure` 等，**无** `background` |
| PUT 会话 | 可写部分 vitals；**不能**手抬技能 / 理智 / 幸运等（已有禁抬）；背景结构未成型 |
| 建卡顾问 | `kind=backstory` 只出文案建议，**不**写入会话背景表 |

### 0.2 没有（本包要补）

- 无结构化「六种背景 + 追加类」条目列表（现仅有单条 `background_anchor` 字符串）
- 无 `kind=background`（或文档写死的等价名）校验编辑合法性
- 无「守秘人锁定 / 玩家可改」标记；无自检 `scripts/check_background.py`
- 跑团页无「背景编辑」面板（自救区只有临时支柱输入，不是持久条目表）

### 0.3 规则口径（本包锁死）

#### A. 条目种类（keeper/03）

玩家建卡与幕间**可写**的六种（`category` 字面量建议如下，中文展示标签另给）：

| category | 展示名 |
| --- | --- |
| `appearance` | 形象描述 |
| `beliefs` | 思想/信念 |
| `significant_people` | 重要之人 |
| `meaningful_locations` | 意义非凡之地 |
| `treasured_possessions` | 宝贵之物 |
| `traits` | 特质 |

游戏过程中由守秘人或规则引擎**追加**、玩家默认**不可擅自删除或改写正文**的种类：

| category | 展示名 | 备注 |
| --- | --- | --- |
| `wounds_scars` | 伤口&疤痕 | 玩家不可擅自消除或修改 |
| `phobias_manias` | 恐惧症&躁狂症 | **只能**经治疗移除；本包**禁止**经背景编辑删除；与会话 `phobias`/`manias` 数组应对齐或只读镜像，二选一并在自检写死 |
| `mythos_tomes` | 神话典籍 | 本包只允许「只读展示 / KP 追加」；**不做**阅读结算（留给 D） |
| `spells_artifacts` | 法术&魔法物品 | 同上，本包不做施法表 |
| `encounters` | 第三类接触 | 玩家不可擅自消除 |

每条建议最小字段：

```text
{
  "id": "be_…",           // 稳定 id；新建时引擎生成
  "category": "traits",
  "text": "……",
  "source": "player" | "keeper",
  "locked": false         // true = 玩家不可改 text / 不可删；KP 追加默认 true
}
```

- 不必强制六种各一条；允许空表、允许多条同种类。
- **关键连接**：会话顶层继续用已有 `key_connection: str | null`（与自救一致）。可选再存 `key_connection_entry_id` 指向某条 `id`；若只存文本，须保证与条目 `text` 同步策略写进自检（推荐：顶层文本为权威，编辑面板改连接时同时更新文本）。

#### B. 幕间「修改调查员背景」（keeper/05）

1. 玩家**可以**修改或增添背景故事栏中**自己的**条目（`source=player` 且 `locked=false`）。
2. 玩家**不能**在未获守秘人允许时消除或修改：损伤与伤痕、恐惧与躁狂、遭遇奇特存在、或其他守秘人添加的条目 → 产品实现：`source=keeper` 或 `locked=true` 的条目，`op=update/delete` 一律拒绝（400 + 明确 reason）。
3. 恐惧症与躁狂症**只有经过治疗**才能移除 → 本包编辑器**禁止**删改 `phobias`/`manias`；指向已有 `psycho_cure`。
4. **关键连接只能在幕间成长时由玩家修改** → 产品上：跑团页「背景编辑」视为幕间动作；`kind=background` 允许 `set_key_connection` / `clear_key_connection`；**不要**在普通 `PUT /api/sessions/{id}` 里放开随意改关键连接（若 PUT 目前能写 `key_connection`，本包应改为：PUT 忽略或拒绝抬/改连接，只允许经 `kind=background` 或已有自救结算写回）。
5. 使用 / 失去 / 替换关键连接的检定与 SAN 仍走 **`kind=self_help`**，本包不复制那套骰。

#### C. 与自救的边界

- 自救仍用 `background_anchor`（当次支柱文案）+ `key_connection`。
- 本包编辑器负责把条目持久化；自救表单可从条目列表选一条填入 `anchor`（推荐），也可手打（保持兼容）。
- 自救失败后的「请修改这条背景」仍是提示；真正改写由玩家在本编辑器完成，**不要**在自救成功/失败时自动改条目正文（除非已有行为，勿扩大）。

#### D. 无骰

本包是结构化校验 + 写回，**没有**玩家百分骰，**没有**引擎成长骰，**无** `pending_roll`。

---

## 1. 目标（最少可玩）

1. **规则纯函数**（新建如 `backend/app/rules/background.py`）：
   - `normalize_entries` / `validate_entry`
   - `apply_background_edit(*, entries, key_connection, op, …) -> dict`  
     支持操作（名称可微调，自检与 API 同一套）：
     - `add`：玩家新增一条（六种可写类；`source=player`,`locked=false`）
     - `update`：改自己的未锁定条目正文 / 种类（种类仍须在可写六种内）
     - `delete`：删自己的未锁定条目；若删的是当前关键连接所指向条目 → 同时清空或要求先改连接（二选一写死并测）
     - `set_key`：将关键连接设为某条已有条目的文本（或显式字符串）；仅玩家
     - `clear_key`：清空关键连接
     - （可选）`keeper_add`：测试或 KP 工具追加锁定条目；若不想做 API，自检可直接调纯函数
   - 非法操作 `raise ValueError` 或返回 `ok=false` + `reason`（与仓库现有风格对齐，自检锁死）
2. `POST /api/rules/background`（可选）+ **`kind=background`** 接入 `act` / graph；resolution 带回新 `background_entries` 与 `key_connection`。
3. 会话：`investigator.background_entries: list[dict]`；写回 `_apply_vitals`；**PUT 不能**用客户端伪造删除锁定项或偷偷清 `phobias`。
4. 跑团页：克制的「背景」面板——列表、按类筛选、新增/编辑/删除（未锁定）、标记关键连接；遵守 `frontend-ui.mdc`。
5. 扩展 `ActKind` / `check_act_kind.py` 字面量。
6. `scripts/check_background.py` + AGENT/README（进行中→已落地；写明 D 与花费幸运等仍未做）。

---

## 2. 实现顺序

### A. 纯函数 + 自检锁点

自检至少覆盖：

- 新增六种之一成功；非法 `category` 拒绝。
- 更新 / 删除 `locked=true` 或 `source=keeper` → 失败，条目不变。
- 删除玩家条目成功；关键连接若等于该条文本则按文档约定清空或拒绝。
- `set_key` 成功后 `key_connection` 等于目标文本；`clear_key` 后为 `null`/空。
- 尝试经本 API 删除恐惧症（无论是 entries 里的 `phobias_manias` 还是 `phobias` 数组）→ 失败；说明应走 `psycho_cure`。
- PUT 会话带锁定条目删除或篡改 → 服务端拒绝或忽略，以自检为准。
- 旧会话无 `background_entries` 时视为 `[]`，不崩；已有 `key_connection` / `background_anchor` 仍可读。

### B. API + graph + 会话

- `kind=background`；`pending` 不出现。
- vitals / investigator 写回 entries + key_connection。
- 与 `self_help` 共存：改连接后自救应读到新连接。

### C. 前端

- 幕间区增加「背景」入口（与经济回顾、自救并列）。
- 表单克制：类别下拉、正文、保存；关键连接用「标为关键」而非花哨动画。
- `npm run build`。

### D. 文档

- AGENT「当前状态」：本包进行中 → 验收后改已落地。
- README 人类摘要一句；API 表补行；自检命令写入 AGENT 自检清单。
- 写明包 D（神话书）与花费幸运、日常消费记账仍未做；提示词路径保留。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/background.py` | **新建** |
| `backend/app/api/rules.py` / `api/game.py` | 路由与 ActIn 字段（`op`、`entry_id`、`category`、`text`、`key_connection` 等） |
| `backend/app/graph/game.py` | `kind=background` 结算写回 |
| `backend/app/sessions/store.py` | `background_entries` 写回；PUT 防篡改锁定项 / 防清症状 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI + ActKind |
| `backend/scripts/check_background.py` | **新建** |
| `backend/scripts/check_act_kind.py` | 扩展字面量 |
| `AGENT.md` / `README.md` | 进行中→已落地 |

---

## 4. 明确不做

- 神话典籍阅读、失去神话技能、法术表（包 D）
- 经本包消除恐惧 / 躁狂 / 疤痕 / 第三类接触（治疗与 KP 流程另走）
- 重写自救骰、经济回顾、成长、训练、幸运回复
- 花费幸运改出目；日常消费记账；商店 / 掉落
- 建卡页完整背景向导大改（本包以跑团幕间编辑为主；建卡若顺便能写入同一结构可做，但非必须）
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 结构校验与写回策略只走 `backend/app/rules/*`（及既有 store 护栏）；禁止前端自行「删了就算」绕过锁定。
2. 本包**无**玩家百分骰，**无** `pending_roll`。
3. 同步更新 `AGENT.md` 与 `README.md`，口径一致。
4. 前端遵守 `.cursor/rules/frontend-ui.mdc`（深色克苏鲁气质、克制动效）。
5. 本批只做本文件；不要顺手开包 D，不要改 A/B 已验收行为，不要改 `psycho_cure` / `self_help` 公式。

---

## 6. 验收标准（可勾选）

1. [ ] 玩家可增改删未锁定的六种背景条目；非法种类拒绝。
2. [ ] 锁定 / 守秘人条目不可被玩家 update/delete；恐惧躁狂不可经本包删除。
3. [ ] 幕间可设置或清空关键连接；`PUT` 不能绕过规则改连接或拆锁定项。
4. [ ] `kind=background` 写回会话；自救仍能读到新的 `key_connection`。
5. [ ] `check_background.py` 与更新后的 `check_act_kind.py` 退出码 0；相关旧自检不回归；`npm run build` 过。
6. [ ] AGENT/README 写清本包已落地，并写明神话书（D）/ 花费幸运 / 日常消费记账仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下：`.venv\Scripts\python.exe scripts\check_background.py`。
- 勿提交 `.env` 或密钥。

做完后汇报：`kind` 命名、`op` 字面量、会话字段名、锁定策略、自检输出摘要、页面上如何点验。
