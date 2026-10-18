# Cursor 提示词：功能 · MySQL / Chroma（可选接入 · 无库退回文件）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **D1 → D2 → D3 → D4 → D5 → D6** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

**本批性质：** 给已有「文件账号 + JSON 会话 + 本地关键词检索」加上**可选**的 MySQL（用户/会话）与 Chroma（规则检索）后端。**默认未配置库时行为与现在完全一致**（文件 stub / 关键词检索）。骰点、派生、技能、检定、战斗、理智**严格只走** `backend/app/rules/*`，本批**禁止**改规则语义。密钥与连接串只进本机 `.env`，**禁止**提交仓库。

对照 AGENT 未接项（必须同构）：

- **未接（本批要接的）**：MySQL、Chroma
- **已落地**：轻量登录 `backend/data/users/`（`auth=file`）；会话 `backend/data/sessions/*.json`；检索 `knowledge/search.py` 读 `资料/rulebook-kb/` Markdown，**不读向量库**
- **硬约束**：数值只走 rules；勿提交 `.env`、`资料/`、`backend/data/sessions/`、`backend/data/users/`、密钥
- 健康检查现状：`GET /api/health` 里 `mysql: "unwired"`、`chroma: "unwired"`、`auth: "file"`、`stage: "skeleton"`；`knowledge.ready` / `files` 来自关键词索引

**存储策略（本批强制）：**

| 层 | 未配置库（默认） | 配置并启用后 |
|----|------------------|--------------|
| 用户 / token | 继续 `auth/store.py` 文件 stub | MySQL 表（用户 + 可作废 token） |
| 会话正文 | 继续 `sessions/store.py` JSON | MySQL 表（会话文档或规范化列 + JSON 正文） |
| 规则检索 | 继续本地 Markdown 关键词 | Chroma 持久化集合；失败或未启用时**退回**关键词 |

若本机没有 MySQL / 没有装 Chroma / 环境变量未打开开关——进程必须仍能启动，自检与大厅可用，health 诚实报告状态，**禁止**「没库就 500 起不来」。

本文件只指导实现；**你（Cursor）改业务代码**。写提示词的人已只读对照，**本步不改**业务代码（除本提示词落盘外）。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 登录 · `backend/app/auth/store.py` + `api/auth.py`

- `register_user` / `login_user` / `user_from_token` / `revoke_token`；密码 PBKDF2（120000 轮）+ 盐；token 不透明、存在 `tokens.json`，可作废。
- 目录：`backend/data/users/`（`COC_USERS_DIR` 可覆盖）；gitignore。
- docstring 写明「不连接 MySQL」。
- 自检：`scripts/check_auth.py`。

### 0.2 会话 · `backend/app/sessions/store.py` + `api/sessions.py`

- JSON 文件；字段含 `id`（32 hex）、`owner_id`（可选）、`investigator`、`log`、`pending_roll` 等。
- `list_sessions(viewer_id)`：已登录只列自己的；未登录只列无主。
- `require_owner`：有主未登录 401，别人 403。
- `PUT` 不能改生命/魔法/理智/属性/技能；`apply_engine_events` 只写回引擎体征。
- 目录：`backend/data/sessions/`（`COC_SESSIONS_DIR`）；gitignore。
- 自检：`scripts/check_sessions.py`。

### 0.3 检索 · `backend/app/knowledge/search.py` + `api/knowledge.py`

- `_index` / `search_knowledge` / `index_status`：扫描 `RULEBOOK_KB`（`资料/rulebook-kb`）下 `*.md`，关键词打分；目录缺失返回空且不崩。
- KP `narrate` 与建卡顾问解释类最多引用短摘录；**摘录不得改数值**。
- 自检：`check_knowledge.py`、`check_kp_knowledge.py`。
- 仓库根已有 `chroma_db/`（gitignore），**当前代码未接线**。

### 0.4 健康检查 · `backend/app/api/routes.py`

```text
stage=skeleton, llm=unwired, mysql=unwired, chroma=unwired, auth=file
+ rulebook 目录布尔 + knowledge.{ready,files,chunks,error}
```

`check_skeleton.py` 期望 `stage` 为 `skeleton`。本批**默认仍保持 `skeleton`**；改 `mysql`/`chroma`/`auth`/`knowledge` 字段时须同步自检与两份文档。

### 0.5 配置 · `backend/app/config.py` / `.env.example`

