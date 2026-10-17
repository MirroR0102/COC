# AGENT.md — 后续智能体唯一入口

新对话请**只读本文件**即可接着干活，不必先通读全仓，也不必依赖 `README.md` 里的智能体段落。

- 人类文档：`README.md`（项目介绍、启动、API 摘要）
- 智能体文档：本文件（约束、改哪里、待办、自检、收尾）
- 仓库：https://github.com/MirroR0102/COC ，默认分支 `main`
- 本机：后端 `127.0.0.1:8000`，前端 `http://localhost:5173`，API 文档 `/docs`
- 工作区以 `COC` 仓库为准（不要在并列的 langchain 笔记目录里改本项目）
- Cursor 用 `.cursor/rules/agent.mdc`（alwaysApply）把本文件设为新对话必读；不要另写一份 `AGENTS.md` 以免分叉

---

## 强制：用户任务完成后必须同步两份文档

**每完成一项用户明确要求的工作，必须同时修改 `AGENT.md` 与 `README.md`。** 禁止只改其中一个。这是硬约束，不是建议。

收尾检查（完成功能 / 修 bug / 改流程之后、准备告诉用户「做完了」之前）：

1. **`AGENT.md`（本文件）**
   - 勾选或改写「当前待办 / 已完成」
   - 若改了骰点、图节点、API、标记、自检脚本：更新对应章节
   - 若新增硬约束或回归点：写入「硬约束」
2. **`README.md`**
   - 人类能看见的能力摘要、待办、启动方式、架构/API 若有变，必须同步
   - 目录结构里若新增人类需要知道的入口文件，补一行
3. **口径一致**：两份文件对「谁掷骰、待办还剩什么、主要 API」不得互相矛盾
4. **即使对外行为没变**（纯重构、修脚本类型、文案）：也要在两份文件各留一句准确状态（例如待办未变、已完成摘要仍成立），不能假装没发生过文档义务

未同步这两份文件，视为任务未完成。

---

## 项目方向

整仓已推倒。2026-10-17 清空旧 `backend/`、`frontend/`，重建为可启动的骨架。`资料/`（含 `rulebook-text/`、`rulebook-kb/`）保留，未改规则正文。

规则真源 = `资料/rulebook-kb/`（keeper + investigator）。数值结算只走 `backend/app/rules/*`。d100、技能检定、建卡派生值、职业技能点、战斗和理智损失已经落地。KP 图会在玩家出目之后叙事。会话是本地 JSON，不是数据库。剧本是仓库里的原创短篇，只提供开场和场景，不代替检定。

### 当前状态（2026-10-17）

- **M0 骨架已落地**：FastAPI `127.0.0.1:8000`，React `http://localhost:5173`，`GET /api/health`。健康检查的 `stage` 仍是 `skeleton`。
- **M1 规则侧已落地**：检定、建卡派生、职业技能点、战斗、理智。自检 `scripts/check_rules_core.py`、`scripts/check_occupations.py`、`scripts/check_combat_sanity.py`。
- **M2 KP 图已落地**：LangGraph。行动若要检定，先 `pending_roll`，玩家提交出目或点掷后才结算并叙事。自检 `scripts/check_kp.py`。
- **M3 UI 已落地**：大厅读健康检查；建卡向导走属性、派生、职业技能和确认；跑团对话流在 `pending_roll` 后等玩家点「掷骰」。浏览器里走过大厅、合法技能提交、非法点数 400、技能先暂停再出目。
- **M4 检索已接入叙事**：`GET /api/knowledge/search` 与 `POST /api/knowledge/ask` 仍只返回摘录。结算完成、没有 `pending` 时，`narrate` 再按行动种类检索 keeper 章节，最多两条短摘录。默认是固定句加引用；`llm=true` 且有密钥时，模型只能根据已结算结果和这些摘录改写。待掷不检索。目录缺失或检索失败时退回原来的固定句。自检 `scripts/check_knowledge.py`、`scripts/check_kp_knowledge.py`。
- **轻量存档已落地**：`backend/data/sessions/*.json`。可创建、读取、改备注、整场克隆、只克隆角色、删除。不存在的 id 返回 404。`PUT` 不能改高生命、魔法、理智或技能。带 `session_id` 的 `POST /api/game/act` 只把引擎已经给出的待掷和体征写回。自检 `scripts/check_sessions.py`。
- **剧本选择已落地**：`backend/scenarios/*.md` 是可提交的原创短篇，不是市售模组。大厅可选本并写入会话的 `scenario_id`；跑团可读取开场摘录。不存在的剧本 id 返回 404。未知剧本号不能写入会话。自检 `scripts/check_scenarios.py`。
- **规则底稿仍在**：`资料/rulebook-text/` 全文 + `资料/rulebook-kb/` 章节切块。
- **奖励骰与惩罚骰已落地**：对照 `keeper/05` 第 5.8 节。一枚奖励与一枚惩罚抵消；净奖励在额外十位里取较低结果，净惩罚取较高结果。`00` 先读成 100 再比较。自检 `scripts/check_bonus_penalty.py`。
- **战技已落地**：对照 `keeper/06` 第 6.3 节和附录战技摘要。体格每低 1 级加 1 枚惩罚骰，低 3 级或更多则无法发动。成功等级比较与近战相同。缴械、击倒、抱摔、拖拽只改状态，不另造伤害；反击成功仍按普通近战伤害结算。撞落、推出窗外、吸取属性、寡不敌众、持续伤害尚未实现。自检 `scripts/check_maneuver.py`。
- **未接**：MySQL、Chroma、用户登录、寡不敌众、掩体。健康检查的 `stage` 仍是 `skeleton`。建卡摘要仍会写浏览器 `sessionStorage`（键 `coc-investigator-draft`），确认页还可以另存为会话。默认叙事是固定句子，结算后可附最多两条短摘录；只有请求里 `llm=true` 且配了密钥，才会让模型改写已经结算的结果。读开场不调用模型，也不检索。
- 本地 `backend/.env` 在清空时备份并放回；规则引擎不靠它出目。

