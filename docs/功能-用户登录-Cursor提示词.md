# Cursor 提示词：功能 · 用户登录（轻量 · 本批不接 MySQL）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **L1 → L2 → L3 → L4 → L5** 顺序实现；每完成一项跑对应自检，全部通过后再同步文档。

**本批性质：** 轻量**本地账号 + token** 身份层，让大厅会话能按用户隔离（或至少挂上所有者）。**不是**上线级 OAuth / MySQL 用户中心。骰点、派生、技能、检定、战斗、理智**严格只走** `backend/app/rules/*`，本批**禁止**改规则语义。

对照 AGENT 未接项（必须同构）：

- **未接**：MySQL、Chroma、用户登录、不定性疯狂疗程……
- **已落地**：本地 JSON 会话 `backend/data/sessions/*.json`；「不登录、不用 MySQL」
- **硬约束**：数值只走 rules；勿把 MySQL/Chroma「装回来凑数」
- 健康检查：`GET /api/health` 里 `mysql` / `chroma` 仍为 `unwired`；`stage` 仍为 `skeleton`

**存储策略（本批强制）：**

| 层 | 本批 | 下一批（本文件明确不做） |
|----|------|--------------------------|
| 用户账号 / token | **文件 stub**（推荐 `backend/data/users/*.json` 或单文件 `users.json`）或 **SQLite 单文件**（如 `backend/data/auth.sqlite`）二选一，写进 AGENT | MySQL `MYSQL_*` |
| 会话正文 | **继续**现有 JSON `sessions/store.py`；可增加可选 `owner_id` 字段 | 会话迁库到 MySQL |
| 向量检索 | 不动；仍本地 KB | Chroma |

若实现时发现「强依赖 MySQL 才能过验收」——**停**，改回文件/SQLite stub，把 MySQL 接口形状只留在 `.env.example` 注释与 AGENT「下一批」，**不要**真连 `MYSQL_HOST`。

本文件只指导实现；**你（Cursor）改业务代码**。写提示词的人已只读对照，**本步不改**业务代码（除本提示词落盘外）。

---

## 0. 现状（只读结论，对照真实命名，禁止臆造）

### 0.1 会话 API · `backend/app/api/sessions.py` + `sessions/store.py`

- `POST/GET/PUT/DELETE /api/sessions`、`POST .../clone`；无鉴权头、无 `owner`。
- 文档形状：`id`（32 hex）、`name`、`created_at`/`updated_at`、`scenario_id`、`notes`、`investigator`、`log`、`pending_roll`。
- `PUT` **不能**改高生命/魔法/理智/属性/技能；`apply_engine_events` 只写回引擎已给出的 pending 与体征。
- 目录：`backend/data/sessions/`（gitignore；可用 `COC_SESSIONS_DIR` 覆盖）。
- 自检：`backend/scripts/check_sessions.py`。

### 0.2 大厅 · `frontend/src/pages/Lobby.tsx`

- 读 `getHealth()`；入口链到建卡 / 跑团 / 检索。
- `SessionsPanel`：`listSessions` 列出**全部**本机会话；可从 `sessionStorage` 建卡摘要新建、加载、写入剧本、克隆、删除。
- 文案已写明：「没有登录，也没有数据库。」
- `App.tsx` 顶栏无登录态；`client.ts` 的 `request` **不带** Authorization。

### 0.3 健康检查 · `backend/app/api/routes.py`

- 返回 `mysql: "unwired"`、`chroma: "unwired"`、`stage: "skeleton"`。
- 本批若加 auth 状态，用**新字段**（如 `auth: "file"` / `"sqlite"`），**不要**把 `mysql` 改成已接线装样子。

### 0.4 配置 · `backend/app/config.py` / `.env.example`

