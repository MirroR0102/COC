# AGENT.md — 后续智能体唯一入口

新对话请**只读本文件**即可接着干活，不必先通读全仓，也不必依赖 `README.md` 里的智能体段落（已迁出）。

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

## 硬约束（违反即视为回归）

1. **骰点与数值结算只走** `backend/app/rules/*`（dice / combat / sanity / creation），**禁止**让 LLM 编造出目或伤害。
2. **玩家骰必须等点击**：调查技能、战斗中的攻击/闪避/逃离/急救、以及 SAN 检定，都是 `await_roll` → 玩家点按钮 → 规则引擎出目。KP 在出目前不得叙述成败。
3. 敌人攻击骰、伤害骰、濒死体质维持仍由引擎自动掷。
4. KP 叙事用 LangGraph：见 `backend/app/graph/game.py`（图结构 v0.5）。
5. 系统标记由 KP 文本产出、引擎执行：`[[SAN:成功/失败]]` / `[[MOB:...]]` / `[[COMBAT:END]]`；入库与下发前必须剥离，玩家不可见。SAN 标记只宣布检定，出目等玩家点击。
6. 开局用建卡库 `character_id` **克隆**局内副本（`origin=session`）；建卡库列表不含 session 副本。
7. 显式 `session_id` 若存档已删 → **404**，禁止静默新建「复活」空档。
8. 濒死轮只做维持/急救，**禁止**急救成功后自动重开战斗挨打。
9. 临时疯狂轮数在 **router** 扣减（narrate 之前），复杂调查行动可被压制。
10. 勿提交：`.env`、`backend/knowledge/private/`、`.venv`、密钥。
11. 用户未明确要求时：**不要** `git push`、不要改 git config、不要 `--force`。
12. 用户说「提交」通常指 **本地 commit**；「上传 / 推送」才 `git push`。
13. **完成本次用户要求后，同步更新 `AGENT.md` 与 `README.md`（见上文）。**

---

## 改哪里

| 目标 | 优先打开 |
| --- | --- |
| KP 流程 / 标记 / 战斗轮 / 疯狂 / 玩家掷骰暂停 | `backend/app/graph/game.py`、`state.py` |
| 检定 / 建卡公式 / 战斗 / SAN | `backend/app/rules/{dice,creation,combat,sanity}.py` |
| 规则书注入（PDF 到位后自动生效） | `backend/app/rules/rulebook.py`、`backend/knowledge/README.md` |
| HTTP / SSE / 存档 | `backend/app/api/routes.py` |
| 角色 CRUD / 建卡 API | `backend/app/api/{characters,creation}.py`、`backend/app/db/crud.py` |
| 创建智能体 | `backend/app/agents/creation.py` |
| 大厅 / 跑团 UI / 建卡页 | `frontend/src/pages/{Lobby,Game,Create}.tsx` |
| 前端 API 类型与 SSE | `frontend/src/api/client.ts` |
| 掷骰按钮 UI | `frontend/src/components/Dice.tsx`、`frontend/src/styles/theme.css` |
| 自检 | `backend/scripts/check_*.py`、`smoke_test.py` |

---

## 建议工作流

1. 改规则/图节点 → 跑对应 `backend/scripts/check_*.py`（见「自检」）。
2. 改 API/存档 → 必要时 `smoke_test.py`；注意删档 404、克隆隔离。
3. 改前端 → `npm.cmd run dev`，大厅与 `/game/:id` 看 SSE 卡片与侧栏 vitals；有浏览器工具时要实际点过掷骰，而不是只看截图。
4. 提交前：`git status`；**先同步 `AGENT.md` + `README.md`**。
5. 推 GitHub 仅当用户明确要求；若 443 失败，走本机代理（常见 `127.0.0.1:7892`），不要改全局 git config。

Windows / PowerShell：用 `backend\.venv\Scripts\python.exe`，不要用系统 `python`（会缺 langgraph 等）。前端必须用 `npm.cmd`，不要用 `npm`（ExecutionPolicy Restricted）。

**8000 只能有一份后端。** `run.py` 的 reload 有时不会杀掉更早启动的 uvicorn / multiprocessing 子进程，新旧图会同时 `LISTEN` 在 `127.0.0.1:8000`，浏览器打到旧进程时检定会**直接出目、没有掷骰按钮**。排查：`netstat -ano | findstr :8000`，只留当前这次 `run.py`。改 `game.py` 后若现象仍在，先确认端口占用再谈代码。

---

## 当前待办（可接着做）

- [ ] **建卡过程玩家掷骰**：属性生成 / 单属性重掷改为点击按钮出目，而不是后端一次性生成（README 里仍列的下一项）
- [ ] 战利品 / 搜身钩子
- [ ] 不定性疯狂疗程与恢复玩法
- [ ] 用户登录（现统一 demo 用户）
- [ ] 官方规则书 PDF 导入后对照细校武器表 / 疯狂表（接入层已就绪）

## 已完成（摘要，避免重复劳动）

- LangGraph KP + 检定/建卡/战斗/理智引擎 + 规则书接入层
- 玩家点击掷骰：调查技能、战斗攻击/闪避/逃离/急救、SAN 检定（无掷骰动画）
- 局内检定「直接出目」：曾因 8000 被旧 uvicorn 占用（不是图改回自动掷骰）；代码路径仍是 `await_roll` → 点击 → `/game/roll`
- 敌人骰 / 伤害骰 / 濒死体质维持仍由引擎自动
- MySQL 持久化；SSE（`pending_roll` / `roll` / `combat` / `san` / `vitals` / `status` / `delta` / `done`）
- 剧本分层；建卡流程；开局克隆与去重；大厅删档
- 临时疯狂（症状/轮数/行动压制）；濒死急救不重开战斗
- 自检脚本：SAN 不变量断言、战斗脚本按 `GameState` 传递（`fb5593c`）

