# Cursor 提示词：幕间补全 D（神话书 · 泛读 / 精读）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序；A/B/C 已落地。本文件是**第四包（D）**。每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 幕间补全。本包只做**神话典籍**的泛读与精读结算（理智自动损失、克苏鲁神话增减、最大理智随神话下降），以及最小的「已学法术清单」登记。不做施法战斗、不做第十一章全书录入库。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/09-magic.md` **「阅读魔法书」**（泛读 → 阅读检定 / CMI / 自动理智损失；**精读** → 无再检定、按神话等级给 CMF 或 CMI、再掷理智；后续精读时间加倍；**同一时段只能学一本**；精读结束给语言成长标记；神话等级作参考检索）
- 同章 **「学习法术」** → **「从神话魔法书中学习法术」**（至少已泛读；一般 **2D6 周**；困难 INT；学法术本身不扣理智）
- 同章 **「成为相信者」/不信者**：不信者仍加神话、仍降最大理智，但**当前理智不减**；本包用请求字段 `believer`（默认 true）锁死
- `资料/rulebook-kb/keeper/11-mythos-tomes.md` **凡例**：理智损失 / CMI / CMF / 神话等级 / 学时 / 建议法术；**钉死例**《伊波恩之书》英文残本：理智 **2D4**，神话 **+3/+8**，神话等级 **33**，学时 **32 周**（与 keeper/09 哈维例一致）
- `资料/rulebook-kb/keeper/05-game-system.md` 幕间其它活动：同时只研究一本；阅读进度可中断（产品用「声明本段已完成」按钮，不强制日历）
- 仓库对照：`skills.MYTHOS`；`self_help._cap` 已用 `99 - mythos`；`background` 的 `mythos_tomes` 类别只读/KP 追加；`development` / `training` **永不**标记或训练神话
- 硬约束：AGENT 口径；数值只走 `backend/app/rules/*`；玩家骰须 `pending` / `pending_roll`；同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包目标：** 会话里有可研究的典籍条目；跑团幕间可**泛读** / **精读** /（可选）**学法术**；写回克苏鲁神话、当前理智、最大理智线索、典籍进度与已学法术列表；Harvey 例自检钉死。

**本包不做 / 仍未做：**

| 项 | 说明 |
| --- | --- |
| 施法 / MP 战斗结算 | 第十二章施放与对抗另开 |
| 第十一章全书表入库 | 禁止把整章书目抄进代码；只用请求字段 + 可选内置样例 1～2 本 |
| 神秘学非神话书 | 另文 |
| 花费幸运改出目 | 另文 |
| 日常消费记账 / 商店 / 掉落 | 另文 |
| 改 A/B/C 已验收行为 | 禁止 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 克苏鲁神话技能名 | `skills.MYTHOS`（「克苏鲁神话」）；建卡底值 0；不可建卡加点；不可成长标记；不可训练 |
| 自救上限 | `self_help`：`min(san_max, 99 - mythos)` |
| 背景 `mythos_tomes` | `background.py` 锁定类；玩家不可经 `kind=background` 增删；**无**阅读结算 |
| 理智结算 | `kind=sanity`；有检定路径；**无**「读书记自动损失、无需理智检定」 |
| Act kind | 含 `background` / `economy` / …；**无** `tome_skim` / `tome_study` / `learn_spell`（名称可微调，须写死） |
| 法术表 | **无**会话 `spells`；**无**施法 API |

### 0.2 没有（本包要补）

- 无 `rules/mythos_tomes.py`（或等价）纯函数：泛读 / 精读 / 学法术
- 无典籍进度字段（是否已泛读、精读次数、当前是否占用「唯一研究位」）
- 无 `kind` 接线与跑团页入口
- 无 `scripts/check_mythos_tomes.py`
- 增长神话后**未**统一下调「最大理智」并在当前理智超上限时夹紧

### 0.3 规则口径（本包锁死）

#### A. 典籍描述（请求或样例给出，引擎不查第十一章全文）

最小字段（名称可微调，自检与 API 同一套）：

```text
{
  "tome_id": "ibon_en_incomplete",
  "title": "伊波恩之书（英文残本）",
  "language": "英语",           // 阅读检定用的语言技能标签；可空=KP 声明免检
  "san_loss": "2D4",            // 泛读与精读结束都掷；公式走现有骰解析
  "cmi": 3,
  "cmf": 8,
  "mythos_rating": 33,          // 0–100；精读比较用
  "study_weeks": 32,            // 首次精读建议周数；后续 ×2 / ×4 …
  "spell_hints": ["时空门创建术", "刀具附魔术"]  // 泛读成功后可展示；学法术从中选
}
```

内置样例**至少**钉死哈维用的《伊波恩之书》英文残本（上表）。可选再内置《阿撒托斯及其他》（1D4，+1/+3，等级 12，1 周，无法术）方便短测。其它书一律由请求体传入同等字段，**禁止**把第十一章整表硬编码进仓库。