- 现有：`cors_origins`、`openai_*`。`.env.example` 已有 MySQL/Chroma 占位且注明「尚未接入」。
- 本批可增：`AUTH_SECRET`（或固定开发用盐）、`COC_USERS_DIR` / `COC_AUTH_DB` 之类**本地路径**；**不要**为了登录去读通 `MYSQL_*`。

### 0.5 AGENT / README 口径

- 「轻量存档」：JSON；不登录；不用 MySQL。
- 里程碑「再估」仍勾：**用户登录**。
- 勿提交：`.env`、`资料/`、`backend/data/sessions/`、密钥；本批新增的用户库文件同样须 gitignore。

---

## 1. 目标（本批验收范围）

### L1. 后端：轻量账号 + token（文件或 SQLite stub）

推荐 API（命名可微调，但须稳定并写入 AGENT）：

| 方法 | 路径 | 行为 |
|------|------|------|
| POST | `/api/auth/register` | `username` + `password` → 建用户；弱口令/重名 → 400 |
| POST | `/api/auth/login` | 校验通过 → 返回 `token` + `user`（至少 `id`、`username`） |
| GET | `/api/auth/me` | 带合法 token → 当前用户；无/坏 token → 401 |
| POST | `/api/auth/logout` | 可选：作废服务端 token（若用可撤销表）；纯 JWT 也可只清前端 |

实现约束：

1. **密码**：不可明文落盘。用标准哈希（如 `hashlib` + 盐，或 `passlib`/`bcrypt`——若加依赖须写进 `requirements.txt` 与 README，且自检可离线跑）。
2. **token**：任选其一并写死文档：
   - **不透明随机 token** 存服务端（文件/SQLite 的 `tokens` 表），鉴权时查表；或
   - **HMAC/JWT** 用 `AUTH_SECRET` 签名（开发默认可生成并写入 `.env.example` 说明，**勿**把真实密钥提交仓库）。
3. **存储二选一**（在 AGENT「改哪里」写清选了哪条）：
   - **A. 文件 stub**：`backend/data/users/`（或单 JSON）；gitignore。
   - **B. SQLite stub**：`backend/data/auth.sqlite`；gitignore；**禁止**本批改成 MySQL 驱动。
4. 实现落点建议：`backend/app/auth/store.py`（或 `users/store.py`）+ `backend/app/api/auth.py`，在 `main.py` `include_router`。
5. **依赖注入**：提供 `get_current_user`（可选：`get_optional_user`），从 `Authorization: Bearer <token>` 解析。

### L2. 会话与所有者（最小可用隔离）

在**不重写**会话引擎的前提下：

1. 会话文档增加可选字段 `owner_id`（字符串，对应用户 id）。旧文件无此字段视为「无主 / 本地遗留」。
2. 行为口径（实现时二选一并写进 AGENT；推荐 **R1**）：

| 方案 | 列表 | 读写删克隆 | 兼容 |
|------|------|------------|------|
| **R1（推荐）** | 已登录：只列 `owner_id == me`；未登录：只列无主会话（或空列表 + 提示去登录） | 已登录创建自动写 `owner_id`；改别人的会话 → 403/404 | 旧无主会话仍可被「未登录模式」看见，避免一次清空 |
| **R2** | 已登录才允许列/写会话；未登录会话 API → 401 | 全部新建带 `owner_id` | 更干净，但大厅需强制登录才能用存档 |

3. `create_session` / `list_sessions` / `get` / `update` / `clone` / `delete`：在 API 层传入当前用户（或 optional），**store 层**可增加 `owner_id` 过滤；**禁止**在 store 里掷骰或改生命规则。
4. `POST /api/game/act` 带 `session_id` 时：若会话有主且请求用户不匹配 → 拒绝写回（401/403）；无主会话保持现有行为（便于过渡）。**不要**在 game/act 里改 resolution。

### L3. 前端：大厅登录条 + 带 token 的 client