### 规则真源

| 优先级 | 路径 | 用途 |
| --- | --- | --- |
| 主源全文 | `资料/rulebook-text/守秘人.txt`、`调查员.txt` | 校验与全文检索 |
| 主源切块 | `资料/rulebook-kb/keeper/`、`investigator/` | 按章对照实现；见该目录 `README.md` / `MANIFEST.md` |
| 仅对照 | 同目录《基础规则》《快速启动》《第三稿》 | **不作**唯一真源 |

以上汉化稿为**社群学习交流底稿，仅本地使用**；勿提交公开仓库、勿再分发。`资料/` 已写入 `.gitignore`。

重做时：数值结算仍须由确定性规则引擎完成；条文叙述可检索 `rulebook-kb`，**禁止**让 LLM 发明骰点或与主源冲突的规则。

### 已落地的规则口径

对照 `keeper/05-game-system.md` 与 `keeper/03-creating-investigator.md`。调查员手册第三章写明属性公式在规则书里，不另算一套。

- d100：十位、个位各 0–9，`00` 读作 100。
- 六级：大成功 = 01；极难 ≤ 五分之一；困难 ≤ 半值；常规 ≤ 技能或属性值；其余为失败。半值、五分之一向下取整。
- 大失败看这次检定需要骰出的上限。上限 ≥ 50 只有 100；上限 < 50 则 96–100。困难/极难会先把上限降到半值或五分之一。
- 01 先于大失败。技能 100 掷出 100 仍是大失败。
- 属性：STR / CON / DEX / APP / POW = 3D6×5；SIZ / INT / EDU = (2D6+6)×5；LUCK = 3D6×5。15–19 岁幸运骰两次取高。
- 派生：HP = (CON+SIZ)//10；MP = POW//5；初始理智 = POW（只是建卡数字）；兴趣点 = INT×2；母语 = EDU。伤害加值与体格查力量+体型表，524 之后每满 80（不足按 80）再 +1D6、体格 +1。移动：力量与敏捷都小于体型为 7，都大于为 9，其余为 8，再减年龄。
- 教育增强：1D100 大于当前教育才加 1D10，上限 99。体能池由调用方分配，引擎不替玩家挑属性。
- 哈维例子里「教育 84 的半值写成 41」「力量+体型合计 80」与规则句不符。84 的半值按向下取整和速查表都是 42；20+80=100，伤害加值 0、体格 0。实现跟规则句和表。
- 战斗顺序：敏捷从高到低；持平则格斗技能高者先。准备开火的枪在排序时敏捷 +50。
- 近战：反击平手算攻击方命中，但双方都失败则谁也不受伤。闪避平手算躲开。无法闪避或反击时，只有大失败失手。书中的招架/挡开就是反击，没有单独的格挡技能。
- 极限伤害只出现在攻击者自己回合的攻击上，反击不取最大伤害。极难成功或大成功：非贯穿武器取满伤害骰和伤害加值；贯穿武器再加一枚武器伤害骰。枪械不加伤害加值。超射程只有大成功才贯穿。
- 护甲先减伤害，最少到 0。单次伤害大于等于最大生命值的一半（15 点生命则 8 点起）是重伤并倒地，还要体质检定以免昏迷。大于最大生命值即死。等于最大生命值是重伤而不是即死。轻伤把生命打到 0 只昏迷，不濒死，也不记负数。
- 已有重伤再被打到 0 点才濒死。倒下的那一轮结束时不做体质维持，从下一轮结束起每轮一次，失败即死。急救成功得到 1 点临时生命并稳定，不因此发动攻击。未稳定的濒死不能直接用医学。
- 理智：成功损失取斜线左侧，失败取右侧，大失败取失败项的最大值。一次损失达到 5 点且理智仍大于 0，才进入临时疯狂门槛；智力检定成功才真正临时疯狂（1D10 小时由引擎掷），失败则压抑记忆。一日内损失达到起始理智的五分之一是不定性疯狂。理智到 0 是永久性疯狂。
- 本职技能点按职业公式计算。常见是教育×4，或教育×2 再加一项属性×2；公式里的「或」由调用方指定，不能改投别的属性。兴趣点 = 智力×2。
- 点数加在 keeper/04 的技能底值上，建卡合计不超过 99。母语底值是教育，闪避底值是敏捷的一半，信用评级从 0 起，最终必须落在该职业给出的范围内。创建时不能把点数投入克苏鲁神话。
- 本职点只能进本职技能（含社交、自选、专攻名额）和信用评级。兴趣点可以进除克苏鲁神话外的任何技能，包括本职技能。没花完的点数不保留；少花会在结果里报出，多花、投错技能、超过 99、信用出界都会拒绝。
- 格斗和射击不写专攻就不能加点。职业只列了「格斗」或「射击」时，可以选多个专攻。其他类属（艺术、科学、外语、生存、驾驶）一条名额对应一个专攻。
- 哈维例子在信用评级上写了 41 点，但同一章记者的范围是 9–30。引擎跟职业范围，不跟那句举例。
- 奖励骰与惩罚骰：额外十位。奖励取较低的百分结果，惩罚取较高的。`00` 等于 100，是较差的结果。一枚奖励与一枚惩罚抵消。连射把第三枚惩罚改成提高难度，这一条仍未做成通用规则。
- 战技先比体格。发动方体格比目标低 1 级承受 1 枚惩罚骰，低 2 级承受 2 枚，低 3 级或更多则不能发动。体格相同或更高不加惩罚。闪避平手算躲开；反击或战技回击平手算发动方的战技成功。战技成功默认不造成伤害。对方用普通反击取胜时，伤害仍走近战，且反击不取极限伤害。
- 已实现的战技效果：缴械、击倒、抱摔、拖拽。未实现：撞落、推出窗外、吸取属性、寡不敌众、持续伤害，以及掩体和疯狂症状表。脱离近战按书是花费行动，没有单独的逃离检定。
- KP 图先结算再叙事。事件依次可以是 `pending_roll`、`roll`、`vitals`、`narration`、`done`。`narration` 可带 `refs`，每条只是章节名和短摘录。出目前没有 `narration`，也不检索，也不在事件里写成败。不使用 `[[SAN]]` / `[[MOB]]`，数值放在这些事件里。
- 条文检索只读本地 Markdown，不代替检定。目录、附录、怪物表和模组里的重复词会降权，规则章优先。KP 叙事最多引用两条，检索失败就只说固定句。
- 示范剧本只提供开场、场景和检定提示。提示不会自动掷骰，也不会规定伤害或理智损失。