#### B. 泛读（skim）

1. **同一时段只能研究一本**：若会话已有 `tome_study_active`（或等价）指向另一本未完成的精读/学法术，拒绝新开，除非请求 `abandon=true` 明确放弃进度（放弃不给奖励）。
2. 阅读检定：对 `language` 对应技能做玩家百分骰；难度由请求 `read_difficulty`（`regular` / `hard` / `extreme`，默认 `hard` 对齐哈维残本例）。`skip_read_check=true`（KP 免检）则视为成功、无 pending。
3. **失败**：略知端倪但不理解；**不**加神话、**不**损理智；可再次尝试（产品：再点按钮；孤注一掷细则本包不做，可 `kp_note`）。
4. **成功（首次）**：
   - 「克苏鲁神话」**+ CMI**（加到技能 `total`；半值/五分之一若有派生字段则更新或留给前端公式）。
   - **最大理智**按产品口径更新：建议会话 `san_max = min(既有 san_max 或 99, 99 - mythos_new)`；若当前 `san > san_max` 则夹到 `san_max`。
   - **当前理智**：`believer=true`（默认）时引擎掷 `san_loss` 公式并扣减（**无需**再做理智检定）；`believer=false` 时**不扣当前理智**，仍加神话与降最大理智。
   - 标记该 `tome_id` 已 `skimmed=true`；返回 `spell_hints` 与 `study_weeks` 供 UI 展示。
5. **同一本不可重复拿 CMI**：已 `skimmed` 再泛读 → 拒绝或 no-op + reason（自检锁死一种，推荐拒绝 400）。

#### C. 精读（study）

1. 前提：该本已 `skimmed`。**不再**做阅读检定。
2. 请求声明「本段精读已完成」（产品不跑真实日历）；携带当前精读轮次 `study_pass`（从 1 起）。第 n 次建议周数 = `study_weeks * 2^(n-1)`（1→32，2→64，3→128…）；写入结果供 UI / `kp_note` 显示，引擎不强制等周。
3. 结束时：
   - 再掷一次 `san_loss`（相信者扣当前理智；不信者同 B）。
   - 若当前神话 **<** `mythos_rating` → 神话 **+ CMF**；若神话 **≥** `mythos_rating` → 神话 **+ CMI**。
   - 同步 `san_max` 与夹紧当前理智（同 B）。
   - `study_count += 1`；给书籍所用语言一项 **成长标记**（写入已有 `skill_marks`，若该语言技能名已知；无名则 `kp_note` 提示 KP 手动标记）。**不要**因此自动跑 `kind=development`。
4. 其它技能的 1D6～1D10 额外收益：本包**不做**自动表；可请求可选 `extra_skill_marks: [label]` 只打标记。

#### D. 学法术（learn_spell，本包最小）

1. 前提：该书已泛读；`spell_id` / 名称在该书 `spell_hints` 内（或请求 `allow_any_spell=true` 仅供测试）。
2. 时间：默认引擎掷 **2D6** 记入 `weeks_spent`（可请求覆盖 `weeks`）；产品按钮「声明学成检定」。
3. 玩家做 **困难 INT** 检定（INT 值来自会话属性或请求；缺出目 pending）。成功 → 写入会话 `spells` 列表（去重）；失败不学会；本包**不做**孤注一掷。
4. **学习法术不扣理智**（条文）；施放另文。

#### E. 参考检索（可选，推荐做纯函数 + 直连 API，跑团页可省略）

已精读至少一次后：消耗声明的 `1D4` 小时（引擎掷）；玩家 d100 **≤ mythos_rating** 则 `found=true`（文案交 KP）；失败 `found=false`。不改神话/理智。

#### F. 无 / 有玩家骰

| 动作 | 玩家骰 | 引擎骰 |
| --- | --- | --- |
| 泛读阅读检定 | 语言百分骰（除非 skip） | 成功后的 san_loss |
| 精读结束 | 无 | san_loss |
| 学法术 | 困难 INT | 2D6 周（若未覆盖） |
| 参考检索 | d100 | 1D4 小时 |

---

## 1. 目标（最少可玩）

1. **规则纯函数**（建议 `backend/app/rules/mythos_tomes.py`）：
   - `builtin_tome(tome_id) -> dict | None`
   - `resolve_tome_skim(...)` / `resolve_tome_study(...)` / `resolve_learn_spell(...)`
   - 可选 `resolve_tome_reference(...)`
   - 统一 `apply_mythos_gain(mythos, san, san_max, gain, san_loss_roll, believer) -> dict`
