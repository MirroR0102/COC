# Cursor 提示词：规则补全 · 表ⅧⅨⅩ（总结症状 / 恐惧 D100 / 躁狂 D100）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **G1 → G2 → G3 → G4** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

对照规则真源：

- `资料/rulebook-kb/keeper/08-sanity.md`
  - 「疯狂发作—即时症状」与 **表Ⅶ**（已落地，本批只复用钩子）
  - 「疯狂发作——总结症状」与 **表Ⅷ：疯狂发作-总结症状(投1D10)**（约第 371–458 行）
  - **表Ⅸ：恐惧症状表**（约第 632–869 行，条目 **1–100**）
  - **表Ⅹ：躁狂症状表**（约第 884–1123 行，条目 **1–100**）
- 数值结算只走 `backend/app/rules/`；条目中文短名与拉丁学名以 `keeper/08` 原文为准，**禁止** LLM 编造条目或改写编号。

**重要：** 上一批 **临时疯狂扣轮 + 表Ⅶ** 已落地：`resolve_insanity_insight` 成功后引擎掷 `hours` / `bout_rounds` / `symptom_roll`，症状 9/10 只返回 `needs_phobia_roll` / `needs_mania_roll`，**不**展开百表。本批在此钩子上补表Ⅷ与Ⅸ/Ⅹ；**禁止破坏**表Ⅶ既有契约与固定 `queue` 断言语义（除非本批明确扩展 9/10 展开路径并同步改自检）。

本文件只指导实现；**你（Cursor）改业务代码**。写提示词的人不应在本步改 `backend/app/`。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 `backend/app/rules/sanity.py`（已落地）

- `resolve_sanity(...)`：理智损失、`temporary_gate` / `permanent` / `indefinite` 标记。本批**不要**重写损失公式。
- `resolve_insanity_insight(intelligence, roll=None, rng=None, queue=None, *, auto=False)`：
  - 缺出目 → `pending.kind == "智力"`；失败 → `suppressed`，`hours`/`bout_rounds`/`symptom_*` 为空。
  - 成功 → 引擎 `draw(10)` 依次得 `hours`、`bout_rounds`、`symptom_roll`；表Ⅶ映射进 `symptom_id` / `symptom_summary`。
  - `_SYMPTOMS` 现为表Ⅶ：1 失忆 … 9 恐惧 / 10 躁狂。
  - `needs_phobia_roll = (symptom_roll == 9)`；`needs_mania_roll = (symptom_roll == 10)`。
  - **尚无** `phobia_roll` / `mania_roll` / 表Ⅷ模式 / 百表查表函数。

### 0.2 API `backend/app/api/rules.py`

- `POST /api/rules/sanity` → `resolve_sanity`
- `POST /api/rules/sanity/insight` → `resolve_insanity_insight`（`InsightIn`）
- **尚无**总结症状模式参数；**尚无**恐惧/躁狂专用路由（或等价扩展字段）。

### 0.3 自检

- `backend/scripts/check_combat_sanity.py` 已断言：
  - `queue=[7,4,1]` → hours=7, bout=4, 失忆；
  - `queue` 出 9 → `needs_phobia_roll` 且 **`"phobia_roll" not in`** 结果；
  - 出 10 → `needs_mania_roll`；
  - 失败不消耗 bout/症状骰。
- 本批展开百表后须**同步改**上述「不在结果里」断言；旧表Ⅶ编号与失败语义必须仍绿。

### 0.4 AGENT 口径

- **已落地**：临时疯狂扣轮 + 表Ⅶ；恐惧/躁狂只标记。
- **未接仍含**：表ⅧⅨⅩ、不定性疯狂疗程、登录/MySQL/Chroma 等。

### 0.5 规则书要点（实现必须对齐，勿扩写）

**何时用表Ⅶ vs 表Ⅷ（`keeper/08`）：**

| 模式 | 书中口径 | 本批 |
|------|----------|------|
| 即时 / 表Ⅶ | 有其他调查员在场；症状持续 **1D10 战斗轮**（扣轮字段已有） | **已落地**；本批只接 9/10→百表 |
| 总结 / 表Ⅷ | 独处，或在场调查员同时进入疯狂；守秘人可快进，失控约 **1D10 小时** | **本批做** |

**表Ⅷ：疯狂发作-总结症状（投 1D10）——短名必须与书一致：**