## 硬约束（违反即视为回归）

1. **骰点与数值结算只走** `backend/app/rules/{dice,combat,sanity,creation,skills,occupations}.py`。禁止 LLM、前端 `Math.random` 或图节点编造出目、伤害、理智损失、技能点。
2. **玩家骰必须先有出目再结算**：攻击、闪避、反击、战技、射击、急救、医学、理智检定、临时疯狂的智力检定、技能检定，没给出目就只返回 `pending` / `pending_roll`。点掷是 `click=true`，由引擎按净奖励或净惩罚掷十位，不是模型编的。出目前 KP 不得叙述成败。
3. 敌人攻击骰、全部伤害骰、重伤体质检定、濒死体质维持、理智损失骰、临时疯狂的 1D10 小时，由引擎掷。
4. KP 叙事走 `backend/app/graph/game.py` 的 LangGraph。节点是 `play` 然后才是 `narrate`。有 `pending` 时图在 `play` 结束，不进入叙事，也不检索。
5. 不使用 `[[SAN]]` / `[[MOB]]`。玩家可见的机制信息只在 SSE 事件里：`pending_roll`、`roll`、`vitals`、`narration`、`done`。`narration.refs` 只放章节摘录，不另造出目或数值。
6. 濒死只做体质维持和急救/医学。急救成功不会生成一次反击或新的攻击。临时疯狂扣轮仍未做。生命回复不能靠存档接口加血，只能由规则回合写回引擎已经算出的体征。
7. 条文检索不得产生出目、伤害、理智损失或技能点。模型若参与，只能复述已经检索到的摘录，或改写规则引擎已经结算的叙事。
8. 勿提交：`.env`、`资料/`、`backend/.venv`、`backend/data/sessions/`、`backend/knowledge/private/`、密钥。
9. 用户未明确要求时：**不要** `git push`、不要改 git config、不要 `--force`。
10. 用户说「提交」通常指 **本地 commit**；「上传 / 推送」才 `git push`。
11. **完成本次用户要求后，同步更新 `AGENT.md` 与 `README.md`（见上文）。**

