# Cursor 提示词：健康检查 stage 标签更新

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。本批只改 **health 的 `stage` 文案与相关自检/文档**，不改规则结算、不改 `.env`。

---

## 0. 现状

- `backend/app/api/routes.py` 与 `backend/app/main.py`（若仍有重复）里 `"stage": "skeleton"`。
- `routes.py` 注释写明：stage 故意留 skeleton 以便旧自检。
- 今日功能主路径已可玩（建卡、跑团、战技、半自动、登录、可选 MySQL/DeepSeek）；`AGENT.md`「未接」仍含 stage=skeleton。
- 自检里可能有 `scripts/check_skeleton.py` 或其它脚本断言 `stage == "skeleton"`——改标签时必须同步改断言，避免假绿或红。

---

## 1. 目标

1. 将 health 返回的 `stage` 改为更能反映现状的固定标签。推荐：**`playable`**（可玩主路径；未接项见 AGENT「未接」）。若你更想用 `mvp` / `alpha`，选定一个并在 AGENT/README 写死，全文一致。
2. 去掉「故意保持 skeleton」类过时注释；改成一句：stage 表示产品阶段标签，不作出目依据。
3. 更新所有断言 `skeleton` 的自检（改期望值，或改为「stage 为 playable 且 status=ok」）。
4. 同步 `AGENT.md` / `README.md`：当前状态写新 stage；「未接」去掉 stage 仍为 skeleton 那句。
5. **不要**根据 MySQL/LLM 是否配置动态改 stage（本机有密钥、仓库默认关闭——stage 应表示代码能力阶段，避免 CI/无库环境显示不一致）。llm/mysql 继续用各自字段报告。

---

## 2. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/api/routes.py` | stage 新值 + 注释 |
| `backend/app/main.py` | 若仍硬编码 skeleton，一并改 |
| `backend/scripts/check_skeleton.py` 及任何断言 stage 的脚本 | 同步期望 |
| `AGENT.md` / `README.md` | 同步 |

---

## 3. 明确不做

- 不定性疯狂疗程、Chroma 必开、改 DeepSeek/MySQL 逻辑
- 提交 `.env`、`git push`（除非用户另说）
- 为大改版重命名一堆 API

---

## 4. 验收标准

1. [ ] `GET /api/health` 的 `stage` 为新标签（推荐 `playable`），`status` 仍为 `ok`。
2. [ ] 相关自检退出 0；无残留「必须 skeleton」断言与文档矛盾。
3. [ ] AGENT「未接」不再提 stage=skeleton。

做完后汇报：新 stage 字符串、改动文件、自检命令与结果。