- Settings 现有：`cors_origins`、`openai_*`。**尚未**把 `MYSQL_*` / `CHROMA_*` 读进 Settings。
- `.env.example` 已有占位且写「尚未接入」：
  - `MYSQL_HOST/PORT/USER/PASSWORD/DB`
  - `CHROMA_PERSIST_DIR=./chroma_db`
  - 本地账号段注释：不要为了登录去连 `MYSQL_*`

### 0.6 AGENT / README 口径

- 技术栈「以后」：MySQL + Chroma；现在是本地 JSON。
- 里程碑轻量登录已勾；**MySQL、Chroma 仍未接**。
- 工作流写明：「MySQL / Chroma 仍不要装回来凑数」——本批是**真正可选接入**，不是为了把 health 改成假 ready。

---

## 1. 目标（本批验收范围）

### D1. 配置与开关（诚实、默关）

1. 在 `config.py`（或薄封装模块）读取环境变量，建议字段（命名可微调，须写入 AGENT）：

| 变量 | 含义 |
|------|------|
| `COC_MYSQL_ENABLED` | 默认 `false`；仅当显式为真**且**能连上才启用 MySQL 后端 |
| `MYSQL_HOST` / `PORT` / `USER` / `PASSWORD` / `DB` | 连接信息；密码可空仅本机开发 |
| `COC_CHROMA_ENABLED` | 默认 `false` |
| `CHROMA_PERSIST_DIR` | 默认仓库或 backend 下 `chroma_db`（须 gitignore） |
| 既有 `COC_USERS_DIR` / `COC_SESSIONS_DIR` | 文件后端仍可用；自检继续用临时目录 |

2. **启用判定**：开关关 → 永不连库。开关开但连不上 → health 报 `error`/`disabled`，**业务退回文件/关键词**，进程不崩。
3. `.env.example` 更新注释：如何打开、如何保持默认文件路径；**示例里不要写真实密码**。
4. `requirements.txt`：仅当实现需要时增加可选依赖（如 `PyMySQL`/`SQLAlchemy`、`chromadb`），并注明「默认开发可不装 / 或 extras」；自检在无库模式下**不得**因缺可选包失败（可用 try/import 或把向量自检标为 skip）。

### D2. MySQL：用户与会话（可选后端，API 形状不变）

1. **抽象存储**：保持对外函数名稳定（或薄门面），例如：
   - auth：`register_user` / `login_user` / `user_from_token` / `revoke_token`
   - sessions：`create_session` / `list_sessions` / `get_session` / `update_session` / `clone_session` / `delete_session` / `apply_engine_events` / `require_owner`
2. **文件后端**：现有实现原样作为默认。
3. **MySQL 后端**（仅 `COC_MYSQL_ENABLED` 且连通时）：
   - 用户表：至少 `id`、`username`、`salt`、`password_hash`、`created_at`（算法与现网一致：PBKDF2，勿明文）。
   - token 表：token → `user_id`、`created_at`；logout 删除行（可作废）。
   - 会话表：至少 `id`、`owner_id`（可空）、`updated_at`、正文（整份 JSON 列**或**等价规范化；**推荐** `payload JSON` + 索引列，避免一次拆爆 schema）。
4. **隔离口径不变**：已登录只见自己的；未登录只见无主；有主 401/403。`PUT` 禁改生命等规则**原样**。
5. **迁移（可选但推荐有脚本或文档步骤）**：从 `data/users/*.json` 与 `data/sessions/*.json` 导入 MySQL；**幂等或可重复跑并说明**；默认不在启动时静默全量迁移。无文件也可空库启动。
6. **禁止**：规则 API 因「开了 MySQL」而要求登录；掷骰仍可匿名。

### D3. Chroma：规则检索（可选，失败退回关键词）

1. 保留 `search_knowledge` / `index_status` 对外契约（`ready`、`results[].path|chapter|title|heading|score|excerpt` 等）；调用方（knowledge API、KP narrate、建卡顾问 refs）**尽量不改**。
2. 当 `COC_CHROMA_ENABLED` 且集合可用：
   - 从 `资料/rulebook-kb/**/*.md` 建/更新集合（可用 hash/mtime 跳过未变文件）。
   - 查询返回与现结构兼容的 hits；`score` 可为距离转换后的相关度，须文档说明。