---

## 改哪里

| 目标 | 优先打开 |
| --- | --- |
| 服务入口 / CORS | `backend/app/main.py`、`backend/app/config.py` |
| HTTP 健康检查 | `backend/app/api/routes.py` |
| 规则 HTTP | `backend/app/api/rules.py`（只转发规则模块） |
| KP HTTP | `backend/app/api/game.py`（SSE，不在这里结算） |
| 检定 / 伤害骰式 | `backend/app/rules/dice.py` |
| 建卡骰与派生值 | `backend/app/rules/creation.py` |
| 技能底值 | `backend/app/rules/skills.py` |
| 职业技能点 | `backend/app/rules/occupations.py`（职业表在 `occupations_data.py`） |
| 战斗 | `backend/app/rules/combat.py` |
| 理智 | `backend/app/rules/sanity.py` |
| KP 图 | `backend/app/graph/game.py`（`play` 只结算；`narrate` 在出目之后检索摘录） |
| 条文检索 | `backend/app/knowledge/search.py`、`backend/app/api/knowledge.py` |
| 本地会话 | `backend/app/sessions/store.py`、`backend/app/api/sessions.py` |
| 原创剧本 | `backend/scenarios/*.md`、`backend/app/scenarios/loader.py`、`backend/app/api/scenarios.py` |
| 规则真源 | `资料/rulebook-kb/keeper/03`、`04`、`05`、`06`、`08`；`investigator/04` |
| 大厅 / 建卡 / 跑团 / 检索 / 剧本 | `frontend/src/pages/{Lobby,Create,Game,Rules,Scenarios}.tsx` |
| 前端组件与主题 | `frontend/src/components/ui.tsx`、`frontend/src/styles/theme.css` |
| 建卡行模型 | `frontend/src/create/model.ts` |
| 前端 API | `frontend/src/api/client.ts`（规则请求与 SSE 解析） |
| 自检 | `backend/scripts/check_skeleton.py`、`check_rules_core.py`、`check_bonus_penalty.py`、`check_combat_sanity.py`、`check_maneuver.py`、`check_kp.py`、`check_kp_knowledge.py`、`check_sessions.py`、`check_scenarios.py` |

---

## 建议工作流

1. 改骰点或建卡 → `check_rules_core.py`。改奖励骰或惩罚骰 → `check_bonus_penalty.py`。改职业技能点 → `check_occupations.py`。改战斗或理智 → `check_combat_sanity.py`。改战技 → `check_maneuver.py`。改 KP 图 → `check_kp.py`。改叙事检索 → `check_kp_knowledge.py`。改检索本身 → `check_knowledge.py`。改会话 → `check_sessions.py`。改剧本目录 → `check_scenarios.py`。改健康检查再跑 `check_skeleton.py`。都在 `backend/` 下用 `.venv\Scripts\python.exe scripts\...`。
2. 改前端 → `npm.cmd run dev`，打开大厅看 `/api/health`；有浏览器时要点过大厅、建卡、检索、跑团。
3. MySQL / Chroma 仍不要装回来凑数。LangGraph 已经是 KP 图的依赖。默认不要为了自检去调用外网模型。
4. 提交前：`git status`；**先同步 `AGENT.md` + `README.md`**。确认没有把 `资料/` 或 `.env` 加进暂存区。
5. 推 GitHub 仅当用户明确要求；若 443 失败，走本机代理（常见 `127.0.0.1:7892`），不要改全局 git config。

