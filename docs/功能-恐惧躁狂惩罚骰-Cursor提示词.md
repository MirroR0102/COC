# Cursor 提示词：恐惧 / 躁狂自动战斗与技能惩罚骰

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。按 **A → B → C → D** 顺序实现；每完成一项跑自检，全部通过后再同步 AGENT.md 与 README.md。

对照规则真源：

- 资料/rulebook-kb/keeper/08-sanity.md：潜在疯狂中，恐惧症除战斗或逃跑外一般加 **1 枚惩罚骰**；该惩罚**不**作用于理智检定或现实认知检定。躁狂相关接触时，未充分沉浸则动作加 **1 枚惩罚骰**，直到沉浸或远离诱因。
- 资料/rulebook-kb/keeper/16-appendices.md「疯狂的副作用」摘要：恐惧症须战斗或逃跑否则技能检定 1 惩罚；躁狂症须沉浸否则技能检定 1 惩罚。
- 硬约束：AGENT.md——出目与奖惩合成只走 ackend/app/rules/*（可用现有 
et_dice / 检定入口）；禁止 LLM 或前端 Math.random 改写惩罚枚数。

上一批（战技下拉 + bout 跳过）已验收。本批专门消掉「未接」里的：**恐惧或躁狂不会自动给战斗加惩罚骰**。

---

## 0. 现状（禁止臆造）

### 0.1 已有

- 
esolve_phobia_roll / 
esolve_mania_roll / 表ⅨⅩ 查找已有；InsightIn.expand_tables 可展开。
- 奖励/惩罚骰合成与射击/技能/战技路径已有；体格战技惩罚、连射累计惩罚已有。
- 会话可写回状态位与 out_rounds（上一批）。
- **没有**：调查员身上持久的 phobias / manias 列表；**没有**「面对恐惧源 / 未沉浸躁狂」时自动把 1 枚惩罚并入 penalty_dice；跑团页**没有**相关开关。

### 0.2 口径（本批锁死）

1. **持久症状**：人物可带 phobias: list[dict]、manias: list[dict]（至少含 id 或表序号、summary/
ame；与 
esolve_*_roll 返回字段对齐即可）。展开表或单独 phobia/mania API 成功后，**写回会话**（追加，不去重丢历史除非同 id）。
2. **潜在疯狂标记**：人物布尔 underlying_insanity（或文档统一的等价键）。本批**不**实现完整「不定性疯狂疗程」；允许：
   - 前端/API 显式传入或会话里已有该标记；
   - 以及/或者：正整数 out_rounds 发作中且症状为恐惧/躁狂时，视为「本轮适用副作用」的触发窗口之一。
3. **何时加 1 惩罚**（满足时对**本次**检定 penalty_dice 再 +1，再与奖励抵消；封顶规则仍走现有 net，不要另造第三套）：
   - **恐惧**：underlying_insanity（或本轮恐惧发作窗口）为真，且人物有恐惧症，且行动声明 **面对恐惧源**（acing_phobia_trigger=true），且**不是**「战斗或逃跑」豁免（phobia_fight_or_flee=true 则本批**不加**这枚恐惧惩罚）。
   - **躁狂**：同上窗口，有躁狂症，且 acing_mania_trigger=true，且**未**声明已沉浸（mania_immersed=true 则不加）。
4. **作用范围**：对 skill / melee / shot / maneuver（及若存在的同类攻击检定）生效。  
   **明确不加**：sanity、insight、现实认知类（若有）、纯 	alk/wait。
5. **一次最多**：恐惧与躁狂同时触发时，本批约定仍最多再 +1（不要叠成 +2），并在结果里写明 symptom_penalty: 1 与原因字符串；若你实现成分开两枚，必须在自检与 AGENT 写死并说明与附录「一个惩罚骰」摘要的取舍——**推荐最多 +1**。
6. **来源透明**：结算结果或 vitals 旁路字段标明惩罚来自恐惧/躁狂，避免和体格惩罚、玩家手动惩罚骰混淆。玩家手动 penalty_dice 仍可另加；本批自动枚数在服务端合并后再 
et_dice。

---

## 1. 目标

### A. 规则 helper（ackend/app/rules/）

新增纯函数（名称可微调，自检锁死），例如：

symptom_penalty_dice(*, phobias, manias, underlying_insanity, bout_rounds, facing_phobia_trigger, phobia_fight_or_flee, facing_mania_trigger, mania_immersed, kind) -> dict

返回至少：extra_penalty: 0|1、
easons: list[str]。  
无触发或 kind 豁免 → 0。不掷骰。

### B. KP / API 接线

- _prepare / _settle：在技能与战斗类路径把 extra_penalty 加进本次惩罚（在现有体格/连射逻辑之后或文档约定的明确顺序，自检锁死）。
- POST /api/game/act 与 rules 战斗/技能入口：透传上述布尔字段；缺省 false，旧客户端行为不变。
- insight / phobia / mania 成功写回会话人物的症状列表；不抬生命。

### C. 跑团页

- 展示已有恐惧/躁狂摘要（有则显示）。
- 勾选：面对恐惧源 / 战斗或逃跑；面对躁狂诱因 / 已沉浸。
- 可选：潜在疯狂开关（写回会话），便于联调；不定性疗程 UI **不做**。
- 提交战斗/技能时带上这些字段；理智检定不要带自动症状惩罚。

### D. 自检与文档

- 新建 ackend/scripts/check_symptom_penalty.py（或等价名）：  
  - 潜在疯狂 + 面对恐惧 + 非战斗逃跑 → skill/melee 的净惩罚比基线多 1；  
  - phobia_fight_or_flee=true → 不多加；  
  - sanity/insight → 不多加；  
  - 躁狂对称用例；  
  - 无标记/无触发 → 与旧行为一致；  
  - 会话写回后 GET 仍能读到 phobias/manias。
- 更新 AGENT.md「当前状态」与「未接」（去掉恐惧/躁狂自动惩罚那句）；README.md 摘要同步。

---

## 2. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| ackend/app/rules/sanity.py 或新 symptom_penalty.py | helper |
| ackend/app/graph/game.py | 合并惩罚；透传；写回症状 |
| ackend/app/api/game.py / sessions | 字段透传与持久化 |
| ackend/app/api/rules.py | 若技能/战斗直连 API 也需合并，则最小改动 |
| rontend/src/pages/Game.tsx | 勾选与展示 |
| rontend/src/api/client.ts | 类型 |
| ackend/scripts/check_symptom_penalty.py | 新建 |
| AGENT.md / README.md | 同步 |

---

## 3. 明确不做

- 不定性疯狂完整疗程、习惯恐惧累计、心理治疗疗程骰
- 半自动连射整轮 / 弹匣 / stage 改名
- 幻觉与现实认知整套（除非为了「惩罚不加在理智上」做豁免列表）
- 重写表ⅨⅩ或改 bout 跳过语义
- git push（除非用户说推送）

---

## 4. 验收标准

1. [ ] helper 与自检覆盖恐惧/躁狂/豁免/理智不加/缺省兼容。
2. [ ] 跑团页可声明触发与豁免；act 后结果能看出多了症状惩罚。
3. [ ] 症状列表能写回并再读会话。
4. [ ] check_symptom_penalty.py 与既有相关自检退出 0；
pm run build 通过。
5. [ ] AGENT/README「未接」已更新。

---

## 5. 环境

后端 pp.main:app @8000；前端 Vite @5173。不要把 .env 密钥提交进库。

做完后简短汇报：改动文件、自检命令与结果、文档是否已改。
