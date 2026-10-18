# Cursor 提示词：功能 · 建卡 LLM 顾问（默认关）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **H1 → H2 → H3 → H4 → H5** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

**本批性质：** 可选的**文案/建议**顾问，不是规则补全。骰点、派生、技能合法性、检定/战斗/理智**严格只走** `backend/app/rules/*`。模型**禁止**介入任何数值出目或改写引擎已算好的数字。

对照既有 LLM 口径（必须同构、更严）：

- `POST /api/knowledge/ask`：`llm` **默认 false**；为 true 且有密钥时，模型**只能**根据已检索摘录复述；无密钥不假装已调用（`llm_used=false` + `llm_note`）。
- `POST /api/game/act`：`llm=true` 时 `llm_narrator` **只改写已结算**的叙事；无密钥退回固定句；待掷不检索、不叫模型。
- `backend/app/config.py`：`OPENAI_*` 只在明确要求 llm 时使用；**骰点不读这些密钥**。

规则真源（顾问若引用条文，只能检索/复述，不能发明）：`资料/rulebook-kb/investigator/03`、`04`，`keeper/03`、`04`。示范剧本：`backend/scenarios/*.md`（原创短篇，不是市售模组）。

本文件只指导实现；**你（Cursor）改业务代码**。写提示词的人已只读对照，**本步不改** `backend/app/` / `frontend/src/`（除本提示词落盘外）。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 建卡前端 `frontend/src/pages/Create.tsx`

四步向导：`属性` → `派生` → `职业与技能` → `确认`。

- 属性：`rollCharacteristics` → `POST /api/rules/characteristics`（引擎掷）。姓名是本机 `TextInput`（默认「未名调查员」），**无** LLM 起名。
- 派生：`deriveSheet` → `POST /api/rules/derive`。年龄只影响 MOV 展示口径（页上已写清不自动扣体能）。
- 职业与技能：`listOccupations` / `submitSkills`。行模型来自 `frontend/src/create/model.ts`（`AllocRow`、`rowsFor`、`INVESTIGATOR_KEY = coc-investigator-draft`）。非法分配停在本页展示 400。
- 确认：展示引擎返回的 `SkillSheet`；可写 `sessionStorage`；可 `createSession` 存本地 JSON。**无**背景故事/简介字段；**无**顾问开关；**无**「生成建议」按钮。

### 0.2 建卡行模型 `frontend/src/create/model.ts`

- 只负责本职行展开（社交/自选/专攻名额）与草稿键名。
- **不**含 LLM、**不**含背景文案类型。本批若加草稿字段（如 `bio`），可扩展 draft 形状，但**不得**让模型改 `occ`/`interest`/属性数字。

### 0.3 既有 LLM 模式（必须复用其安全形状）

**`backend/app/api/knowledge.py` · `AskIn.llm: bool = False`**

- 先 `search_knowledge`，再 `template_answer`。
- 仅当 `body.llm` 为真才 `_restate`；无密钥 → `llm_used=false`、`llm_note="未配置密钥，未调用模型。"`；无摘录不叫模型。
- system 提示已禁止掷骰、新写伤害/理智/技能点。

**`backend/app/graph/game.py` · `llm_narrator`**

- 无密钥或请求失败 → `stub_narrator`。
- 只根据 **已结算** `resolution` + 摘录改写；temperature 等可参考，但建卡顾问应用**更低**温度或同等保守提示。

**前端** `askKnowledge(..., llm = false)` 默认关。

### 0.4 AGENT / README 口径

- **未接**仍含：用户登录、MySQL、Chroma、不定性疯狂疗程等；**未**把「建卡 LLM 顾问」标为已落地。
- 硬约束 1、7：数值只走 rules；条文检索/模型不得产生出目、伤害、理智损失或技能点。
- 技术栈：LLM「默认固定句子；`llm=true` 且有密钥时只改写已结算叙事」——本批把同类开关扩到建卡**文案**，**不**扩到建卡**数值**。

