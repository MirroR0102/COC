# Cursor 提示词：Act kind 类型收紧

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照真源：

- 后端 `backend/app/api/game.py`：`ActIn.kind: str`（过宽）
- 前端 `frontend/src/api/client.ts`：`ActPayload.kind: string`；`Game.tsx` 的 `Kind` 联合**落后于实码**（缺 `autofire` / `semiauto` / `treatment` / `development` 等，部分靠射击子模式与独立按钮绕过）
- `graph/game.py` 已识别的 kind 以实码为准（含 skill、melee、maneuver、shot、semiauto、autofire、first_aid、medicine、sanity、insight、talk、wait、treatment、development、phobia、mania 等）
- 硬约束：本批**不改规则公式**；骰仍只走 `rules/*`；同步 AGENT+README；前端 `frontend-ui.mdc`
- **本批不做**新玩法（掩体接线、自救、消症、多目标）——若那些尚未合并，联合类型先包含**当前仓库已有**的 kind，并为后续预留文档说明

建议在弹幕多目标、寻找掩体之后做，以便联合类型一次收齐；若那些尚未落地，本批联合以**此刻实码**为准，并在文档写清。

---

## 0. 现状

### 0.1 问题

1. 后端接受任意字符串 `kind`，拼写错误可能落到「无法识别」的含糊路径或 500，而不是清晰 400。
2. 前端 `Kind` 与 `ActPayload.kind` 不一致，TypeScript 无法拦住错 kind。
3. 文档 API 表已列一串 kind，与类型定义未形成单一真源。

### 0.2 目标形态

- 后端：`ActKind = Literal["skill", "melee", ...]`（完整列表以 `graph/game.py` 结算分支为准，实现时打开文件核对，**禁止凭记忆漏项**）。
- `ActIn.kind: ActKind`；未知值 → FastAPI / pydantic 422 或显式 400，文案中文简述。
- 前端：导出同一套字面量联合（可手写对齐，不必 codegen）；`Game.tsx` 的 `Kind` 与 `ActPayload["kind"]` 统一。
- **不**借机删减已有 kind 行为。

---

## 1. 目标（最少可交付）

1. 单一清单（建议放在后端常量或注释 + 前端 `client.ts` 同步）覆盖当前全部可玩 kind。
2. 非法 `kind` 自检：POST act 期望 422/400，不写会话。
3. 每个合法 kind 至少有一条「能进图」的冒烟（可复用现有脚本抽样，不必为每个 kind 新建巨测）。
4. AGENT/README：写明「Act kind 已字面量收紧」；API 行与类型一致。
5. `npm run build` 与相关后端自检仍绿。

---

## 2. 实现顺序

### A. 盘点

- 打开 `graph/game.py`，列出所有 `kind ==` / `kind in` 分支，得到权威集合。
- 对照 `ActIn` 字段与前端入口，标出「仅 API / 仅内部」（如 `phobia`/`mania` 若只作表展开，仍应进 Literal，以免请求被误拒）。

### B. 后端

- 定义 `ActKind` Literal；`ActIn.kind` 改用它。
- 若图内仍有兜底 `else`，改为显式拒绝未知 kind（与 pydantic 双保险时二选一主路径，避免重复噪音）。

### C. 前端

- `ActPayload.kind` 改为联合类型；`Game.tsx` `Kind` 与 KINDS 对齐（治疗/幕间若用独立按钮，可将类型包含它们，不必强行塞进 Tabs）。
- 修编译错误；不改视觉皮肤。

### D. 自检与文档

- 新建 `scripts/check_act_kind.py`（或并入 `check_kp.py` 一小段）：非法 kind；抽样合法 kind 不因类型回归。
- AGENT/README 一句 + changelog。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/api/game.py` | `ActKind` Literal |
| `backend/app/graph/game.py` | 仅必要时：未知 kind 拒绝 |
| `frontend/src/api/client.ts` | `ActPayload.kind` |
| `frontend/src/pages/Game.tsx` | `Kind` / KINDS 对齐 |
| `backend/scripts/check_act_kind.py` | **新建**（名称可微调） |
| `AGENT.md` / `README.md` | 已落地 |

---

## 4. 明确不做

- 不改任何规则纯函数与结算数值
- 不借机实现寻找掩体/自救/消症/多目标
- 不引入 OpenAPI codegen 大工程（可手写 Literal）
- 不收紧到「每个字段按 kind 分模型」的 discriminated union 大重构（可列为后续；本批只收紧 kind 字面量）
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点仍只走 `rules/*`（本批几乎不碰骰）。
2. 玩家骰流程不变。
3. 同步 AGENT + README。
4. 前端跟 `frontend-ui.mdc`（本批以类型为主，勿改皮肤）。
5. 本批只做本文件范围。

---

## 6. 验收标准（可勾选）

1. [ ] `ActIn.kind` / 前端 `ActPayload.kind` 均为字面量联合，且与 graph 实码一致。
2. [ ] 非法 kind 返回 422 或 400；不写坏会话。
3. [ ] 新自检退出 0；`npm run build` 过；抽样旧自检（如 `check_kp.py`、`check_autofire_game.py`）仍绿。
4. [ ] AGENT/README 已更新且未把未做玩法勾成已做。

---

## 7. 环境

- 后端 8000 / 前端 5173；自检在 `backend/`。
- 勿提交密钥。

做完后汇报：Literal 完整列表、非法 kind 状态码、自检结果。