1. `frontend/src/api/client.ts`：
   - 增加 `register` / `login` / `me` / `logout`；
   - `request`（及需要鉴权的 `fetch`，含 `DELETE`、SSE `act`）自动附带 `Authorization: Bearer ...`（若 localStorage 有 token）；
   - token 键名固定并写进注释，例如 `coc-auth-token`。
2. `Lobby.tsx`（或小组件）：
   - 未登录：用户名/密码 +「注册」「登录」；说明「本机账号，数据在本地文件/SQLite，尚未接 MySQL」；
   - 已登录：显示用户名 +「退出」；会话列表按 L2 口径刷新；
   - 更新原「没有登录，也没有数据库」文案，改为符合现状（有轻量登录；会话仍 JSON；MySQL 未接）。
3. `App.tsx`：可选在顶栏显示简短登录态；**不要**为登录重做整站路由守卫到建卡/检索（规则查阅与建卡掷骰可仍匿名；**存档隔离**是本批重点）。
4. 未登录时规则 API（`/api/rules/*`、knowledge、scenarios、create/advise）**保持可匿名调用**——登录不得变成「没号就不能掷骰」。

### L4. 健康检查与自检

1. `GET /api/health` 增加例如 `auth: "file"` 或 `"sqlite"`（与实现一致）；`mysql`/`chroma` **仍** `unwired`；`stage` **仍** `skeleton`（避免无谓改掉 `check_skeleton` 期望，除非同步改骨架自检且 AGENT 写明——**默认不改 stage**）。
2. 新建 `backend/scripts/check_auth.py`（名称可微调），至少覆盖：
   - 注册 → 登录 → `me` 成功；
   - 坏 token → 401；
   - 用户 A 创建会话后，用户 B 不能读/改/删（若选 R1/R2 有主隔离）；
   - 未带 token 时 `/api/rules/characteristics` 或 `/api/health` 仍 200（匿名规则可用）；
   - **不**连接 MySQL；自检用临时目录（`COC_USERS_DIR` / `COC_SESSIONS_DIR` / 临时 sqlite）以免污染开发数据。
3. 回归：`check_sessions.py`、`check_skeleton.py`、`check_rules_core.py` 仍绿。

### L5. 文档同步

完成功能后**必须**同时更新 `AGENT.md` 与 `README.md`：

- 「当前状态 / 未接」：用户登录改为**已落地（轻量文件/SQLite）**；**MySQL、Chroma 仍未接**。
- 「硬约束 / 主要 API / 改哪里 / 目录树 / 技术栈 / 里程碑」：补 auth 路由、自检、gitignore 路径、token 头约定。
- README 人类摘要：大厅可注册登录；会话可按用户隔离；骰点仍匿名可测；数据库仍是本地 stub，不是 MySQL。

---

## 2. 建议文件清单（可按实现微调，禁止无关大扫除）

| 路径 | 动作 |
|------|------|
| `backend/app/auth/store.py`（或 `users/store.py`） | **新建** 用户 + token 持久化（文件或 SQLite） |
| `backend/app/api/auth.py` | **新建** register/login/me/logout |
| `backend/app/main.py` | **改** 挂载 auth 路由 |
| `backend/app/api/sessions.py` / `sessions/store.py` | **改** 可选 `owner_id` + 列表/读写隔离 |
| `backend/app/api/game.py` | **最小改** session 写回前校验所有者（若有主） |
| `backend/app/api/routes.py` | **改** health 增加 `auth` 字段；mysql/chroma 保持 unwired |
| `backend/app/config.py` / `.env.example` | **可选改** `AUTH_SECRET`、用户数据路径；MySQL 段仍标注未接入 |
| `backend/scripts/check_auth.py` | **新建** |
| `.gitignore` | **改** 忽略 `backend/data/users/` 或 `auth.sqlite` |
| `frontend/src/api/client.ts` | **改** token 存储与 Authorization |
| `frontend/src/pages/Lobby.tsx`（及可选小组件） | **改** 登录 UI + 文案 |
| `frontend/src/App.tsx` | **可选改** 顶栏登录态 |
| `AGENT.md` / `README.md` | **必须改** |
| `backend/app/rules/*` | **禁止改** 骰点与数值语义 |
| `backend/app/create/advise.py`、战技/弹幕/疯狂 | **不改** |
| MySQL 驱动 / Chroma 客户端 | **不做** |

