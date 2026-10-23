# Cursor 提示词：接入本机 DeepSeek + 自建 MySQL（coc_trpg）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。这是**本机配置与连通验收**，不是重写规则引擎。密钥只写入 `backend/.env`（已 gitignore），**禁止**把 API Key / 密码写进聊天、AGENT、README、提交或截图。

对照：

- COC 模板：`backend/.env.example`
- 密钥来源（只读、勿提交）：`C:\Users\LENOVO\Desktop\AI-Projects\ollama_contract_agent\.env`
- 已有能力：`COC_MYSQL_ENABLED` + `MYSQL_*`；LLM 用 `LLM_PROVIDER` / `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_MODEL`（叙事改写，**不出目**）

用户要求：用自己的 DeepSeek 账号 + 自己的 MySQL；**新建库 `coc_trpg`**，不要复用合同项目的 `contract_ai`。

---

## 0. 现状

- MySQL / LLM 代码路径已存在；默认关闭时 health 为 `mysql: unwired`、`llm: unwired`，会话走文件。
- 合同项目 `.env` 中已有 DeepSeek 与 MySQL 密码（键名是 `CLOUD_*` / `DB_*`，与 COC 不同）。

---

## 1. 目标（按序）

### A. 写 `backend/.env`（若不存在则从 example 复制）

从合同项目 `.env` **本机读取**后映射写入 COC（不要 echo 到终端明文）：

| 合同项目 | COC |
| --- | --- |
| `CLOUD_BASE_URL`（或等价） | `OPENAI_BASE_URL`（DeepSeek；以合同实机为准，常为 `https://api.deepseek.com`） |
| `CLOUD_API_KEY` | `OPENAI_API_KEY` |
| `CLOUD_MODEL`（实机可能是 `deepseek-flash`） | `OPENAI_MODEL` |
| — | `LLM_PROVIDER=openai` |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` | `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` |
| — | `MYSQL_DB=coc_trpg`（**不要**写成 `contract_ai`） |
| — | `COC_MYSQL_ENABLED=true` |

Chroma 本批保持默认关闭，除非用户另说。`CORS_ORIGINS` 保持 example。

写完后用脚本确认文件里已有非空 `OPENAI_API_KEY` 与 `MYSQL_PASSWORD`（只打印「已设置/未设置」，**禁止打印值**）。

### B. 创建空库 `coc_trpg`

在本机 MySQL（`127.0.0.1:3306`）创建库（若不存在）：

```sql
CREATE DATABASE IF NOT EXISTS coc_trpg DEFAULT CHARACTER SET utf8mb4;
```

用与 `.env` 相同的账号执行；失败则报告错误（无密码）。

### C. 迁移（可选但推荐）

若有文件会话/用户需要进库：按 README 跑

`backend\.venv\Scripts\python.exe scripts\migrate_file_to_mysql.py`

开关已开时不应只 print skip。无数据可跳过并说明。

### D. 连通验收

1. 重启或确保 uvicorn 读到新 `.env`（工作目录 `backend`）。
2. `GET http://127.0.0.1:8000/api/health`：
   - `mysql` 为 `ok`，`auth` 为 `mysql`（连上时）
   - `llm` 不再是单纯 `unwired`（以项目实际 health 字段为准；若仍显示 unwired，对照代码里判定条件改到「已配置密钥」的真实状态，**不要**为了绿而假报）
3. 最小冒烟：注册/登录或读会话一条；任选一次 `llm=true` 的叙事请求（若需额度），确认不报缺密钥。失败则修配置，不改规则出目。
4. **不要** `git add backend/.env`。可更新 `AGENT.md`/`README.md` 一句：「本机可开 MySQL+DeepSeek；默认仓库仍关闭；库名建议 `coc_trpg`」——**不含密钥**。

### E. 明确不做

- 不定性疯狂疗程、改 `stage` 标签（可另批）
- 提交或推送 `.env`
- 把合同库 `contract_ai` 当 COC 库用
- 重写 KP 图或规则引擎

---

## 2. 验收标准

1. [ ] `backend/.env` 已映射且 git status 不显示要提交密钥（或保持 ignored）。
2. [ ] MySQL 存在 `coc_trpg`；health `mysql=ok`。
3. [ ] DeepSeek 密钥已写入；health/LLM 路径能识别已配置。
4. [ ] 文档无明文密钥；AGENT 如需同步只写「本机可选」。

做完后汇报：改了哪些文件（`.env` 只说已更新）、建库结果、health JSON（可打码）、是否跑了迁移。不要打印密钥。
