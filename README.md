# 旧日低语 · COC 跑团

网页端克苏鲁跑团（Call of Cthulhu 第七版）：AI 守秘人（KP）主持单人冒险；
玩家在浏览器里建卡、选剧本、行动、检定、战斗与理智结算。

仓库：https://github.com/MirroR0102/COC  
本机默认：后端 `127.0.0.1:8000`，前端 `http://localhost:5173`，API 文档 `/docs`。

---

## 给后续智能体（先读这段）

读完本节即可动手，不必先通读全仓。

### 硬约束（违反即视为回归）

1. **骰点与数值结算只走** `backend/app/rules/*`（dice / combat / sanity / creation），**禁止**让 LLM 编造出目或伤害。
2. **玩家骰必须等点击**：调查技能、战斗中的攻击/闪避/逃离/急救、以及 SAN 检定，都是 `await_roll` → 玩家点按钮 → 规则引擎出目。KP 在出目前不得叙述成败。
3. 敌人攻击骰、伤害骰、濒死体质维持仍由引擎自动掷。
4. KP 叙事用 LangGraph：见 `app/graph/game.py`。
5. 系统标记由 KP 文本产出、引擎执行：`[[SAN:成功/失败]]` / `[[MOB:...]]` / `[[COMBAT:END]]`；入库与下发前必须剥离，玩家不可见。SAN 标记只宣布检定，出目等玩家点击。
6. 开局用建卡库 `character_id` **克隆**局内副本（`origin=session`）；建卡库列表不含 session 副本。
7. 显式 `session_id` 若存档已删 → **404**，禁止静默新建「复活」空档。
8. 濒死轮只做维持/急救，**禁止**急救成功后自动重开战斗挨打。
9. 临时疯狂轮数在 **router** 扣减（narrate 之前），复杂调查行动可被压制。
10. 勿提交：`.env`、`backend/knowledge/private/`、`.venv`、密钥。

### 改哪里

| 目标 | 优先打开 |
| --- | --- |
| KP 流程 / 标记 / 战斗轮 / 疯狂 | `backend/app/graph/game.py`、`state.py` |
| 检定 / 建卡公式 / 战斗 / SAN | `backend/app/rules/{dice,creation,combat,sanity}.py` |
| 规则书注入（PDF 到位后自动生效） | `backend/app/rules/rulebook.py`、`knowledge/README.md` |
| HTTP / SSE / 存档 | `backend/app/api/routes.py` |
| 角色 CRUD / 建卡 API | `backend/app/api/{characters,creation}.py`、`db/crud.py` |
| 创建智能体 | `backend/app/agents/creation.py` |
| 大厅 / 跑团 UI / 建卡页 | `frontend/src/pages/{Lobby,Game,Create}.tsx` |
| 前端 API 类型与 SSE | `frontend/src/api/client.ts` |

### 建议工作流

1. 改规则/图节点 → 跑对应 `scripts/check_*.py`（见下方「自检」）。
2. 改 API/存档 → 必要时 `smoke_test.py`；注意删档 404、克隆隔离。
3. 改前端 → `npm.cmd run dev`，大厅与 `/game/:id` 看 SSE 卡片与侧栏 vitals。
4. 提交前：`git status`；推 GitHub 若 443 失败，走本机代理（常见 `127.0.0.1:7892`）。
5. 用户未明确要求时：**不要**擅自 `git push` / 改 git config。

### 当前待办（可接着做）

- [ ] **建卡过程玩家掷骰**：属性生成 / 单属性重掷改为点击按钮出目，而不是后端一次性生成
- [ ] 战利品 / 搜身钩子
- [ ] 不定性疯狂疗程与恢复玩法
- [ ] 用户登录（现统一 demo 用户）
- [ ] 官方规则书 PDF 导入后对照细校武器表 / 疯狂表（接入层已就绪）

---

## 技术栈

| 层 | 技术 |
| --- | --- |
| 编排 | FastAPI + LangGraph |
| LLM | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 规则 | 纯 Python COC7 引擎 + `rulebook` 条文检索 |
| 存储 | MySQL（业务）+ Chroma（剧本/规则书向量） |
| 前端 | React 18 + Vite + TS + React Router |

## 目录结构

