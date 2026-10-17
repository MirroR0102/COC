# 旧日低语 · COC 跑团

网页端克苏鲁跑团（Call of Cthulhu 第七版）：AI 守秘人（KP）主持单人冒险；
玩家在浏览器里建卡、选剧本、行动、检定、战斗与理智结算。

仓库：https://github.com/MirroR0102/COC  
本机默认：后端 `127.0.0.1:8000`，前端 `http://localhost:5173`，API 文档 `/docs`。

**文档分工：** 人类读本 README；后续智能体请只读仓库根目录 [`AGENT.md`](./AGENT.md)。  
完成一项开发任务后，必须**同时更新** `README.md` 与 `AGENT.md`，两份口径保持一致。

---

## 当前状态（2026-10-17）

旧的 `backend/` 与 `frontend/` 已清空，重做成可启动的骨架。规则底稿留在本地 [`资料/rulebook-kb/`](./资料/rulebook-kb/)（守秘人 + 调查员）和 `资料/rulebook-text/`。

现在能做的事：大厅查看服务健康、本机会话和原创短篇；建卡向导掷属性、看派生、选职业并提交技能点，确认后可保存为会话；选中剧本后可以写入会话再开跑；跑团页加载会话后提交行动，技能和射击可以带奖励骰或惩罚骰，也可以使用战技。需要检定时先停住，点「掷骰」后才看到出目和叙事。结算之后的叙事会附上最多两条规则摘录；规则库缺失时仍是原来的固定句。也可以读当前剧本的开场。检索页按词查找规则书章节摘录。规则接口仍负责检定、战斗、战技和理智。检索和剧本都不改数值。没有登录。会话是这台电脑上的 JSON 文件。示范剧本是原创教学短篇，不是市售模组。

### 规则真源

| 优先级 | 路径 | 说明 |
| --- | --- | --- |
| 主源 | `资料/rulebook-kb/keeper/` + `investigator/` | 《守秘人规则书》《调查员手册》中译章节切块 |
| 全文校验 | `资料/rulebook-text/` | 同书 PDF 抽取全文 |
| 仅对照 | 基础规则 / 快速启动 / 第三稿（同在 rulebook-text） | 不作唯一真源 |

社群汉化，**仅本地**；勿公开分发。说明见 [`资料/rulebook-kb/README.md`](./资料/rulebook-kb/README.md)。

## 当前待办

- [x] **M0 骨架**：FastAPI + React 可启动；`GET /api/health`
- [x] **M1 最小闭环**：d100、技能检定六级、建卡属性骰与派生值
- [x] **M1 规则侧**：战斗、理智损失、重伤/昏迷/濒死、临时疯狂门槛
- [x] **职业技能分配**：本职公式、兴趣点、信用范围、技能上限
- [x] **M2 KP 图**：LangGraph；没出目返回 `pending_roll`，出目之后才叙事
- [x] **M3 UI**：大厅、建卡向导、跑团掷骰按钮。先暂停，再点「掷骰」
- [x] **M4 检索**：在本机规则切块里搜「战技」或「临时疯狂」。跑团结算后的叙事可引用短摘录。模型默认不参与
- [x] **补强 · 存档**：本地 JSON。可克隆整场或只克隆角色；删除不存在的会话返回 404
- [x] **补强 · 剧本**：两篇原创短篇。大厅写入会话；缺失的剧本 id 返回 404
- [x] **补强 · 奖励骰与惩罚骰**：额外十位取高或取低，一枚奖励与一枚惩罚抵消
- [x] **补强 · 战技**：缴械、击倒、抱摔、拖拽。成功不另造伤害
- [ ] **再估**：战利品、不定性疯狂疗程、用户登录、寡不敌众、掩体

---

## 技术栈

| 层 | 现在 | 以后 |
| --- | --- | --- |
| HTTP | FastAPI | 同左 |
| 前端 | React 18 + Vite + TS + React Router | 同左 |
| 规则 | d100、检定、建卡、职业技能点、战斗、理智 | 同左 |
| 编排 | LangGraph | 同左 |
| LLM | 默认不调用；`llm=true` 且有密钥时只改写已结算叙事 | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 存储 | 本地 JSON 会话（`backend/data/sessions/`，不提交） | MySQL + Chroma |

## 目录结构