3. 未启用 / 导入失败 / 查询抛错 → **自动退回**现有关键词 `_index` 路径；不得让 `/api/knowledge/search` 或 KP 叙事 500。
4. **硬约束**：Chroma 与关键词一样**只提供摘录**；禁止产生出目、伤害、理智、技能点；模型提示词仍只能基于已结算结果 + 摘录。
5. 持久化目录必须在 `.gitignore`（已有 `chroma_db/`、`backend/chroma_db/`，勿删这条）。

### D4. 健康检查字段（诚实）

建议口径（实现时写进 AGENT，值集合保持短且稳定）：

| 字段 | 未启用 | 启用且健康 | 启用但失败 |
|------|--------|------------|------------|
| `mysql` | `"unwired"` 或 `"file"`（二选一写死文档；**推荐**：未开开关仍 `"unwired"`，仅文件账号时继续 `auth=file`） | `"ok"` / `"connected"` | `"error"`（可附简短 `mysql_error`，勿回显密码） |
| `chroma` | `"unwired"` | `"ok"` / `"ready"` | `"error"` 或退回时 `"fallback"` |
| `auth` | 文件后端 `"file"`；MySQL 用户后端时改为 `"mysql"` | 同左 | 若 MySQL 用户失败且已退回文件 → `"file"` 并注明 |
| `knowledge` | 继续对象：`ready/files/chunks/error`；可增 `backend: "keyword"\|"chroma"` | | |
| `stage` | **默认仍 `skeleton`** | 同左 | 同左 |

**不要**在没连上库时把 `mysql`/`chroma` 标成 ok 装完成。

### D5. 自检

新建（名称可微调，须进 AGENT「改哪里」与「自检」）：

1. `scripts/check_mysql_chroma.py`（或拆成 `check_mysql.py` + `check_chroma.py`）：
   - **默认模式（无库）**：不设启用开关 → health 中 mysql/chroma 为未接线态；注册/登录/会话/检索仍走文件与关键词；与现行为一致。
   - **可选模式**：若环境提供测试用 MySQL / 允许临时 Chroma 目录，再断言读写与退回；**没有测试库时跳过并打印 skip**，退出码仍 0（或用明确的 skip 约定写进脚本头）。
2. 回归（必须绿）：`check_auth.py`、`check_sessions.py`、`check_knowledge.py`、`check_kp_knowledge.py`、`check_skeleton.py`、`check_rules_core.py`。
3. 自检用临时 `COC_USERS_DIR` / `COC_SESSIONS_DIR` / 临时 `CHROMA_PERSIST_DIR`；**禁止**写进开发者真实 `.env` 密码到脚本。

### D6. 文档同步

完成功能后**必须**同时更新 `AGENT.md` 与 `README.md`：

- 「当前状态 / 未接」：MySQL、Chroma 改为**可选已落地**；写明默认文件路径与如何打开开关。
- 「硬约束」：改掉「用户库只用 JSON、不要连接 MYSQL_*」的绝对句，改为「默认文件；仅当显式启用才连 MySQL；骰点仍不读库」。
- 「改哪里 / 主要 API / 技术栈 / 目录树 / 自检 / 环境启动」：补门面模块、迁移脚本（若有）、health 字段、`.env.example`。
- README：人类能看懂「不配库也能跑；配了才迁用户/会话与向量检索」。

---

## 2. 建议文件清单（可微调，禁止无关大扫除）

| 路径 | 动作 |
|------|------|
| `backend/app/config.py` / `.env.example` | **改** 读入开关与 MYSQL_/CHROMA_；示例无真实密钥 |
| `backend/app/db/mysql.py`（或 `storage/mysql.py`） | **新建** 连接/建表/健康探测（可选依赖） |
| `backend/app/auth/store.py` | **改** 门面：默认文件，启用时 MySQL |
| `backend/app/sessions/store.py` | **改** 门面：默认 JSON，启用时 MySQL |
| `backend/app/knowledge/search.py` | **改** 可选 Chroma；失败退回关键词 |
| `backend/app/knowledge/chroma_index.py`（可选拆分） | **新建** 导入/查询封装 |
| `backend/app/api/routes.py` | **改** health 的 mysql/chroma/auth/knowledge 后端字段 |
| `backend/app/api/auth.py` / `sessions.py` / `knowledge.py` | **尽量不改** 路由形状；只随 store 行为变化 |
| `backend/scripts/migrate_file_to_mysql.py`（可选） | **新建** 一次性导入 |
| `backend/scripts/check_mysql_chroma.py`（或拆分） | **新建** |
| `backend/requirements.txt` | **改** 可选依赖说明 |
| `.gitignore` | **确认** chroma_db、data/users、data/sessions、.env |
| `AGENT.md` / `README.md` | **必须改** |
| `backend/app/rules/*` | **禁止改** 骰点与数值语义 |
| `frontend/*` | **默认不改**（除非 health 文案要区分 backend；大厅登录流程保持） |
| 把密钥写进仓库 / 强制全局改用云库 | **不做** |