### 0.5 用户记忆中的顾问范围（本批要做的「文案侧」）

可选能力（均须**默认关**，用户显式打开开关后才请求模型）：

| 能力 | 说明 | 数值边界 |
|------|------|----------|
| 起名 | 根据时代/职业/属性印象给若干姓名候选 | 不改属性、不掷骰 |
| 背景故事 | 短背景草稿，玩家可编辑后采纳 | 不写技能点数字为「必须」 |
| 口语解释 | 用白话解释当前步（属性/派生/本职点规则） | 解释可引用已算数字，但**不得重算或改数** |
| 本职点数提示 | 在**已有**职业公式、池额度、名额下给「分配思路」 | 玩家仍用现有 NumberStepper + `submitSkills`；引擎仍可 400 |
| 简介润色 | 润色玩家已写的姓名/背景/简介 | 不发明检定结果 |
| 职业/剧本建议 | 基于已掷属性或已选职业，从**已有**职业列表 / `GET /api/scenarios` 目录里建议 | **禁止**捏造不存在的 occupation id 或 scenario id |

---

## 1. 目标（本批验收范围）

### H1. 后端：建卡顾问 API（默认不叫模型）

新增专用入口（命名可微调，但须稳定并写入 AGENT），推荐：

- `POST /api/create/advise`（或 `/api/advisor/create`）
- 请求体至少含：
  - `kind`：枚举，例如 `name` | `backstory` | `explain` | `occupation_tips` | `polish` | `scenario_suggest`（可合并/细分，但文档写死）
  - `llm`：**默认 `false`**
  - `context`：只读上下文（已由前端/规则算出的快照），例如 `age`、`stats`、`derived`、`occupation`（id/name/formula/credit/slots）、`rows` 摘要、`draft_text`、`scenario_ids` 等
  - 可选 `q` / `tone` / `era` 等文案偏好
- 行为：
  1. **`llm=false`（默认）**：返回**固定模板**建议（可极简：说明「顾问未开启」+ 基于 context 的确定性提示，例如「本职池约 X、兴趣池约 Y，信用评级须落在 A–B」——这些数字必须来自 **context 已有字段或再调 rules 只读函数**，禁止模型）。`llm_used=false`。
  2. **`llm=true`**：有密钥才调用 OpenAI 兼容 Chat Completions（复用 `get_settings()` 的 `openai_*`，与 knowledge/game 同配置）；无密钥 → 不假装调用，固定模板 + `llm_note`。
  3. 响应至少：`suggestion`（或 `suggestions[]`）、`llm_used`、`llm_note`；可选 `refs`（若先检索了 rulebook-kb 章节）。
- **禁止**该路由调用 `roll_*` / 改写 `characteristics` / 代替 `allocate_skills` / 返回「引擎已替你加点」的最终技能表并绕过 `POST /api/rules/skills`。
- 对 `occupation_tips`：提示里若出现具体点数，必须标明「建议，提交仍以规则引擎为准」；更好做法是只给**相对优先级**（先堆信用到范围内、本职名额优先、兴趣补短板），少写死绝对点数。

实现落点建议（二选一写清并实现）：

- `backend/app/create/advise.py` + `backend/app/api/create.py` 挂到 `main`；或
- 薄封装在 `backend/app/api/create_advise.py`，提示词与 httpx 调用与 `knowledge._restate` 同构。

system 提示硬性条款（必须写入代码字符串）：

- 只产出中文文案/建议；
- **不要掷骰**；不要给出目、伤害、理智损失；
- **不要**声称已修改角色卡数值；不要编造职业 id / 剧本 id；
- 职业与技能规则以用户提供的 context 与（可选）摘录为准；摘录没有的不要补规则；
- 若 context 不足，说明缺什么，而不是编造属性。

### H2. 前端：默认关闭的顾问开关 + 入口

在 `Create.tsx`（及必要时小组件）增加：