---

## 3. 明确不做

1. **不接 MySQL**：不安装/启用 MySQL 连接池，不把用户表建到 `MYSQL_DB`；下一批再说。
2. **不接 Chroma**、不改向量检索。
3. **不改** `rules/*` 出目、难度、战技、弹幕、表ⅧⅨⅩ、建卡数值。
4. **不做** OAuth / 邮箱验证 / 第三方登录 / 验证码 / 复杂 RBAC。
5. **不做**「必须登录才能打开建卡或检索」的全站墙（存档可隔离；规则引擎保持可匿名测）。
6. **不**把用户密码、token、`auth.sqlite`、users JSON 提交进 git。
7. **不**升级 `stage` 到非 `skeleton`（除非同步改齐自检与两份文档且有明确产品理由——**默认保持 skeleton**）。
8. **不**借本批重做跑团 UI、KP 图或把会话正文整体迁出 JSON。

---

## 4. 验收标准（父代理/人类对照）

- [ ] 可注册、登录、`me`；错误密码/坏 token 有明确 401/400，不 Traceback 成 500。
- [ ] 密码非明文存储；用户数据在 gitignore 路径下。
- [ ] 已登录用户创建的会话带 `owner_id`；另一用户无法越权读写删（按所选 R1/R2）。
- [ ] 大厅能完成登录/退出并刷新会话列表；client 请求带 Bearer（有 token 时）。
- [ ] **匿名**仍可 `GET /api/health`、规则掷骰/建卡相关接口（至少 characteristics 或 health 自检覆盖）。
- [ ] `mysql`/`chroma` 在 health 里仍为 `unwired`；本批未连真实 MySQL。
- [ ] `check_auth.py` + `check_sessions.py` + `check_skeleton.py` + `check_rules_core.py` 通过。
- [ ] `AGENT.md` + `README.md` 已同步，且写明「轻量登录 / MySQL 仍未接」。

---

## 5. 硬约束（违反即回归）

1. 骰点与数值结算只走 `backend/app/rules/*`。登录层**禁止**介入出目、伤害、理智、技能点。
2. 本批用户库只用**文件或 SQLite stub**；**禁止**把 MySQL 接活装完成。
3. 会话生命/技能禁改规则不变；鉴权失败用 401/403，不要为了「方便」放开 `PUT` 改血。
4. 勿提交 `.env`、`资料/`、会话 JSON、用户库、密钥。
5. 用户未明确要求时不要 `git push` / 改 git config / `--force`。
6. 完成本次实现后必须同步 `AGENT.md` 与 `README.md`。

---

## 6. 建议实现顺序（给 Cursor）

1. 只读再确认：`sessions/store.py`、`api/sessions.py`、`Lobby.tsx`、`client.ts` 的 `request`、`main.py` 挂载、`.gitignore`。
2. L1：auth store + register/login/me；临时目录自检先绿。
3. L2：会话 `owner_id` + API 隔离；补 game/act 写回校验（若有主）。
4. L3：前端 token + 大厅登录条 + 文案。
5. L4：health 字段 + `check_auth.py` + 回归自检。
6. L5：同步两份文档；对照本文件清单自勾。

---

## 7. 给粘贴者的一句话

> 实现「轻量用户登录」：本地账号 + Bearer token（文件或 SQLite stub，**不接 MySQL**）；会话可选 `owner_id` 隔离；大厅可登录/退出；规则掷骰保持可匿名；做完跑 `check_auth.py` 并同步 AGENT.md + README.md。