---

## 3. 明确不做

1. **不改** `rules/*` 出目、难度、战技、弹幕、表ⅧⅨⅩ、建卡数值。
2. **不做**「无 MySQL / 无 Chroma 就无法启动或无法自检」。
3. **不做** OAuth、邮箱验证、云托管强制方案、多租户计费。
4. **不**把会话生命禁改规则放开；不在 DB 层重算检定。
5. **不**让 Chroma/LLM 发明规则数字；检索仍只摘录。
6. **不**提交 `.env`、真实密码、用户库、会话 JSON、chroma 数据、`资料/`。
7. **不**默认把 `stage` 改成非 `skeleton`（除非同步改齐自检与文档且有产品理由——**默认保持**）。
8. **不**借本批重做跑团 UI、KP 图拓扑或删掉文件后端。
9. **不**在未获用户要求时 `git push` / 改 git config / `--force`。

---

## 4. 验收标准（父代理/人类对照）

- [ ] 默认（不设启用开关）：行为与现网一致——文件账号、JSON 会话、关键词检索；health 中 mysql/chroma 为未接线或等价诚实值；`auth=file`（若仍走文件）。
- [ ] 显式启用 MySQL 且库可用：注册/登录/me/logout、会话 CRUD/克隆/owner 隔离与文件后端语义一致；密码非明文。
- [ ] MySQL 开关开但连不上：进程可起，退回文件，health 报错态，不 Traceback 成大面积 500。
- [ ] 显式启用 Chroma 且索引成功：`/api/knowledge/search` 有结果；KP 待掷仍不检索；摘录不改 resolution。
- [ ] Chroma 失败或未启用：自动关键词退回；`check_knowledge` / `check_kp_knowledge` 仍绿。
- [ ] 匿名规则掷骰、建卡、检索目录不要求登录。
- [ ] 密钥仅 `.env`；`.env.example` 无真实密码；gitignore 覆盖数据目录。
- [ ] `check_mysql_chroma.py`（或拆分）+ 回归自检通过；无测试库时 skip 可选段。
- [ ] `AGENT.md` + `README.md` 已同步，口径一致。

---

## 5. 硬约束（违反即回归）

1. 骰点与数值结算只走 `backend/app/rules/{dice,combat,sanity,sanity_tables,creation,skills,occupations}.py`。MySQL/Chroma/登录**禁止**介入出目、伤害、理智、技能点、恐惧/躁狂条目。
2. 默认无库路径必须保持可用；可选库是增强不是硬依赖。
3. 会话生命/技能禁改与 owner 隔离口径不变。
4. 条文检索（含向量）不得产生数值结算。
5. 勿提交 `.env`、`资料/`、运行时用户/会话/向量数据、密钥。
6. 用户未明确要求时不要 `git push` / 改 git config / `--force`。
7. 完成本次实现后必须同步 `AGENT.md` 与 `README.md`。

---

## 6. 建议实现顺序（给 Cursor）

1. 只读再确认：`auth/store.py`、`sessions/store.py`、`knowledge/search.py`、`api/routes.py`、`config.py`、`.env.example`、`.gitignore`、`check_auth.py` / `check_sessions.py` / `check_knowledge.py`。
2. D1：Settings + 开关 + `.env.example`；默关时 health 仍诚实。
3. D2：MySQL 连接与建表；auth/sessions 门面；临时库或 skip；保证文件路径回归绿。
4. D3：Chroma 导入/查询 + 退回关键词；knowledge 契约不变。
5. D4：health 字段对齐文档。
6. D5：自检脚本 + 全量回归。
7. D6：同步 AGENT.md + README.md；对照本文件清单自勾。

---

## 7. 给粘贴者的一句话

> 可选接入 MySQL（用户/会话）与 Chroma（规则检索）：**默认无库退回现有文件账号、JSON 会话、关键词检索**；骰点仍只走 rules；密钥不进仓库；做完跑自检并同步 AGENT.md + README.md。