1. **失忆** — 陌生地点、忘记自己是谁；记忆随时间缓缓恢复  
2. **被窃** — 1D10 小时后清醒；身体无损；若有「宝贵之物」做幸运检定决定是否被盗；其他贵重品自动消失（本批：**只返回症状 id/摘要**；幸运检定与会话扣物 **不做**）  
3. **遍体鳞伤** — 1D10 小时后清醒；HP 减到疯狂前一半且**不**造成重伤；未失窃（本批：**只返回症状**；不自动改 HP，由调用方/KP 按书处理）  
4. **暴力倾向** — 暴力与破坏；对象与是否杀人由守秘人决定（只返回症状）  
5. **极端信念** — 按背景「思想信念」极端表现（只返回症状）  
6. **重要之人** — 不顾一切接近背景中的重要之人（只返回症状）  
7. **被收容** — 精神病院或警局牢房中醒来（只返回症状）  
8. **逃避行为** — 在很远的地方醒来（只返回症状）  
9. **恐惧** — 患上新恐惧症；在**表Ⅸ**上骰 **1D100**（或守秘人选）；1D10 小时后醒来并避开恐惧源 → `needs_phobia_roll=True`  
10. **躁狂** — 患上新躁狂症；在**表Ⅹ**上骰 **1D100**；1D10 小时后恢复；发作中沉浸新躁狂 → `needs_mania_roll=True`

注意：表Ⅷ 的 1「失忆」、4「暴力倾向」、8「逃避行为」与表Ⅶ **同名但叙述不同**；实现上用 **`symptom_table`: `"vii"` | `"viii"`**（或等价）区分，**不要**共用一张描述字典却混用编号语义。

**表Ⅸ / 表Ⅹ：**

- 各 **100** 条，书中编号 **1) … 100)**。
- 引擎掷 D100：沿用现有 `draw(100)`（`00`→100）。**出目 N 对应条目 N**（1→1，100→100）。
- 守秘人也可指定条目：入参允许 `phobia_id` / `entry` / `roll` 显式指定；未指定则引擎掷。
- 查表返回至少：`roll`（若掷了）、`id`（稳定键，建议用中文短名或拉丁名 slug）、`summary`（中文短名 + 一句释义，来自原文）、可选 `latin`。
- 表数据落在 `rules` 内（`sanity.py` 或 `sanity_tables.py`）；从 `keeper/08` **转录**，禁止运行时读 PDF/让模型生成条目。

**与已有字段的衔接：**

- 表Ⅶ 或表Ⅷ 掷出 9/10 时，继续用已有布尔 `needs_phobia_roll` / `needs_mania_roll`。
- 展开后增加例如：`phobia_roll` / `phobia_id` / `phobia_summary`（躁狂同理）。  
- **默认**：`insight` 在仅表Ⅶ路径上可保持「只标 needs_*、不自动掷百表」，另提供显式展开 API/参数；**或**提供 `expand_tables=True`（默认 false）以保持旧自检可迁移。选一种写进契约并测通。
- 表Ⅷ 路径：成功洞察后掷表Ⅷ 的 1D10；`hours` 仍用已有 1D10 小时；**`bout_rounds` 对总结模式可为 `None`**（书用小时快进，不是战斗轮），文档写清。

---

## 1. 目标（本批验收范围）

### G1. 表Ⅷ总结症状

1. 在 `sanity` 规则层增加表Ⅷ映射（1–10 短名上表）。
2. 提供总结模式入口，二选一写清并实现：
   - **推荐：** `resolve_insanity_insight(..., symptom_table="vii"|"viii")`，默认 `"vii"` 保持旧行为；或  
   - 新建 `resolve_summary_bout` / `resolve_madness_summary`，由 API 暴露。
3. 成功 + 表Ⅷ：引擎掷 1D10 → `symptom_roll` / `symptom_id` / `symptom_summary`；9/10 置 `needs_*`；失败仍压抑、不掷症状。
4. `queue`：文档写明弹出顺序。建议表Ⅷ：`[小时, 表Ⅷ症状]`（无扣轮）；若与表Ⅶ共用 insight，表Ⅶ仍为 `[小时, 扣轮, 症状]`。
5. 表Ⅷ 条目的副作用（扣半 HP、幸运定失窃、写入背景）**本批只返回字段/标记，不自动改会话生命或物品**。