Windows / PowerShell：用 `backend\.venv\Scripts\python.exe`，不要用系统 `python`。前端必须用 `npm.cmd`，不要用 `npm`（ExecutionPolicy Restricted）。

**8000 只能有一份后端。** 排查：`netstat -ano | findstr :8000`，只留当前这次 `run.py`。

---

## 重建里程碑

- [x] **M0 骨架**：清空 backend/frontend；FastAPI + React 可启动；`GET /` 与 `GET /api/health`；KP 图只占位
- [x] **M1 最小闭环**：d100、技能检定六级、建卡属性骰与派生值（`keeper/05`、`keeper/03`）
- [x] **M1 规则侧**：`keeper/06` 战斗、`keeper/08` 理智。玩家检定先暂停再结算；敌人攻击、伤害和濒死维持由引擎掷。仍无 KP 图
- [x] **职业技能分配**：对照 `investigator/04` 与 `keeper/03`、`keeper/04`。自检 `check_occupations.py`
- [x] **M2 KP 图**：LangGraph。`pending_roll` 之后才叙事。不使用 `[[SAN]]` / `[[MOB]]`，机制放在 SSE 事件里
- [x] **M3 UI**：大厅、建卡向导、跑团对话流。掷骰按钮对应 `pending_roll`，不自动替玩家点骰
- [x] **M4 检索**：本地关键词检索 `资料/rulebook-kb/`。结算后的叙事可引用短摘录。待掷不检索，摘录不改数值
- [x] **补强 · 存档**：本地 JSON 会话。整场克隆、角色快照克隆、删除缺失 id 返回 404
- [x] **补强 · 剧本**：原创短篇目录。可选本写入 `scenario_id`，跑团可读开场。缺失 id 返回 404
- [x] **补强 · 奖励骰与惩罚骰**：净骰取高或取低。`00` 读作 100 后再比较
- [x] **补强 · 战技**：体格惩罚、成功等级比较、缴械/击倒/抱摔/拖拽。不另造伤害
- [ ] **再估**：战利品、不定性疯狂疗程、用户登录、寡不敌众、掩体

## 已完成（摘要）

- **规则知识库**：`资料/rulebook-text/` 全文抽取 + `资料/rulebook-kb/` 章节切块（守秘人 17 文件 / 调查员 11 文件）
- **M0 骨架（2026-10-17）**：旧 backend/frontend 已删除；新服务可启动；健康检查能看见规则库目录在磁盘上
- **规则最小闭环（2026-10-17）**：d100、六级检定、属性掷骰、年龄调整与派生值
- **战斗与理智（2026-10-17）**：轮次、近战对抗、射击、护甲、重伤/昏迷/濒死、理智损失与临时疯狂门槛
- **职业技能点（2026-10-17）**：本职公式、兴趣点、信用范围、技能上限、母语与闪避底值
- **M2 KP 图（2026-10-17）**：未掷返回 `pending_roll`，掷后结算再叙事
- **M3 UI（2026-10-17）**：大厅、建卡四步、跑团行动面板。叙事只展示 SSE 的 `narration` / `roll` / `vitals`
- **M4 检索（2026-10-17）**：关键词检索章节摘录。`stage` 仍为 `skeleton`，健康检查另报 `knowledge`。叙事在结算后引用最多两条短摘录；待掷不查书
- **轻量存档（2026-10-17）**：JSON 会话。不登录、不用 MySQL。`PUT` 不改生命；回合写回只接受引擎体征
- **剧本选择（2026-10-17）**：两篇原创短篇。大厅写入会话；`opening=true` 只摘开场，不掷骰
- **奖励骰、惩罚骰与战技（2026-10-17）**：净十位由引擎选取。战技成功只改缴械、倒地、压制或拖拽；撞落等效果明确未实现

---

## 架构（当前）

```
浏览器 http://localhost:5173
  → Vite 代理 /api
  → GET /api/health          进程与规则库目录
  → POST /api/rules/roll     引擎掷 d100；可带净奖励或净惩罚
  → POST /api/rules/check    已有出目或骰面 → 六级成败（不在判定时另掷）
  → POST /api/rules/derive   已有属性 → 派生值
  → POST /api/rules/characteristics   引擎掷属性
  → POST /api/rules/combat/melee|maneuver|shot|first-aid
       玩家缺出目 → pending；出目到齐后才结算。战技成功不另造伤害
  → POST /api/rules/sanity        理智检定与损失
  → POST /api/rules/sanity/insight  临时疯狂的智力检定
  → GET  /api/rules/occupations  职业公式、信用范围、本职技能名额
  → POST /api/rules/skills        提交本职点与兴趣点，非法分配返回 400
  → GET  /api/knowledge/search    本地章节摘录，不结算
  → POST /api/knowledge/ask       默认固定摘要；llm=true 才根据摘录归纳
  → POST /api/game/act            SSE：pending_roll / roll / vitals / narration / done
       narration 可带 refs。检索不改 resolution
       可选 session_id：只把上述事件写回 JSON，不在存档层重算
  → /api/sessions                 本地 JSON 会话：创建、列表、详情、改备注、克隆、删除
  → GET  /api/scenarios           原创短篇目录
  → GET  /api/scenarios/{id}      正文。不存在返回 404
```