---

## 架构（跑团一轮）

```
玩家行动
  → POST /api/game/turn/stream
  → LangGraph：router（疯狂扣轮 / 路由）
       ├─ combat（仅濒死体质维持：引擎自动）
       ├─ await_roll（调查/攻击/闪避/逃离/急救：请玩家掷骰）
       └─ narrate → resolve（[[SAN]] 暂停等点击；[[MOB]]/[[COMBAT:END]] 立即执行）
  → POST /api/game/roll/stream
       roll（规则引擎出目）
         ├─ 调查 → narrate → resolve
         ├─ 战斗 → combat（或再 await_roll 请闪避）
         └─ SAN → 结算理智
  → SSE：pending_roll/roll/combat/san/vitals/status/delta/done
```

`pending_roll.kind`：`skill | attack | dodge | flee | first_aid | san`。  
战斗草稿在 `combat["draft"]`（`logs`、`dodge_queue` 等）。未掷骰时新行动返回 **409**。

**角色：** 建卡库（`origin≠session`）→ 开局克隆 session 副本 → 局内 HP/SAN 写副本；删档清副本。

**KP 标记示例：**

```text
[[SAN:1/1D4]]
[[MOB:邪教徒|hp=11|dodge=30|fight=45|dmg=1D4|db=0|armor=0|dex=50]]
[[COMBAT:END]]
```

---

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | llm / mysql / chroma / rulebook |
| GET | `/api/rulebook/status` | 规则书分块与来源 |
| GET/POST/DELETE | `/api/sessions`… | 存档；POST 可带 `character_id` |
| GET | `/api/sessions/{id}` | 含 messages + `game_status` |
| CRUD | `/api/characters`… | 建卡库；占用中不可删 |
| GET | `/api/creation/meta` 等 | 建卡元数据 / 派生值 / 智能体 |
| GET | `/api/scenarios`… | 剧本（无剧透） |
| POST | `/api/game/turn` | 同步一轮；需检定时暂停（`awaiting_roll`） |
| POST | `/api/game/turn/stream` | SSE 一轮 |
| POST | `/api/game/roll` | 玩家点击掷骰（同步） |
| POST | `/api/game/roll/stream` | 玩家点击掷骰（SSE） |

SSE 事件：`start` · `pending_roll` · `roll` · `combat` · `san` · `vitals` · `status` · `delta` · `done` · `error`。

---

## 技术栈与目录

| 层 | 技术 |
| --- | --- |
| 编排 | FastAPI + LangGraph |
| LLM | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 规则 | 纯 Python COC7 引擎 + `rulebook` 条文检索 |
| 存储 | MySQL（业务）+ Chroma（剧本/规则书向量） |
| 前端 | React 18 + Vite + TS + React Router |

```
COC/
├── AGENT.md                  # 本文件（智能体入口）
├── README.md                 # 人类入口
├── backend/
│   ├── app/graph/            # KP 主图 game.py · state.py
│   ├── app/rules/            # dice · combat · sanity · creation · rulebook
│   ├── app/api/              # routes · characters · creation
│   ├── app/agents/           # 建卡智能体
│   ├── scenarios/            # 预置剧本 md
│   ├── knowledge/            # 规则摘要；private/ 勿提交
│   ├── scripts/              # init / import / check_*
│   └── run.py                # uvicorn --reload :8000
└── frontend/src/pages/       # Lobby · Create · Game
```

---

## 环境启动（Windows / PowerShell）

后端：

```powershell
cd backend
.venv\Scripts\python.exe scripts\init_db.py
.venv\Scripts\python.exe run.py
```

`.env`：`OPENAI_API_KEY`（或 `LLM_PROVIDER=ollama`）+ MySQL。自检 `scripts\check_llm.py` / `GET /api/health`。

前端：

```powershell
cd frontend
npm.cmd run dev
```

**剧本：** `backend/scenarios/*.md` → `scripts/import_scenarios.py`；`# KP 专属资料` 之后只进 Chroma。  
**规则书：** `scripts/extract_pdf.py` → `import_rules.py`；详见 `backend/knowledge/README.md`。

---

## 自检脚本（改完先跑）

均在 `backend/` 下：`.venv\Scripts\python.exe scripts\...`

| 脚本 | 覆盖 |
| --- | --- |
| `check_graph_combat.py` | 路由 / 战斗 / 濒死急救 / 疯狂扣轮 / 标记 / 玩家连点掷骰模拟 |
| `check_sanity_combat.py` | SAN 与战斗数值不变量（含 ×200 SAN 不变量） |
| `check_combat_flow.py` | API 级联调：战斗点击掷骰、SAN SSE、技能 409 |
| `check_creation.py` / `check_creation_api.py` | 建卡引擎与 API |
| `check_session_clone.py` | 开局克隆与删档清副本 |
| `check_rules_kb.py` | 规则检索 |
| `smoke_test.py` | health + 存档 + 一轮（需已启动服务；含 `/game/roll`） |
| `cleanup_characters.py` | 清理历史重复/孤儿 session 卡 |
| `test_stream.py` | SSE 事件序列（需已启动服务） |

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

- 小改动、贴现有风格；不做无关重构。
- 前端暗色克苏鲁主题已有，扩展 UI 时复用 `theme.css` / `creation.css`。
- 新规则口径先写进 `app/rules/*` 与 check 脚本，再让 LLM 读 `rulebook` 叙事。
- 用户说「提交」= commit；「上传 / 推送」= push。
- **做完用户要求 → 改 `AGENT.md` + `README.md` →（若用户要求）再 commit。**