```
COC/
├── README.md                 # 本文件（人类入口）
├── AGENT.md                  # 智能体入口
├── 资料/                     # 本地规则底稿（gitignore）
│   ├── rulebook-text/
│   └── rulebook-kb/
├── backend/
│   ├── app/main.py           # FastAPI
│   ├── app/api/routes.py     # /api/health
│   ├── app/api/rules.py      # 规则接口
│   ├── app/api/game.py       # KP 回合 SSE
│   ├── app/api/knowledge.py  # 条文检索
│   ├── app/knowledge/search.py
│   ├── app/sessions/store.py # JSON 会话
│   ├── app/api/sessions.py
│   ├── app/scenarios/loader.py
│   ├── scenarios/            # 原创短篇，可提交
│   ├── data/sessions/        # 运行时会话，gitignore
│   ├── app/rules/            # dice · creation · skills · occupations · combat · sanity
│   ├── app/graph/game.py     # LangGraph。检索只在结算后的叙事里
│   ├── scripts/check_skeleton.py
│   ├── scripts/check_rules_core.py
│   ├── scripts/check_occupations.py
│   ├── scripts/check_combat_sanity.py
│   ├── scripts/check_kp.py
│   ├── scripts/check_kp_knowledge.py
│   ├── scripts/check_knowledge.py
│   ├── scripts/check_sessions.py
│   ├── scripts/check_scenarios.py
│   ├── requirements.txt
│   ├── .env                  # 本地密钥（gitignore）
│   └── run.py                # http://127.0.0.1:8000
└── frontend/
    ├── src/pages/            # Lobby · Create · Game · Rules · Scenarios
    ├── src/components/ui.tsx
    ├── src/create/model.ts   # 临时摘要键 coc-investigator-draft
    ├── src/api/client.ts     # 规则请求与 SSE
    ├── src/styles/theme.css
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

.venv\Scripts\python.exe run.py
```