`/api/game/act` 是 KP 回合。同一个行动要自己把上一次带回的 `attacker_roll` 再提交。会话文件在 `backend/data/sessions/`，已 gitignore。没有登录，也没有 MySQL。剧本是 `backend/scenarios/` 里的原创短篇；`opening=true` 只把开场摘进叙事，不结算检定。

克隆有两种：`scope=full` 带走待掷和记录；`scope=investigator` 只留角色快照，清掉进行中的回合。

---

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 服务名、`stage=skeleton`、文档与健康检查入口 |
| GET | `/api/health` | `status` / `stage=skeleton` / llm / mysql / chroma / rulebook 目录是否存在 / `knowledge.ready` 与文件数 |
| POST | `/api/rules/derive` | STR…EDU，可选 `LUCK` 与 `age`。返回半值、五分之一、HP、MP、初始理智、伤害加值、体格、MOV、兴趣点、母语 |
| POST | `/api/rules/characteristics` | 可选 `seed`、`luck_rolls`（1 或 2）。返回属性骰明细 |
| POST | `/api/rules/combat/order` | 按敏捷、格斗技能和准备开火排序 |
| POST | `/api/rules/roll` | 可选 `seed`、`bonus_dice`、`penalty_dice`、`queue`（0–9 的个位再加各个十位）。无奖罚时仍是普通 d100 |
| POST | `/api/rules/check` | `value`、`roll` 或 `ones`+`tens_dice`，可选 `difficulty` 与奖罚骰。有骰面时由引擎选十位，再判六级 |
| POST | `/api/rules/combat/melee` | `response` 为反击 / 闪避 / 无。玩家缺 `attacker_roll` 或 `defender_roll` 时返回 `pending` |
| POST | `/api/rules/combat/maneuver` | `effect` 为缴械 / 击倒 / 抱摔 / 拖拽，或未实现的名字。缺出目时 `pending`，并带回净骰。体格差达到 3 级直接返回无法发动。成功不另造伤害 |
| POST | `/api/rules/combat/shot` | 射击。难度常规 / 困难 / 极难。玩家缺 `roll` 时暂停 |
| POST | `/api/rules/combat/first-aid` | 急救。濒死时稳定为 1 点生命，不生成攻击 |
| POST | `/api/rules/sanity` | `success` / `failure` 形如 `0`、`1D6`、`1D4+1`。大失败取失败项最大值 |
| POST | `/api/rules/sanity/insight` | 智力检定成功才临时疯狂，并给出引擎掷的 1D10 小时 |
| GET | `/api/rules/occupations` | 可选 `source=keeper` 或 `investigator`。返回公式、信用范围和技能名额 |
| POST | `/api/rules/skills` | `occupation` 可用 id（如 `keeper/记者`）或唯一中文名。`occupation_points` / `interest_points` 是技能名到点数。非法分配 400 |
| POST | `/api/game/act` | `text/event-stream`。`kind` 为 skill / melee / maneuver / shot / first_aid / medicine / sanity / insight / talk。缺出目时只有 `pending_roll` 和 `done`，不检索。`click=true` 由引擎掷玩家的 d100；若带了奖励骰或惩罚骰，按净骰取十位。结算后的 `narration` 可带最多两条 `refs`。默认固定句加引用；`llm=true` 且有密钥时，模型只根据 resolution 和摘录改写。目录缺失时仍是固定句。可选 `session_id`：回合后把待掷和体征写入该会话。`opening=true` 时，若会话已有剧本，用开场摘录替换交谈句子，并且不调用模型、不检索 |
| POST | `/api/sessions` | 创建。请求体可带建卡结果。当前生命不能高于最大生命 |
| GET | `/api/sessions` | 列表摘要：id、名称、更新时间、是否待掷、生命、理智 |
| GET | `/api/sessions/{id}` | 详情。不存在返回 404 |
| PUT | `/api/sessions/{id}` | 可改名称、备注、剧本号、待掷。剧本号必须在目录里，或传空以清空。不能改高或重写生命、魔法、理智、属性和技能。不存在返回 404 |
| POST | `/api/sessions/{id}/clone` | `scope=full` 整场深拷贝；`scope=investigator` 只克隆角色并清空记录与待掷 |
| DELETE | `/api/sessions/{id}` | 成功 204。不存在返回 404 |
| GET | `/api/scenarios` | 原创短篇列表：id、标题、时代、简介、标签 |
| GET | `/api/scenarios/{id}` | 详情含正文。不存在或 id 不合法时返回 404 |
| GET | `/api/knowledge/search` | `q`、`limit`、`source=keeper\|investigator\|all`。返回 path、章节、标题、分数和摘录。目录缺失时 `ready=false` 且结果为空，不崩溃 |
| POST | `/api/knowledge/ask` | 先检索。`llm` 默认 false，只返回固定摘要和引用。`llm=true` 且有密钥时，模型只能根据摘录复述；无密钥不会假装已调用 |
| GET | `/docs` | FastAPI 自动文档 |