2. **直连** `POST /api/rules/tomes/skim|study|learn-spell`（路径可微调）。
3. **`kind` 接入** act / graph：建议 `tome_skim`、`tome_study`、`learn_spell`（三名写死到 ActKind + `check_act_kind.py`）。
4. **会话字段**（名称可微调，文档写死）：
   - `tomes: [{ tome_id, title, …stats, skimmed, study_count }]`
   - `tome_study_active: tome_id | null`
   - `spells: [str]`
   - `san_max`（若尚无则首次阅读时从 99 或现有口径初始化）
   - 技能「克苏鲁神话」`total` 写回
5. **PUT** 不能手抬神话技能、不能手改 `spells` / 典籍进度骗过已泛读、不能手抬 `san` / `san_max`。
6. **前端** 跑团幕间：「神话书」面板——选择/粘贴典籍参数或选内置样例；泛读 / 精读 / 学法术；展示神话值、san、san_max、已学法术。遵守 `frontend-ui.mdc`；`npm run build`。
7. **自检** `scripts/check_mythos_tomes.py` + 更新 AGENT/README（进行中→已落地）；写明施法、花费幸运、日常消费仍未做。

---

## 2. 实现顺序

### A. 纯函数 + 自检锁点

- 哈维泛读：神话 0→3；相信者 queue 定 2D4=6 → san 70→64；`san_max` 变为 96（99−3）；`skimmed`。
- 泛读失败：神话/理智不变。
- 不信者泛读：神话仍 +3，`san_max` 降，**当前 san 不变**。
- 重复泛读同一本 → 拒绝。
- 精读：神话 3、等级 33 → +8 成 11；再损理智；`study_count=1`。
- 神话已 ≥33 时精读只 +CMI(3)。
- 第二次精读 `weeks` 显示 64。
- 学法术：INT 困难成功写入 `spells`；失败不写；不扣理智。
- 同时两本：第二本拒绝。

### B. API + graph + 会话

- 三 kind 接线；语言/INT 缺出目只 pending。
- vitals：mythos 技能、san、san_max、tomes、spells、marks。
- 与 `self_help` 共存：之后自救上限吃新 mythos。

### C. 前端

- 幕间「神话书」入口；克制表单；待掷点「掷骰」。
- 结果区显示 ±神话、±理智、san_max、法术列表。

### D. 文档

- AGENT：本包进行中 → 验收后改已落地；硬约束 rules 列表补上新模块；自检清单补命令。
- README 人类摘要一句；API 表补行。
- 写明施法 / 花费幸运 / 日常消费记账仍未做；提示词路径保留。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/mythos_tomes.py` | **新建** |
| `backend/app/api/rules.py` / `api/game.py` | 路由与 ActIn 字段 |
| `backend/app/graph/game.py` | 三 kind 结算写回 |
| `backend/app/sessions/store.py` | tomes / spells / san_max / mythos 写回；PUT 禁抬 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI + ActKind |
| `backend/scripts/check_mythos_tomes.py` | **新建** |
| `backend/scripts/check_act_kind.py` | 扩展字面量 |
| `AGENT.md` / `README.md` | 进行中→已落地 |

---

## 4. 明确不做

- 施放法术、MP 扣减、召唤对抗、法术理智表（第十二章）
- 把 `11-mythos-tomes.md` 全书目抄进代码或数据库
- 神秘学书、非神话魔法
- 孤注一掷阅读/学法；真实日历强制等待
- 花费幸运改出目；日常消费；商店 / 掉落
- 改 A/B/C、自救、疗程、成长公式
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编神话点数或理智损失。
2. 泛读语言检定与学法术 INT：无出目只 `pending`；理智损失骰与 2D6 周由引擎掷。
3. 同步更新 `AGENT.md` 与 `README.md`，口径一致。
4. 前端遵守 `.cursor/rules/frontend-ui.mdc`（深色克苏鲁气质、克制动效）。
5. 本批只做本文件；不要顺手做施法或花费幸运。

---

## 6. 验收标准（可勾选）

1. [ ] 泛读成功：+CMI、相信者自动损理智、更新 `san_max`；失败无奖惩；不可重复拿 CMI。
2. [ ] 精读：按神话等级给 CMF 或 CMI；再损理智；周数倍增记录正确；可给语言标记。
3. [ ] 不信者：加神话、降最大理智、不扣当前理智。
4. [ ] 学法术：困难 INT 待掷→成功写入 `spells`，不扣理智。
5. [ ] 同时只研一本；`PUT` 不能手抬神话 / 理智 / 伪造已读。
6. [ ] Harvey 钉死例在自检中；`check_mythos_tomes.py` 与更新后的 `check_act_kind.py` 退出码 0；相关旧自检不回归；`npm run build` 过。
7. [ ] AGENT/README 写清本包已落地，并写明施法 / 花费幸运 / 日常消费记账仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下：`.venv\Scripts\python.exe scripts\check_mythos_tomes.py`。
- 勿提交 `.env` 或密钥。

做完后汇报：三个 `kind` 命名、会话字段名、内置样例 id、哈维数字是否钉死、自检输出摘要、页面上如何点验。