### 前端

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev    # http://localhost:5173
```

> 执行策略 Restricted 时必须用 `npm.cmd`，不要用 `npm`。  
> 8000 端口只能跑一份后端：`netstat -ano | findstr :8000`。

不需要建库。`.env` 可以先留空；默认不连接模型，也不连接 MySQL 或 Chroma。

---

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 服务名与 `stage=skeleton` |
| GET | `/api/health` | 进程正常，并报告规则库目录和条文索引是否就绪。`stage` 仍是 `skeleton` |
| POST | `/api/rules/roll` | 掷 d100。可选 `seed`、`bonus_dice`、`penalty_dice` |
| POST | `/api/rules/check` | 给出技能值和出目，或个位与十位。返回大成功 / 极难 / 困难 / 常规 / 失败 / 大失败 |
| POST | `/api/rules/derive` | 由属性计算生命、魔法、初始理智、伤害加值、体格、移动等 |
| POST | `/api/rules/characteristics` | 按规则书掷一组属性。可选 `seed` |
| POST | `/api/rules/combat/order` | 敏捷顺序。准备开火的枪排序时敏捷 +50 |
| POST | `/api/rules/combat/melee` | 反击、闪避或无法防御。缺玩家出目时返回 `pending` |
| POST | `/api/rules/combat/maneuver` | 战技。体格差距决定惩罚骰。缺出目时暂停。成功不另造伤害 |
| POST | `/api/rules/combat/shot` | 射击。失败不造成伤害 |
| POST | `/api/rules/combat/first-aid` | 急救。稳定濒死，不因此发动攻击 |
| POST | `/api/rules/sanity` | 理智检定。成功/失败损失写在斜线两侧，例如 `0/1D6` 要拆成 `success` 与 `failure` |
| POST | `/api/rules/sanity/insight` | 一次掉 5 点及以上后的智力检定。成功才临时疯狂 |
| GET | `/api/rules/occupations` | 职业公式、信用范围、本职技能名额。可选 `source` |
| POST | `/api/rules/skills` | 提交本职点和兴趣点。投错技能、超过 99、信用不在职业范围内，返回 400 |
| POST | `/api/game/act` | SSE。事件为 `pending_roll`、`roll`、`vitals`、`narration`、`done`。没出目时只有暂停，没有成败叙事，也不检索。结算后的 `narration` 可带最多两条 `refs`。`kind=maneuver` 是战技。技能和射击可带 `bonus_dice`、`penalty_dice`。带 `session_id` 时，把这些结果写回会话。`opening=true` 只摘当前剧本的开场，不掷骰、不检索 |
| POST | `/api/sessions` | 用建卡结果创建会话 |
| GET | `/api/sessions` | 会话列表 |
| GET | `/api/sessions/{id}` | 详情。没有这个 id 时返回 404 |
| PUT | `/api/sessions/{id}` | 改名称、备注和剧本号。剧本号必须在目录中。不能把生命改高 |
| POST | `/api/sessions/{id}/clone` | `{"scope":"full"}` 克隆整场；`{"scope":"investigator"}` 只克隆角色 |
| DELETE | `/api/sessions/{id}` | 成功无内容。再删同一个 id 返回 404 |
| GET | `/api/scenarios` | 原创短篇列表 |
| GET | `/api/scenarios/{id}` | 正文。没有这个 id 时返回 404 |
| GET | `/api/knowledge/search` | 例如 `q=战技` 或 `q=临时疯狂`。可选 `source` 与 `limit`。返回章节、路径和摘录 |
| POST | `/api/knowledge/ask` | 先检索。默认不调用模型。有密钥且 `llm=true` 时，也只能根据摘录归纳 |
| GET | `/docs` | 自动文档 |

`/api/health` 里 `llm`、`mysql`、`chroma` 仍是 `unwired`：健康检查不代表模型已连接。条文检索看 `knowledge.ready`。玩家的攻击、闪避、射击、急救、技能和理智检定都要带上出目，或在 KP 请求里写 `click=true`，才会结算。伤害骰和敌人的攻击骰由服务掷。检索摘录只出现在叙事里，不参与这些结算。规则库打不开时，叙事退回固定句，接口不因此失败。

重伤线是最大生命值的一半，15 点生命从 8 点伤害起算。轻伤打到 0 只昏迷。已重伤再到 0 点才濒死。理智一次损失达到 5 点才进入临时疯狂门槛；智力检定成功才会真正疯狂，失败则压抑记忆。

职业技能点加在技能底值上，建卡不超过 99。母语从教育起算，闪避从敏捷的一半起算，信用评级必须落在职业范围内。创建时不能投入克苏鲁神话。记者范围是 9–30；书里哈维举例写了 41，接口会拒绝。

---

## 自检

```powershell
cd backend
.venv\Scripts\python.exe scripts\check_skeleton.py
.venv\Scripts\python.exe scripts\check_rules_core.py
.venv\Scripts\python.exe scripts\check_occupations.py
.venv\Scripts\python.exe scripts\check_combat_sanity.py
.venv\Scripts\python.exe scripts\check_bonus_penalty.py
.venv\Scripts\python.exe scripts\check_maneuver.py
.venv\Scripts\python.exe scripts\check_kp.py
.venv\Scripts\python.exe scripts\check_kp_knowledge.py
.venv\Scripts\python.exe scripts\check_knowledge.py
.venv\Scripts\python.exe scripts\check_sessions.py
.venv\Scripts\python.exe scripts\check_scenarios.py
```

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

- **规则知识库**：`资料/rulebook-text/` + `资料/rulebook-kb/`（守秘人/调查员章节切块）
- **骨架**：后端健康检查；大厅展示阶段、规则库、向量库未接，以及条文索引是否就绪
- **规则最小闭环**：d100、六级技能检定、属性掷骰和派生值
- **战斗与理智**：近战、射击、护甲、重伤/昏迷/濒死、理智损失和临时疯狂门槛
- **职业技能点**：本职公式、兴趣点、信用范围、母语与闪避底值。建卡页提交非法点数时展示 400 原因
- **KP 回合**：`POST /api/game/act`。页面先提交不含出目的行动；出现「掷骰」后才带 `click=true`。叙事只用返回的文字。结算后可展开「参考章节」，里面最多两条短摘录
- **条文检索**：打开「检索」，搜索战技、伤害加值、本职技能或临时疯狂。摘录来自本机章节，不改数值。跑团叙事也会按行动去查同一套章节
- **本地会话**：大厅可新建、加载、克隆整场、只克隆角色、删除。跑团加载后，结算结果写回生命和理智；保存备注不会加血
- **原创剧本**：大厅选《雾码头的收据》或《末班广播》，写入会话后到跑团读开场。正文可在「剧本」页阅读。不代替检定
- **奖励骰与战技**：跑团里技能、射击和战技可以填奖励骰或惩罚骰。战技可选缴械、击倒、抱摔、拖拽。撞落、推出窗外、吸取属性、寡不敌众和持续伤害还没做
- **界面**：克苏鲁暗色。大厅、建卡、跑团、检索、剧本共用按钮和卡片。没有登录，也没有 MySQL

## 设计原则

- 骰点、伤害和理智损失只由规则引擎产生。玩家检定要先有出目，再判成败。
- 检索只展示本机章节摘录。模型不能靠检索编出新的规则数字。跑团里的摘录同样不能改出目、伤害或理智。
- 会话只保存状态。把已有角色的生命改高会被拒绝。剧本只提供叙事和场景，不在这里结算。战技成功也不负责加血或另造伤害。
- 急救可以稳住濒死，不会因此打回去。
- 旧代码已不在工作区。按规则书章节重写，不要把旧实现整段搬回来。
- 完成开发任务后必须同时改 `README.md` 与 `AGENT.md`。
- 用户说「提交」通常指 commit；「上传 / 推送」才 push。