没有用户登录，也没有 MySQL。示范剧本是原创教学短篇，不是官方模组全文。玩家战斗和理智检定不在接口里自己补骰，除非请求写了 `click=true`。默认叙事不连模型。存档不负责加血。剧本正文不负责结算。

---

## 技术栈与目录

| 层 | 现在 | 以后 |
| --- | --- | --- |
| HTTP | FastAPI + Uvicorn | 同左 |
| 前端 | React 18 + Vite + TS + React Router | 同左 |
| 规则 | d100、检定、建卡、职业技能点、战斗、理智 | 同左 |
| 编排 | LangGraph：`play` 结算，`narrate` 只在出目之后 | 同左 |
| LLM | 默认固定句子；`llm=true` 且有密钥时只改写已结算叙事 | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 存储 | 本地 JSON 会话（`backend/data/sessions/`，不提交） | MySQL + Chroma |

```
COC/
├── AGENT.md                  # 本文件
├── README.md                 # 人类入口
├── 资料/                     # 本地保留；gitignore
│   ├── rulebook-text/
│   └── rulebook-kb/          # 主源：keeper + investigator
├── backend/
│   ├── app/main.py           # FastAPI
│   ├── app/api/routes.py     # /api/health
│   ├── app/api/rules.py      # 规则 HTTP，只转发
│   ├── app/api/game.py       # KP 回合 SSE
│   ├── app/api/knowledge.py  # 条文检索 HTTP
│   ├── app/knowledge/search.py
│   ├── app/sessions/store.py # 本地 JSON 会话
│   ├── app/api/sessions.py
│   ├── app/scenarios/loader.py
│   ├── app/api/scenarios.py
│   ├── scenarios/            # 原创短篇，可提交
│   ├── data/sessions/        # 运行时会话，gitignore
│   ├── app/rules/            # dice · creation · skills · occupations · combat · sanity
│   ├── app/graph/game.py     # LangGraph：先结算，后叙事。检索只进 narrate
│   ├── scripts/check_skeleton.py
│   ├── scripts/check_rules_core.py
│   ├── scripts/check_occupations.py
│   ├── scripts/check_combat_sanity.py
│   ├── scripts/check_kp.py
│   ├── scripts/check_kp_knowledge.py
│   ├── scripts/check_knowledge.py
│   ├── scripts/check_sessions.py
│   ├── scripts/check_bonus_penalty.py
│   ├── scripts/check_maneuver.py
│   ├── scripts/check_scenarios.py
│   ├── scripts/gen_occupations.py   # 本机有资料/ 时重抽职业表
│   ├── requirements.txt
│   ├── .env                  # 本地密钥（gitignore，骨架不使用）
│   └── run.py                # uvicorn --reload :8000
└── frontend/src/
    ├── pages/                # Lobby · Create · Game · Rules · Scenarios
    ├── components/ui.tsx     # 按钮、输入、步进器、提示
    ├── create/model.ts       # 本职行；摘要键 coc-investigator-draft
    ├── api/client.ts         # 规则请求、SSE、条文检索
    └── styles/theme.css      # 克苏鲁暗色
```

---

## 环境启动（Windows / PowerShell）

后端：

```powershell
cd backend
# 若尚无 venv：
# D:\anaconda\python.exe -m venv .venv
# .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

.venv\Scripts\python.exe run.py
```