### G2. 表Ⅸ恐惧 D100

1. 转录完整 1–100 表（中文名 + 原文释义要点；拉丁名保留）。
2. `lookup_phobia(roll: int) -> dict`（或等价）；非法 roll 抛错或 400。
3. `resolve_phobia_roll(roll=None, entry=None, rng=None, queue=None, *, auto=False)`：  
   - 无指定时引擎 `draw(100)`；可用 `queue` 固定出目；  
   - 返回 `phobia_roll` / `phobia_id` / `phobia_summary`（字段名可微调，但须稳定且写入 AGENT）。
4. 与 insight 挂钩：当 `needs_phobia_roll` 为真时，调用方能展开；禁止前端/`Math.random` 自造条目编号。

### G3. 表Ⅹ躁狂 D100

1. 同 G2，完整 1–100。
2. `lookup_mania` / `resolve_mania_roll` 对称实现。
3. `needs_mania_roll` 为真时可展开。

### G4. API + 自检 + 文档

1. API（名称可微调，须在 AGENT/README 一致），建议：
   - 扩展 `InsightIn`：`symptom_table` 或 `mode=instant|summary`；可选 `expand_tables: bool = False`。
   - 和/或 `POST /api/rules/sanity/phobia`、`POST /api/rules/sanity/mania`（body：`roll`/`entry`/`seed`/`queue`）。
2. 新建 `backend/scripts/check_sanity_tables.py`（**推荐**）或扩展 `check_combat_sanity.py`：  
   - 表Ⅷ 固定 queue 断言短名；  
   - 表Ⅸ/Ⅹ：`roll=1` 与 `roll=100`（及 `00`→100 若走 draw）命中首尾条目；  
   - 随机抽若干中位编号与原文短名一致；  
   - insight 表Ⅶ 回归仍绿；展开路径下 9/10 带出 `phobia_*` / `mania_*`。
3. 同步 `AGENT.md` + `README.md`（见第 6 节）。

---

## 2. 文件清单（预计会改）

| 路径 | 用途 |
|------|------|
| `backend/app/rules/sanity.py` | G1–G3：表Ⅷ映射、Ⅸ/Ⅹ查表与 resolve；扩展 insight |
| `backend/app/rules/sanity_tables.py`（可选） | 若表数据过长则外置常量，由 sanity 导入 |
| `backend/app/api/rules.py` | Insight 扩展；phobia/mania 路由 |
| `backend/scripts/check_combat_sanity.py` | 更新 9/10「不展开」断言；或保留默认不展开 |
| `backend/scripts/check_sanity_tables.py`（推荐新建） | 表ⅧⅨⅩ专用自检 |
| `AGENT.md` / `README.md` | 强制同步 |
| `资料/rulebook-kb/keeper/08-sanity.md` | **只读真源**，禁止改 |

前端：仅当 API 契约必须时做**最小**类型/调用补丁；禁止大改 UI。

---

## 3. 明确不做（写进实现，禁止顺手做）

- 不定性疯狂**完整疗程** / 入院治疗状态机 / 精神分析「暂时摆脱恐惧躁狂」的技能结算全流程（书有提及；本批**不做**，最多在返回字段注释「可供 KP 引用」）
- 潜在疯狂下「再损失 1 点理智再发作」的自动状态机
- 恐惧症接触时自动 +1 惩罚骰、躁狂沉浸难度升一级的**强制战斗钩子**（可在文档记为再估；本批不改 `combat`）
- 表Ⅷ「遍体鳞伤」自动改 HP、「被窃」自动扣物品/幸运检定写会话
- 自动把恐惧/躁狂写入会话背景栏或永久角色卡字段（返回给调用方即可）
- 战斗轮引擎强制跳过玩家行动（表Ⅶ 扣轮仍只是字段）
- 用户登录 / MySQL / Chroma / `stage` 升级
- 建卡 LLM 顾问、前端大改、战利品、半自动整轮连射专用 UI
- 改硬约束：骰点只走 rules；缺智力出目 pending；出目前 KP 不叙事成败
- 篡改表Ⅶ 1–8 短名或重编号；禁止用表Ⅷ 字典覆盖表Ⅶ

---

## 4. 验收标准（可勾选）

### G1 表Ⅷ