1. **总开关**「启用建卡顾问（大模型）」——**默认 unchecked / false**；关闭时不发 `llm=true`，最好连顾问面板都收起或只显示本地固定提示。
2. 打开后，在合适步骤提供按钮（不必每步都有，至少覆盖下表）：

| 步骤 | 建议按钮 |
|------|----------|
| 属性 | 起名候选；口语解释「属性怎么来」 |
| 派生 | 口语解释派生含义（只解释已显示数字） |
| 职业与技能 | 职业建议（基于属性）；本职点数思路；名额/信用白话说明 |
| 确认 | 背景故事草稿；简介润色；剧本建议（读 scenarios 列表，只荐目录内 id） |

3. 建议结果展示为可复制/可「填入姓名」/可「填入背景」的文案区；**填入不得**改动 `rolled`/`derived`/`sheet` 里的数值字段。
4. 若暂无背景字段：确认步可增加可选 `TextInput`/`textarea`「背景或简介」（仅存 draft / session 备注侧），**不要**为了顾问去改 `PUT` 生命等禁区。
5. `frontend/src/api/client.ts` 增加 `adviseCreate(...)`，默认 `llm: false`。

### H3. 可选检索增强（不做向量库）

顾问在 `explain` / `occupation_tips` 时可**先** `search_knowledge`（本地 KB，与 M4 相同），把摘录塞进 prompt（与 ask 同构）。

- **不要**引入 Chroma / MySQL。
- 目录缺失时降级：无 refs，固定说明或仅用 context。

### H4. 自检

新增 `backend/scripts/check_create_advise.py`（名称可微调），至少覆盖：

1. 默认请求（不传 llm 或 `llm=false`）→ `llm_used is False`，且不依赖外网。
2. `llm=true` 但无密钥（测试中清空/不读真实密钥，或 mock settings）→ `llm_used is False`，有 `llm_note`，仍有可用 `suggestion`（模板）。
3. 顾问响应**不含**伪造的 `roll` / 不返回替代 `POST /api/rules/skills` 的「已通过」技能表。
4. `scenario_suggest`：若返回 id，必须 ⊆ 目录已有 id（可先 GET scenarios 再断言）。
5. 回归：`check_rules_core.py`、`check_occupations.py`、`check_knowledge.py` 仍绿；建卡数值路径未被改坏。

**默认自检不要打真实外网模型。** 若要测「有密钥真调用」，必须显式环境变量且文档标明，默认 CI/本地一键脚本走假密钥路径。

### H5. 文档同步

完成功能后**必须**同时更新 `AGENT.md` 与 `README.md`（见文末硬约束 11）：

- 「当前状态 / 未接」：去掉「建卡顾问未做」，改为已落地且**默认关**。
- 「硬约束」：补一句——建卡顾问仅文案；开关默认关；`llm=true` 仍不得介入 rules 数值。
- 「改哪里 / 主要 API / 技术栈 / 里程碑 / 已完成」：补 API 与自检脚本名。
- README 人类摘要：建卡页可选顾问；默认关；要点掷与提交仍走规则接口。

---

## 2. 建议文件清单（可按实现微调，禁止无关大扫除）

| 路径 | 动作 |
|------|------|
| `backend/app/create/advise.py`（或等价） | **新建** 模板建议 + LLM 调用 |
| `backend/app/api/create.py`（或挂到现有 router） | **新建/改** `POST .../advise` |
| `backend/app/main.py` | **改** 挂载路由 |
| `backend/app/config.py` | **只读复用** `openai_*`；非必要不改默认值 |
| `backend/scripts/check_create_advise.py` | **新建** |
| `frontend/src/api/client.ts` | **改** 增加 advise 客户端，默认 `llm=false` |
| `frontend/src/pages/Create.tsx` | **改** 开关 + 按钮 + 建议区 |
| `frontend/src/create/model.ts` | **可选改** draft 增加 `bio` 等文案字段 |
| `frontend/src/components/ui.tsx` / `theme.css` | **仅当**需要复用 Banner/Button；勿重做主题 |
| `AGENT.md` / `README.md` | **必须改** |
| `backend/app/rules/*` | **默认不改**；确需只读复用函数可 import，禁止改骰点语义 |
| `backend/app/graph/game.py` | **不改**（叙事 LLM 保持原样） |
| 登录 / MySQL / Chroma | **不做** |

