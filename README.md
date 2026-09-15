# 旧日低语 · COC 跑团

网页端克苏鲁跑团（Call of Cthulhu，第七版）应用：AI 扮演守秘人（KP）主持单人冒险，
玩家在浏览器里创建调查员、选择剧本、行动检定、战斗与理智结算，推进剧情。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 后端编排 | FastAPI + **LangGraph**（`router → combat\|roll → narrate → resolve`） |
| LLM | **在线 API**（OpenAI 兼容：DeepSeek/Kimi/通义等，默认 DeepSeek），可切 **本地 Ollama** |
| 规则引擎 | 纯 Python：检定 / 建卡 / 战斗 / 理智 —— **骰点绝不交给 LLM** |
| 规则书接入 | `app.rules.rulebook` + Chroma `rulebook`；官方 PDF 导入后自动约束建卡与 KP |
| 向量库 | **Chroma**（剧本 / 规则书 / 世界观） |
| 数据库 | **MySQL**（用户 / 角色卡 / 会话 / 消息 / 游戏状态） |
| 前端 | React 18 + Vite + TypeScript + React Router，克苏鲁暗色主题 |

## 目录结构

```
COC/
├── backend/               # FastAPI + LangGraph
│   ├── app/
│   │   ├── main.py        # 服务入口（CORS / 路由挂载）
│   │   ├── config.py      # .env 驱动配置
│   │   ├── api/           # routes / characters / creation
│   │   ├── graph/         # LangGraph：state.py、game.py（KP 主图）
│   │   ├── llm/           # Provider：openai 兼容 / ollama
│   │   ├── rules/         # dice / creation / combat / sanity / rulebook
│   │   ├── agents/        # 创建智能体
│   │   ├── db/            # SQLAlchemy + PyMySQL
│   │   └── vectorstore/   # Chroma 惰性访问
│   ├── scenarios/         # 预置剧本 Markdown
│   ├── knowledge/         # 规则知识库（private/ 放官方 PDF 摘录，勿提交）
│   ├── scripts/           # 初始化 / 导入 / 自检 / 清理
│   ├── .env               # 本地配置（已 gitignore）
│   ├── requirements.txt
│   └── run.py             # 127.0.0.1:8000
└── frontend/              # React + Vite
    ├── src/
    │   ├── pages/         # Lobby / Create / Game
    │   ├── components/    # Dice / StatBar / creation/*
    │   ├── api/client.ts
    │   └── styles/
    └── vite.config.ts     # dev 代理 /api → 127.0.0.1:8000
```

## 快速启动

### 后端

首次安装依赖（国内建议阿里云镜像）：

```powershell
cd backend
D:\anaconda\python.exe -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

配置 `.env`：

- 在线 API：填 `OPENAI_API_KEY`（默认 DeepSeek：https://platform.deepseek.com/api_keys）
- 本地模型：`LLM_PROVIDER=ollama`，无需 key
- 自检：`.venv\Scripts\python.exe scripts\check_llm.py`

初始化数据库（幂等）：

```powershell
.venv\Scripts\python.exe scripts\init_db.py
```

启动：

```powershell
.venv\Scripts\python.exe run.py
```

- 接口文档：http://127.0.0.1:8000/docs  
- 健康检查：`GET /api/health`（大模型 / MySQL / Chroma / 规则书）

可选冒烟：

```powershell
.venv\Scripts\python.exe scripts\smoke_test.py
```

### 前端

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev          # http://localhost:5173
```

> PowerShell 执行策略为 Restricted 时请用 `npm.cmd`，不要直接敲 `npm`。