前端：

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev
```

不需要 `init_db.py`。MySQL、Chroma 还没接。KP 默认不调用模型。

---

## 自检

在 `backend/` 下：

```powershell
.venv\Scripts\python.exe scripts\check_skeleton.py
```

通过条件：`GET /` 与 `GET /api/health` 为 200，`stage` 为 `skeleton`，守秘人与调查员规则目录都在。

规则闭环：

```powershell
.venv\Scripts\python.exe scripts\check_rules_core.py
```

通过条件：d100 的 `00` 读作 100；六级成败与大失败上限符合 `keeper/05`；哈维的派生值、伤害加值表边界、年龄表和属性骰公式成立。

战斗与理智：

```powershell
.venv\Scripts\python.exe scripts\check_combat_sanity.py
```

通过条件：比尔奇老爹的极难拳击造成 7 点；反击平手由攻击方命中；15 点生命的重伤线是 8；轻伤到 0 只昏迷；濒死维持从下一轮结束开始；急救不生成攻击；食尸鬼理智例子损失 4；一次损失 5 点才进入临时疯狂门槛，且智力检定成功才会疯狂。

职业技能点：

```powershell
.venv\Scripts\python.exe scripts\check_occupations.py
```

通过条件：会计师是教育×4、信用 30–70；记者本职点 336、兴趣点 170；母语底值等于教育，闪避底值是敏捷的一半；信用 41 被拒绝；克苏鲁神话、投错技能、超过 99 都被拒绝。

KP 图：

```powershell
.venv\Scripts\python.exe scripts\check_kp.py
```

通过条件：技能检定、玩家攻击和理智检定在没有出目时只返回 `pending_roll`，且不调用叙事；提交出目或 `click=true` 之后才有 `roll`、`vitals` 和叙事。敌人攻击可以先掷，但在玩家闪避掷出之前不叙述成败。

叙事检索：

```powershell
.venv\Scripts\python.exe scripts\check_kp_knowledge.py
```

通过条件：技能待掷时不调用检索，也没有 `refs`。技能值 55、出目 40 仍是常规成功，叙事里有固定句和至多两条短摘录，且摘录指向 `keeper/05`。规则库目录缺失或检索抛错时，叙事退回「骰子落定，这一下是常规成功。」模型提示词只包含已结算结果和摘录，并写明不得改数字。

剧本目录：

```powershell
.venv\Scripts\python.exe scripts\check_scenarios.py
```

通过条件：列表里有两篇原创短篇；详情含开场与检定提示；不存在的 id 返回 404；未知剧本号不能写入会话；`opening=true` 把开场摘进叙事且不要求掷骰。没有剧本时读开场返回 400。

奖励骰与惩罚骰：

```powershell
.venv\Scripts\python.exe scripts\check_bonus_penalty.py
```

通过条件：个位 4、十位 4 与 2 的奖励取 24；个位 1、十位 2 与 4 的惩罚取 41；一奖励一惩罚只留一个十位；两枚奖励取最低；`00` 先读成 100。技能检定在出目前只返回净骰，点掷后才叙事。

战技：

```powershell
.venv\Scripts\python.exe scripts\check_maneuver.py
```

通过条件：体格低 1 级是 1 枚惩罚骰，低 3 级不能发动；哈维例子里 12 与 22 取 22，反击方更高成功等级时由反击造成伤害且不取极限；缴械、击倒不改生命；闪避平手不算战技成功；未实现的撞落会给出对抗等级和 unsupported 列表。

---

## Git / 代理

- 远程：`origin` → `https://github.com/MirroR0102/COC.git`，主分支 `main`
- 用户未要求 push 时，本地可以超前 origin 多个 commit
- 直连 443 失败时（不要改全局 git config）：

```powershell
$env:HTTPS_PROXY="http://127.0.0.1:7892"
git -c http.proxy=http://127.0.0.1:7892 -c https.proxy=http://127.0.0.1:7892 push origin main
```

---

## 设计原则

- 旧实现已删除。不要从 git 历史把整份 `game.py` 或规则引擎贴回来硬修；按 `rulebook-kb` 主源重写。
- 新规则口径先写进 `app/rules/*` 与 check 脚本，再让叙事引用条文。摘录不能改写已经结算的数字。
- 前端暗色主题在 `frontend/src/styles/theme.css`。建卡、跑团和剧本用同一套按钮、卡片和提示。页面不掷骰、不算成败。
- 会话只保存状态。把已有角色的生命改高会被拒绝。剧本只保存 id 和展示用正文，不在存档层重算规则。
- 用户说「提交」= commit；「上传 / 推送」= push。
- **做完用户要求 → 改 `AGENT.md` + `README.md` →（若用户要求）再 commit。**
