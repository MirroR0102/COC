# 旧日低语 · COC 跑团

网页端克苏鲁跑团（Call of Cthulhu，第七版）应用：AI 扮演守秘人（KP）主持单人冒险，
玩家在浏览器里创建角色、行动、检定、推进剧情。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 后端编排 | FastAPI + **LangGraph**（多节点状态图：路由 → 检定 → 叙事） |
| LLM | **在线 API**（OpenAI 兼容协议：DeepSeek/Kimi/通义等，默认 DeepSeek），可一键切 **本地 Ollama** |
| 规则引擎 | 纯 Python 实现 COC7 检定（d100、大成功/大失败、奖励/惩罚骰）——骰点绝不交给 LLM 编造 |
| 向量库 | **Chroma**（剧本 / 规则书 / 世界观三套 collection） |
| 数据库 | **MySQL**（用户 / 角色卡 / 会话 / 消息 / 游戏状态，骨架期已留好连接层） |
| 前端 | React 18 + Vite + TypeScript + React Router，克苏鲁暗色主题 |

## 目录结构

```
COC/
├── backend/               # FastAPI + LangGraph
│   ├── app/
│   │   ├── main.py        # 服务入口（CORS / 路由挂载）
│   │   ├── config.py      # .env 驱动配置
│   │   ├── api/routes.py  # /api/health、/api/game/turn
│   │   ├── graph/         # LangGraph：state.py 状态定义、game.py KP 主图
│   │   ├── llm/           # LLM Provider 抽象（openai 兼容 / ollama）
│   │   ├── rules/         # COC7 检定引擎（纯 Python）
│   │   ├── db/            # SQLAlchemy + PyMySQL 连接层
│   │   └── vectorstore/   # Chroma 惰性访问层
│   ├── .env               # 本地配置（已 gitignore）
│   ├── requirements.txt
│   └── run.py             # python run.py 启动（127.0.0.1:8000）
└── frontend/              # React + Vite
    ├── src/
    │   ├── pages/         # Lobby 大厅、Game 跑团主界面
    │   ├── components/    # Dice 骰子、StatBar 状态条
    │   ├── api/client.ts  # 后端接口封装
    │   └── styles/theme.css
    └── vite.config.ts     # dev 代理 /api → 127.0.0.1:8000
```

## 快速启动

### 后端

首次安装依赖（国内建议用阿里云镜像，清华源当前返回 403）：

```powershell
cd backend
D:\anaconda\python.exe -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

启动：

```powershell
cd backend
.venv\Scripts\python.exe run.py
```

首次使用先配 `.env`：

- 在线 API：填 `OPENAI_API_KEY`（默认 DeepSeek，key 在 https://platform.deepseek.com/api_keys 生成）
- 本地模型：`LLM_PROVIDER=ollama`，无需 key
- 自检：`.venv\Scripts\python.exe scripts\check_llm.py`（打印当前配置并实际调用一次模型）

不配 LLM 也能启动，`GET /api/health` 会如实报告三个依赖（大模型 / MySQL / Chroma）的可用性。
接口文档：http://127.0.0.1:8000/docs

首次初始化数据库（建库建表，幂等可重复执行）：

```powershell
.venv\Scripts\python.exe scripts\init_db.py
```

服务起来后可跑冒烟测试（验证 health + 新建存档 + 单轮跑团 + 历史读回）：

```powershell
.venv\Scripts\python.exe scripts\smoke_test.py
```

主要接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | LLM / MySQL / Chroma 依赖自检 |
| GET | `/api/scenarios` | 预置剧本列表（不含剧透） |
| GET | `/api/scenarios/{id}` | 剧本详情（仅玩家可见内容） |
| GET | `/api/sessions` | 存档列表（按最近游玩排序） |
| POST | `/api/sessions` | 新建存档（可带角色卡） |
| GET | `/api/sessions/{id}` | 存档详情 + 历史消息 |
| DELETE | `/api/sessions/{id}` | 删除存档 |
| POST | `/api/game/turn` | 跑一轮（检定 + 叙事，自动落库） |
| POST | `/api/game/turn/stream` | 同上，**SSE 流式**：`start` / `roll` / `delta` / `done` / `error` 事件 |

### 前端

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev          # http://localhost:5173
```

> PowerShell 执行策略为 Restricted 时 `npm` 会被脚本拦截，改用 `npm.cmd`。

## 加自己的剧本

把 Markdown 丢进 `backend/scenarios/`，然后执行导入脚本（幂等，可反复运行）：

```powershell
.venv\Scripts\python.exe scripts\import_scenarios.py
```

文件格式：

```markdown
---
id: my-scenario          # 唯一 slug
title: 我的剧本
author: 你的名字
era: 1925 年 · 某地
players: 1~4 人
duration: 2 小时
difficulty: 新手友好
tags: [调查, 密室]
---

# 玩家简介
（无剧透简介，显示在剧本详情页）

## 开场引子
（新建存档时作为 KP 讲的第一段话）

# KP 专属资料
## 真相
## 线索链
## 关键检定
## NPC
## 结局倾向
```

`# KP 专属资料` 之后的内容**只切块进 Chroma** 供 KP 检索，不会下发到前端——
玩家在详情页看不到剧透。

## 注意事项

- **Chroma 首次检索**会下载默认 embedding 模型（all-MiniLM-L6-v2，约 80MB，缓存于
  `~/.cache/chroma`），需要一次外网；后续可替换为自定义 embedding 函数。
- 骰点与检定结论由 `backend/app/rules/dice.py` 产出，prompt 中明确禁止 LLM 自行编造。

## 当前进度（骨架版）

- [x] 工程骨架：前后端分层、配置、依赖隔离
- [x] LangGraph 主图：router → roll → narrate（LLM 异常有兜底）
- [x] COC7 检定引擎雏形（`backend/app/rules/dice.py`）
- [x] 双 LLM Provider：在线 API / Ollama
- [x] 前端：大厅 + 跑团主界面 + 角色卡侧栏 + 检定骰面展示
- [x] **MySQL 持久化**：`users` / `characters` / `game_sessions` / `game_messages` / `game_states`
      五张表；存档列表、角色卡、历史消息全部落库，关掉浏览器再进来能接着跑
- [x] **SSE 流式输出**：KP 旁白逐字推送；检定结果作为独立事件先到，前端自动插到气泡前
      （`scripts/test_stream.py` 可查看事件序列与到达节奏）
- [x] **剧本库**：3 个预置剧本。分层存储——玩家可见简介/开场引子进 MySQL，KP 专属正文
      （真相、线索链、NPC 秘密）只切块进 Chroma；检索按 `scenario_id` 过滤防止跨剧本串味
- [x] 检定机制升级：技能值取自**角色卡**（缺失回落 COC7 基础值表），动作关键词扩充到 40+
- [x] KP 回复长度收紧（120~220 字 + 独立一行行动方向）
- [ ] 角色卡创建流程（目前使用内置默认调查员）
- [ ] 战斗轮 / 理智判定节点