- [ ] 总结模式可得到表Ⅷ 短名（抽测：4→暴力倾向，6→重要之人，2→被窃，3→遍体鳞伤 —— 与表Ⅶ 同编号不同义处必须测到）
- [ ] 9/10 → `needs_phobia_roll` / `needs_mania_roll`
- [ ] 默认表Ⅶ 路径行为与旧自检一致（扣轮仍在）
- [ ] 总结模式 `bout_rounds` 为 `None`（或文档等价约定）且 `hours` 仍由引擎掷

### G2 / G3 百表

- [ ] 表Ⅸ、表Ⅹ 均 100 条；`lookup(1)` 与 `lookup(100)` 与书首尾一致
- [ ] `draw(100)` / `queue` 可固定出目；`00` 映射 100 与 dice 层一致
- [ ] 显式 `entry`/`roll` 指定时不另掷；非法值有明确错误

### G4 API 与回归

- [ ] HTTP 可走通 insight（含 summary）与 phobia/mania（或 expand 参数）
- [ ] 自检全绿：

```powershell
cd C:\Users\LENOVO\Desktop\AI-Projects\COC\backend
.\.venv\Scripts\python.exe scripts\check_rules_core.py
.\.venv\Scripts\python.exe scripts\check_combat_sanity.py
.\.venv\Scripts\python.exe scripts\check_sanity_tables.py
.\.venv\Scripts\python.exe scripts\check_kp.py
```

（若未改图且时间紧，`check_kp.py` 至少确认 pending 契约未破；改了 `game.py` 则必须绿。）

---

## 5. 硬约束提醒（违反即回滚）

1. 骰点与数值结算**只走** `backend/app/rules/{dice,sanity,...}.py`；禁止 LLM/前端/`Math.random`/图节点编造出目、症状编号、恐惧/躁狂条目。
2. 玩家智力检定**缺出目只返回 pending**；出目前 KP 不得叙事成败。
3. 临时疯狂的 **1D10 小时、1D10 扣轮（表Ⅶ）、1D10 表Ⅶ/Ⅷ 症状骰、恐惧/躁狂 D100** 一律由引擎掷（或由调用方经 `queue`/`click` 交给引擎），调用方不得伪造。
4. 表数据以 `keeper/08` 为准；条目数必须为 100+100；禁止「简化成几十条」。
5. 完成本批后必须同步 `AGENT.md` 与 `README.md`。
6. 用户未要求则不要 `git push` / 改 git config / `--force`。

---

## 6. 做完后同步文档（强制）

同时改 `AGENT.md` 与 `README.md`，口径一致：

- **当前状态 / 已完成**：写明表Ⅷ总结症状、表Ⅸ恐惧 D100、表Ⅹ躁狂 D100 已落地；复用 `needs_phobia_roll` / `needs_mania_roll`；默认/展开路径写清。
- **未接 / 再估**：去掉「表ⅧⅨⅩ」；保留不定性疯狂疗程、登录/MySQL/Chroma、恐惧躁狂的战斗惩罚自动钩子、表Ⅷ副作用自动改 HP/物品等。
- **规则口径**：区分表Ⅶ即时 vs 表Ⅷ总结；D100 出目 N=条目 N。
- **主要 API**：insight 的 `symptom_table`/`mode`/`expand_tables`；phobia/mania 路由与返回字段。
- **自检**：写上 `check_sanity_tables.py`（或扩展后的 check 名）与通过条件。
- **硬约束**：引擎掷恐惧/躁狂 D100；不自动跳过战斗轮；不自动改会话物品/HP。

---

## 7. 实施顺序与收尾

1. 只读本提示词 + `sanity.py` + `keeper/08` 表Ⅶ/Ⅷ/Ⅸ/Ⅹ段 + 现有 `check_combat_sanity.py` 洞察段，确认命名后再改代码。
2. **G1 → G2 → G3 → G4**；每步跑自检。
3. 转录表Ⅸ/Ⅹ时建议用脚本从 `keeper/08` 解析 `N)` 条目生成 Python 字典，再人工抽查首尾与若干中位，避免手抄错号。
4. 全绿后同步两份文档。
5. 用中文向用户汇报：改了哪些文件、自检命令与结果、确认复用了 `needs_*` 字段、确认未越界（疗程/登录库/自动扣 HP/前端大改）。

成功标准：G1–G4 均有可勾选验收点；不做边界清楚；自检全绿；`AGENT.md`+`README.md` 已同步。