```
COC/
├── README.md                 # 本文件（人类 + 智能体入口）
├── backend/
│   ├── app/
│   │   ├── main.py           # 挂载路由、静态 /uploads
│   │   ├── config.py         # .env
│   │   ├── api/              # routes / characters / creation
│   │   ├── graph/            # KP 主图
│   │   ├── rules/            # 引擎 + rulebook
│   │   ├── agents/           # 建卡智能体
│   │   ├── db/ · models/ · llm/ · vectorstore/ · services/
│   ├── scenarios/            # 预置剧本 md
│   ├── knowledge/            # 规则摘要；private/ 勿提交
│   ├── scripts/              # init / import / check_*
│   ├── .env                  # 本地密钥（gitignore）
│   ├── requirements.txt
│   └── run.py                # uvicorn --reload :8000
└── frontend/
    ├── src/pages/            # Lobby · Create · Game
    ├── src/components/       # Dice · StatBar · creation/*
    ├── src/api/client.ts
    └── vite.config.ts        # /api → :8000
```

---

## 环境启动（Windows / PowerShell）

### 后端

```powershell
cd backend
# 若尚无 venv：
# D:\anaconda\python.exe -m venv .venv
# .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

.venv\Scripts\python.exe scripts\init_db.py    # 幂等建表
.venv\Scripts\python.exe run.py                # http://127.0.0.1:8000
```

`.env` 要点：

- `OPENAI_API_KEY`（DeepSeek 等）；或 `LLM_PROVIDER=ollama`
- MySQL 连接项与项目既有配置一致
- 自检：`scripts\check_llm.py` / `GET /api/health`

### 前端

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev    # http://localhost:5173
```

> 执行策略 Restricted 时必须用 `npm.cmd`，不要用 `npm`。

---

## 架构速览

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

## 剧本 / 规则书

**剧本：** `backend/scenarios/*.md` → `scripts/import_scenarios.py`  
`# KP 专属资料` 之后只进 Chroma，不下发前端。

**规则书：** 数值仍走引擎；条文经 `rulebook.py` 注入建卡与 KP。

```powershell
.venv\Scripts\python.exe scripts\extract_pdf.py path\to\coc7.pdf
.venv\Scripts\python.exe scripts\import_rules.py
# GET /api/rulebook/status
```

详见 `backend/knowledge/README.md`。

---

## 自检脚本（改完先跑）

均在 `backend/` 下，用 `.venv\Scripts\python.exe scripts\...`：

| 脚本 | 覆盖 |
| --- | --- |
| `check_graph_combat.py` | 路由 / 战斗 / 濒死急救 / 疯狂扣轮 / 标记 |
| `check_sanity_combat.py` | SAN 与战斗数值不变量 |
| `check_creation.py` / `check_creation_api.py` | 建卡引擎与 API |
| `check_session_clone.py` | 开局克隆与删档清副本 |
| `check_rules_kb.py` | 规则检索 |
| `smoke_test.py` | health + 存档 + 一轮（需服务与依赖） |
| `cleanup_characters.py` | 清理历史重复/孤儿 session 卡 |
| `test_stream.py` | SSE 事件序列 |

---

## Git / 代理（本机常见坑）

- 远程：`origin` → `https://github.com/MirroR0102/COC.git`，主分支 `main`。
- 直连 GitHub 443 失败时，系统代理多为 `127.0.0.1:7892`；**不要改全局 git config**，单次推送示例：

```powershell
$env:HTTPS_PROXY="http://127.0.0.1:7892"
git -c http.proxy=http://127.0.0.1:7892 -c https.proxy=http://127.0.0.1:7892 push origin main
```

---

## 已完成能力（摘要）

- LangGraph KP + 检定/建卡/战斗/理智引擎 + 规则书接入层  
- 玩家点击掷骰：调查技能、战斗攻击/闪避/逃离/急救、SAN 检定  
- 敌人骰 / 伤害骰 / 濒死体质维持仍由引擎自动  
- MySQL 持久化；SSE（pending_roll/combat/san/vitals/status）  
- 剧本分层；建卡流程；开局克隆与去重；大厅删档  
- 临时疯狂（症状/轮数/行动压制）；濒死急救不重开战斗  

## 设计原则（改代码时保持）

- 小改动、贴现有风格；不做无关重构。  
- 前端暗色克苏鲁主题已有，扩展 UI 时复用 `theme.css` / `creation.css`。  
- 新规则口径先写进 `app/rules/*` 与 check 脚本，再让 LLM 读 `rulebook` 叙事。  
- 用户说「提交」通常指 commit；「上传 / 推送」才 push。