---

## 3. 明确不做

1. **不改**骰点与数值结算：`rules/dice|creation|skills|occupations|combat|sanity|sanity_tables` 的出目与合法性语义。
2. **不让** LLM 调用或替代 `characteristics` / `derive` / `skills` / `roll` / `check`。
3. **不做**用户登录、MySQL、Chroma、健康检查 `stage` 升级（除非为挂路由所必需的最小 import，仍保持 `stage=skeleton`）。
4. **不做**自动把顾问建议写成最终技能分配并跳过引擎校验。
5. **不做**市售模组正文进仓；剧本建议只基于 `backend/scenarios/` 已有短篇。
6. **不**在默认路径消耗外网 token；开关关着时零模型请求。
7. **不**把 `资料/` 或 `.env` 提交进 git。
8. **不**借本批重做大厅/跑团 UI，或改战技/弹幕/疯狂已验收契约。

---

## 4. 验收标准（父代理/人类对照）

- [ ] 建卡四步原有掷骰、派生、提交技能、保存会话**行为与自检仍绿**。
- [ ] 顾问总开关**默认关**；关时网络面板/日志无 Chat Completions 请求（自检断言 `llm_used=false`）。
- [ ] 开开关且无密钥：有友好说明，不崩，不假装已生成「模型回复」。
- [ ] 开开关且有密钥（人工点一次即可）：能得到起名/背景/解释/提示类中文建议；填入姓名或背景后，属性与技能数字不变。
- [ ] `occupation_tips` 后玩家仍须点「提交技能分配」；非法点仍 400。
- [ ] `scenario_suggest` 不出现目录外 id。
- [ ] `check_create_advise.py` 与既有核心自检通过。
- [ ] `AGENT.md` + `README.md` 已同步，且互相不矛盾。

---

## 5. 硬约束（违反即回归）

1. 骰点与数值结算只走 `backend/app/rules/*`。禁止 LLM、前端 `Math.random` 或顾问 API 编造出目、伤害、理智、技能点、恐惧/躁狂条目。
2. 建卡顾问**默认关闭**；只有用户打开开关后，请求才允许 `llm=true`。
3. `llm=true` 时模型只能产出**文案与建议**；可以复述 context 里**已经存在**的数字，**禁止重算、禁止改数、禁止代替 `POST /api/rules/skills`**。
4. 无密钥不得声称 `llm_used=true`（与 knowledge ask 同口径）。
5. 勿提交 `.env`、`资料/`、`backend/.venv`、会话 JSON、密钥。
6. 用户未明确要求时不要 `git push` / 改 git config / `--force`。
7. 完成本次实现后必须同步 `AGENT.md` 与 `README.md`。

---

## 6. 建议实现顺序（给 Cursor）

1. 只读再次确认：`Create.tsx`、`create/model.ts`、`knowledge.py` 的 `_restate`、`config.py`、`main.py` 路由挂载方式。
2. 落地 H1：模板路径先通，再接 LLM 分支；自检默认不连外网。
3. 落地 H2：开关默认 false + 1～2 个按钮打通全链路，再补齐其余 kind。
4. 可选 H3 检索。
5. H4 自检全绿。
6. H5 同步两份文档；对照本文件验收清单自勾。

---

## 7. 给粘贴者的一句话

> 实现「建卡 LLM 顾问」：默认关闭；只作文案与分配思路建议；所有骰点/派生/技能合法性仍只走 rules；复用 knowledge/ask 的 `llm` 默认 false 与无密钥不假装调用；做完跑 `check_create_advise.py` 并同步 AGENT.md + README.md。