## 主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 依赖自检（含 `rulebook_ready`） |
| GET | `/api/rulebook/status` | 规则书分块数 / 来源文件 |
| GET | `/api/scenarios` | 预置剧本列表（无剧透） |
| GET | `/api/scenarios/{id}` | 剧本详情（仅玩家可见） |
| GET | `/api/sessions` | 存档列表 |
| POST | `/api/sessions` | 新建存档（`character_id` 或 `character`） |
| GET | `/api/sessions/{id}` | 详情 + 历史 + `game_status` |
| DELETE | `/api/sessions/{id}` | 删除存档（顺带清局内角色副本） |
| GET | `/api/characters` | 建卡库（不含局内副本，同名去重） |
| POST/GET/PUT/DELETE | `/api/characters[/{id}]` | 调查员 CRUD |
| GET | `/api/creation/meta` | 建卡元数据 |
| POST | `/api/game/turn` | 跑一轮（同步） |
| POST | `/api/game/turn/stream` | SSE：`start` / `roll` / `combat` / `san` / `vitals` / `status` / `delta` / `done` / `error` |

## 加自己的剧本

把 Markdown 放进 `backend/scenarios/`，再导入（幂等）：

```powershell
.venv\Scripts\python.exe scripts\import_scenarios.py
```

```markdown
---
id: my-scenario
title: 我的剧本
author: 你的名字
era: 1925 年 · 某地
players: 1~4 人
duration: 2 小时
difficulty: 新手友好
tags: [调查, 密室]
---

# 玩家简介
（无剧透，显示在详情页）

## 开场引子
（新建存档时作为 KP 第一段话）

# KP 专属资料
## 真相
## 线索链
## 关键检定
## NPC
## 结局倾向
```

`# KP 专属资料` 之后只进 Chroma，不下发前端。

## 规则书接入（官方 PDF）

数值由 `app.rules.*` 引擎结算；LLM 只读「规则参考」约束叙事与建卡说明。  
接入层：`backend/app/rules/rulebook.py`（建卡智能体与 KP 共用）。

```powershell
# 1) PDF → Markdown（建议放到 knowledge/private/，已 gitignore）
.venv\Scripts\python.exe scripts\extract_pdf.py path\to\coc7.pdf

# 2) 导入 Chroma
.venv\Scripts\python.exe scripts\import_rules.py

# 3) 确认：GET /api/rulebook/status 或大厅「规则书」状态点
```

详见 `backend/knowledge/README.md`。导入后无需改业务代码。

## 玩法要点

- **建卡**：大厅「创建调查员」；开局用 `character_id` 从建卡库**克隆局内副本**（满血开局，不污染建卡库）
- **战斗**：先攻排序、近战对抗、枪械射程、重伤/濒死；濒死可用「急救/包扎」尝试稳定
- **理智**：`[[SAN:成功/失败]]` 由引擎结算；临时疯狂有症状与轮数，复杂调查行动会被压制
- **KP 标记**（玩家不可见）：`[[SAN:]]` / `[[MOB:]]` / `[[COMBAT:END]]`

## 注意事项

- Chroma 首次检索会下载默认 embedding（约 80MB），需一次外网
- 骰点与检定结论只由规则引擎产出
- 若调查员列表仍有历史重复卡：`.venv\Scripts\python.exe scripts\cleanup_characters.py`
- 不要把 `.env`、`knowledge/private/` 里的正版资料提交进仓库

## 当前进度

- [x] 工程骨架与双 LLM Provider
- [x] LangGraph 主图 + COC7 检定 / 建卡 / 战斗 / 理智引擎
- [x] MySQL 持久化 + SSE 流式（含 combat / san / vitals / status）
- [x] 剧本库分层存储（玩家可见 vs KP 专属）
- [x] 角色创建流程 + 开局克隆 + 建卡库去重
- [x] 临时疯狂（症状 / 轮数 / 行动压制）与战斗先攻、急救稳定
- [x] 规则书接入层；大厅销毁调查档案 UI

### 下一步（可选）

- [ ] 战利品 / 搜身；不定性疯狂疗程与恢复
- [ ] 用户登录（当前统一 demo 账户）
- [ ] 导入完整官方规则书后对照细校武器表 / 疯狂表
