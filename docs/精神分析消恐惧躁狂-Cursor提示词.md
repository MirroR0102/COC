# Cursor 提示词：精神分析消除恐惧 / 躁狂

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 `AGENT.md` 与 `README.md`。

对照规则真源（**以条文为准**）：

- `资料/rulebook-kb/keeper/08-sanity.md`「3.心理治疗」末段：**心理治疗也同样可以用来消除恐惧症或躁狂症**——每月末医生成功精神分析检定后，调查员再做理智检定；**两次都成功**则删除该恐惧/躁狂；**此项代替理智回复，不加 1D3 SAN**；任一失败无奖励；任一**大失败**失去 1D6 理智
- `资料/rulebook-kb/keeper/04-skills.md`「精神分析」：每月治疗、大失败关系破裂；**短期**克服恐惧是另一能力——本批以**永久删除条目**为主；短期压制可作为加分项，不做也不扣分
- 疗程批（`docs/不定性疯狂疗程-Cursor提示词.md`）曾写：**用精神分析单独消恐惧症/躁狂症……消症另批**——本批即该另批
- 已有：会话 `phobias` / `manias` 列表；表ⅨⅩ；`kind=treatment` 只管不定性每月护理；惩罚骰读会话条目
- 硬约束：骰只走 `rules/*`；玩家相关检定 pending/click；同步 AGENT+README；`frontend-ui.mdc`

---

## 0. 现状

### 0.1 已有

| 能力 | 路径 / 行为 |
| --- | --- |
| 条目来源 | 洞察展开表ⅨⅩ → 写入会话 phobias/manias |
| 惩罚 | `symptom_penalty.py` 读列表 |
| 不定性疗程 | `insanity_treatment.py` + `kind=treatment`；治愈**不清**恐惧/躁狂 |
| 精神分析代骰 | 疗程可选 `psychoanalysis` 代替护理百分骰（与「消症」不是同一流程） |

### 0.2 没有

- 无「本月专治恐惧/躁狂」结算函数
- 跑团页无「消除恐惧/躁狂」入口
- 无 `check_psycho_cure.py`（名称可微调）

### 0.3 规则口径（锁死）

**流程（每月一次，针对一条症状）：**

1. 选择目标：`target_kind=phobia|mania` + 条目 id（或列表下标）。
2. **精神分析检定**（治疗方技能值 `psychoanalysis`）：
   - 缺出目 → pending（文案区分：精神分析 / 消症）；玩家或 KP 点骰（产品：与其它玩家骰一样 `click`，除非 `auto`）。
   - 成功 → 进入步骤 3；普通失败 → 无效果；**大失败** → 病人 −1D6 SAN，并可标记治疗关系结束（复用 `treatment_blocked_next` 或独立 `psycho_relation_broken`，文档写清）。
3. **病人理智检定**（当前 san 为阈值）：
   - 缺出目 → 第二段 pending（`phase` 建议 `symptom_san`）；
   - 成功 → **删除**该条目；**不加** 1D3 SAN；
   - 失败 → 不删除；
   - 大失败 → −1D6 SAN。
4. 与不定性护理互斥提示：同一 UI 勿与「进行本月疗程」混成一次请求；每月叙事上各做各的（引擎可不强制日历，只保证单次请求语义正确）。

**不做：** 永久疯狂治疗、孤注一掷关狼蛛房等叙事枝、自动清空全部症状。

---

## 1. 目标（最少可玩）

1. 纯函数（可放 `insanity_treatment.py` 新函数或 `psycho_cure.py`）：输入技能值、出目、病人 san、目标条目 → 返回 pending / 删除结果 / san_delta / 阻断标记。
2. **`kind=psycho_cure`**（推荐独立 kind，避免污染 `treatment` 的 recovery 相位）接入 act；或 `kind=treatment` + `goal=remove_symptom`——**实现时二选一，全文一致**。
3. 会话：从 `phobias`/`manias` 移除对应项；san 写回；`PUT` 不能抬 san、不能偷偷删条目（删只经引擎 vitals）。
4. 跑团页：在已有恐惧/躁狂列表旁提供「本月尝试消除」；选一条 → 两次可能的点骰 → 成功后列表少一项，惩罚骰不再命中它。
5. 自检 + AGENT/README（疗程仍不清症；消症走新入口）。

---

## 2. 实现顺序

### A. 规则 + 自检

- 双 pending 相位；大失败 −1D6 用引擎 queue。
- 成功删除且 `san_gain==0`。

### B. act + store

- vitals：`phobias`/`manias` 全量或 `remove_phobia_id` 约定一种，与现有 `_append_symptom` 对称。
- stub 叙事克制。

### C. 前端

- 列表 + 按钮；phase 文案；`frontend-ui.mdc`；`npm run build`。

### D. 文档

- 勾选已落地；强调与 `kind=treatment` 不定性疗程的区别。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/insanity_treatment.py` 或新建 `psycho_cure.py` | 纯函数 |
| `backend/app/api/rules.py` | 可选直连 |
| `backend/app/graph/game.py` / `api/game.py` | kind / phase |
| `backend/app/sessions/store.py` | 删除条目写回 |
| `frontend/src/pages/Game.tsx` / `api/client.ts` | UI |
| `backend/scripts/check_psycho_cure.py` | **新建** |
| `AGENT.md` / `README.md` | 已落地 |

---

## 4. 明确不做

- 不改表ⅨⅩ正文与不定性护理成功阈值表
- 不把消症成功做成 +1D3 SAN（条文：代替理智回复）
- 不做短期「扫把柜十分钟」压制（可列后续）
- 不做自救、经济、弹幕多目标、掩体（各有专文）
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点只走 `rules/*`。
2. 精神分析与病人理智检定皆：无出目只 pending。
3. 同步 AGENT + README。
4. `frontend-ui.mdc`。
5. 本批只做本文件范围。

---

## 6. 验收标准（可勾选）

1. [ ] 选中一条恐惧/躁狂 → 精神分析点骰 → 理智点骰 → 双成功后条目消失且不因此 +1D3 SAN。
2. [ ] 任一步普通失败：不删除；大失败：−1D6。
3. [ ] 自检退出 0；惩罚骰在删除后不再触发该条；`npm run build` 过。
4. [ ] AGENT/README 写清与不定性疗程分离；疗程「治愈仍不清症」表述仍成立。

---

## 7. 环境

- 后端 8000 / 前端 5173；自检在 `backend/`。
- 勿提交密钥。

做完后汇报：kind/phase 命名、写回方式、自检结果、页面如何消掉一条恐惧验收。
