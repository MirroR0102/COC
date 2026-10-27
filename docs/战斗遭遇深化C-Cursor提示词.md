# Cursor 提示词：战斗遭遇深化 C（特殊护甲 · 咬住战技 · 扩敌）

把本文件**整份**粘贴进 Cursor 新对话（已打开 COC 仓库）。本包是方向「战斗/遭遇深化」的**第三包（C）**：在 B 已落地的武器扩表/单发故障/装弹之上，做**食尸鬼枪械伤害减半**、**咬住战技**，并再收录 2 个敌人平均值。做完自检全绿后再同步 `AGENT.md` 与 `README.md`。

**产品方向：** 战斗遭遇深化 B 已 PASS（步枪/12 膛、era 筛选、`resolve_shot` 故障、`kind=reload`、霰弹距离档）。本包按 B 文预告推进，仍**不做**遭遇状态机、多敌 AI、追逐、60° 几何、完整武器总表（留给 D）。

对照规则真源（**以条文为准，禁止凭记忆编表**）：

- `资料/rulebook-kb/keeper/14-monsters-gods.md`：食尸鬼、妖鬼、拜亚基条目（平均值；护甲/咬住原文）
- `资料/rulebook-kb/keeper/06-combat.md`：护甲先减伤害；战技与对抗 STR 挣脱
- 已落地敌人：`backend/app/rules/foes_data.py` / `foes.py`（`cultist` `ghoul` `deep_one`）；食尸鬼 `armor=0`，`specials` **只写文案**「枪械和抛射武器造成的伤害减半，向下取整」「咬住后每回合 1D4，本包不做成战技」——本包要改成真结算
- 已落地伤害：`apply_damage` 现为 `dealt = max(0, amount - armor)`，**无**枪械减半分支；近战/射击/半自动/全自动命中后都走它
- 已落地战技：`resolve_maneuver`（`effect` 含摔绊/夺取等）；有 `drain_*` 可选参数，**没有**「咬住不放 + 每回合持续伤 + 对抗 STR 挣脱」的现成 effect
- 跑团页：可载入敌人；`combatant()` 已传 `armor`/`impaling`；战技 UI 已有 `kind=maneuver`
- 硬约束：骰点与数值只走 `backend/app/rules/*`；玩家骰须 `pending`；完成须同步 AGENT + README；前端跟 `.cursor/rules/frontend-ui.mdc`

**本包做：**

1. **枪械/抛射伤害减半**：目标带标记时，在护甲结算前（或等价位置）把掷出的枪械伤害**向下取整减半**；近战刀棍等**不**减半
2. **食尸鬼咬住**：做成可结算的战技路径（推荐扩 `resolve_maneuver` 的 effect，或极窄新 kind）；成功咬住后每回合 1D4，对抗 STR 挣脱
3. **扩敌 2 个**（平均值）：妖鬼、拜亚基；拜亚基「紧咬吸血」本包可先文案 + 可选简化档（见口径），完整 3D10 STR 吸取允许极简或下一批
4. 自检锁减半与咬住；跑团页能选新敌人、能发动/挣脱咬住；AGENT/README 勾 C

**本包不做 / 后续预告：**

| 包 | 内容 |
| --- | --- |
| **D（预告）** | 遭遇状态机、多敌 AI、追逐、60° 几何、完整武器总表、自动装填 |
| 另文 | 施法、花费幸运、日常消费记账；拜亚基完整吸血回复规则若本包只做极简 |

---

## 0. 现状（禁止臆造；以仓库实码为准）

### 0.1 已有（A/B）

| 能力 | 路径 / 行为 |
| --- | --- |
| 武器 11 件 | `weapons_data.py`（含步枪/12 膛）；`?era=`；`select_weapon_band`；`reload_magazine` |
| 敌人 3 个 | `cultist`（synthetic）`ghoul` `deep_one` |
| 单发故障 / 装弹 | `resolve_shot(..., malfunction=)`；`kind=reload` + `POST /api/rules/weapons/reload` |
| 护甲 | 整数 `armor`，`apply_damage` 先减护甲 |
| 战技 | `kind=maneuver` → `resolve_maneuver` |
| 自检 | `scripts/check_weapons_foes.py`、`check_combat_sanity.py`、`check_act_kind.py` |

### 0.2 没有（本包要补）

- 食尸鬼枪械减半仍只是 `specials` 文案，射击打食尸鬼仍按全额再减 `armor=0`
- 无咬住状态机 / 每回合持续伤 / STR 挣脱接线
- 无妖鬼、拜亚基模板

### 0.3 规则口径（本包锁死）

#### A. 枪械与抛射伤害减半（食尸鬼原文）

原文（第十四章食尸鬼）：**「护甲：枪械和抛射武器造成掷出的伤害的一半，向下取整。」**

1. 在目标人物字典上落地可机读字段（任选一名写死，推荐）：
   - `firearm_damage_half: true`（spawn 食尸鬼时写入），或
   - `special_armor: "firearm_half"`
2. 结算顺序建议：**先**对「枪械/抛射」来源的掷出伤害做 `dealt = amount // 2`（向下），**再**减整数 `armor`（食尸鬼仍为 0）。深潜者等只有整数护甲的不受影响。
3. **哪些算枪械/抛射：** `resolve_shot` / `semiauto` / `autofire` 路径传入；徒手/近战武器/`resolve_melee` **不算**。若攻击方带 `firearm=True` 或 `weapon_id` 对应火器，亦可。禁止前端自己减半。
4. 贯穿/极限成功仍先按现有公式掷出「掷出的伤害」，再对这颗结果减半（与「掷出的伤害的一半」一致）。
5. 自检：固定 queue 使射击对食尸鬼掷出偶数伤 → HP 只掉一半；对同一目标近战全额。

#### B. 咬住（食尸鬼原文）

原文：**「咬住（战技）：如果食尸鬼的撕咬命中，它会咬住不放，不再使用爪子攻击。被咬住的受害者每回合会持续受到 1D4 点伤害。需要进行对抗 STR 检定，才能挣脱食尸鬼的撕咬，不再受到撕咬攻击。」** 格斗 40%，普通爪击 `1D6+DB`；咬住战技每回合 `1D4`。

推荐实现（写死一种）：

1. **扩 `resolve_maneuver`**：新增 `effect="bite_hold"`（展示名「咬住」）。攻击方用格斗；成功则：
   - 标记会话/结果：`bite_held=True`、`bite_holder_id`、`bite_damage="1D4"`（或写在 `combat_status`）
   - **当回合**是否立刻扣 1D4：按原文「每回合持续」——本包约定**咬住成功的当回合也扣 1D4**（与「每回合」含首回合的常见读法一致；若你对照后认为首回合不扣，自检与 `kp_note` 写死另一种，但二选一）
   - 爪击普通攻击仍走 `kind=melee`，不自动咬住
2. **挣脱**：`effect="escape_bite"` 或同一 kind 的 `action="escape"`：双方对抗 STR（可用现有对抗骰基础设施）；成功清除咬住标记；失败则本回合再受 1D4。
3. **玩家骰**：食尸鬼 `auto=True` 时攻击骰可由引擎掷；调查员挣脱须 `pending` 后点掷（与现有玩家骰口径一致）。
4. **禁止**本包做完整「被咬住期间攻击方失去其它爪击次数」的多攻 AI；结果里写 `kp_note`「守秘人应停用该食尸鬼本轮剩余爪击」即可。
5. Act kind：优先**不新增** kind，复用 `maneuver` + 新 effect；若必须新 kind，同步 `ActIn` / 前端 `ACT_KINDS` / `check_act_kind.py`。

#### C. 扩敌（平均值，对照原文）

保留 `cultist` `ghoul` `deep_one`。新增：

| id | 名称 | HP | 格斗 | 闪避 | 体格 | DB | 每轮 | 护甲 | damage | san_loss | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ghast` | 妖鬼 | 20 | 45 | 35 | 3 | 2D6 | 2 | 0 | `1D6` | `0/1D8` | 无特殊护甲；移动 10 |
| `byakhee` | 拜亚基 | 14 | 55 | 33 | 2 | 1D6 | 2 | 2 | `1D6` | `1/1D6` | 护甲 2；移动 `5`（飞行 16 只写 note） |

拜亚基「紧咬不放」吸血 3D10 STR：

- **本包最低要求**：`specials` 写清原文；可选提供 `effect="blood_drain_hold"` 极简档（对抗 STR 挣脱 + 每回合引擎掷 `3D10` 扣 STR，STR 到 0 标记死亡），**或**明确写「吸血完整结算留 D/另文」且自检只锁数据字段。
- **不要**本包做每日回血 `1D10+5` 的幕间疗养。

食尸鬼 spawn 时必须带上 `firearm_damage_half: true`（或选定字段），并更新 `specials`/`kp_note` 改为「已自动结算」而不再写「本包不结算」。

#### D. API / 前端

1. `GET /api/rules/foes` 列表出现新 id；`POST .../foes/spawn` 可吐出可战斗字典。
2. 跑团页敌人下拉含妖鬼/拜亚基；战技区可选「咬住 / 挣脱咬住」（或等价文案）。
3. 射击打食尸鬼时时间线/结果宜能看出减半（字段如 `raw_damage` / `after_half` / `note` 之一即可）。

---

## 1. 目标（最少可玩）

1. 射击食尸鬼：掷出伤害减半向下取整后再进 HP；近战不减半；深潜者仍只减 `armor=1`。
2. 食尸鬼可发动咬住；被咬者每回合受 1D4；对抗 STR 可挣脱。
3. `ghast` / `byakhee` 可 spawn 并用于现有近战/射击。
4. 自检退出码 0；`check_combat_sanity.py` / `check_act_kind.py` 不回归；`npm run build` 过。
5. AGENT/README：C 已落地；写明遭遇状态机 / 60° / 完整总表 / 自动装填 / 拜亚基完整疗养仍未做。

---

## 2. 实现顺序

### A. 伤害减半

- 扩展 `apply_damage`（或射击路径在调用前减半）：识别 `firearm_damage_half` + 来源是否火器。
- `spawn_foe("ghoul")` 写入该标记；更新 `specials` 文案。
- 自检：偶数伤减半；奇数向下；近战全额。

### B. 咬住

- `resolve_maneuver` 增 `bite_hold` / 挣脱；会话写回咬住状态（字段名写进 README）。
- 跑团页按钮；玩家挣脱 `pending`。
- 自检：咬住成功 → HP -1D4；挣脱成功清标记；失败再伤。

### C. 扩敌 + 文档

- `foes_data.py` 加 `ghast` `byakhee`；`check_weapons_foes.py`（或 `check_foes_c.py`）锁平均值。
- AGENT/README 勾 C、预告 D；提示词路径保留。

---

## 3. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `backend/app/rules/foes_data.py` / `foes.py` | 减半标记；扩 `ghast` `byakhee`；spawn 字段 |
| `backend/app/rules/combat.py` | `apply_damage` 火器减半；`resolve_maneuver` 咬住/挣脱 |
| `backend/app/graph/game.py` | 传火器来源标记；写回咬住状态；maneuver effect |
| `backend/app/api/rules.py` / `game.py` | 若 API 预览战技需新字段则补 |
| `frontend/src/pages/Game.tsx` | 新敌人；咬住/挣脱 UI |
| `frontend/src/api/client.ts` | 类型（仅必要时） |
| `backend/scripts/check_weapons_foes.py` 或 `check_foes_c.py` | 锁减半、咬住、新敌人 |
| `AGENT.md` / `README.md` | C 已落地 + 边界 |

---

## 4. 明确不做

- 遭遇状态机、多敌 AI、追逐、60° 几何、完整武器总表、自动装填
- 完整怪物图鉴（米-戈、古老者、修格斯等）
- 拜亚基吸血后的每日力量恢复、输血疗养细则（可文案）
- 改武器表、单发故障、装弹、幕间公式
- `git push`（除非用户明确说推送）

---

## 5. 硬约束回顾

1. 骰点与数值只走 `backend/app/rules/*`；禁止前端 `Math.random`、LLM 编怪物数值。
2. 数值必须能对照第十四章平均值与食尸鬼护甲/咬住原文。
3. 玩家相关检定仍 `pending` 后点掷。
4. 同步更新 `AGENT.md` 与 `README.md`。
5. 前端遵守 `.cursor/rules/frontend-ui.mdc`。
6. 本批只做本文件；不要顺手开包 D 或整章图鉴。

---

## 6. 验收标准（可勾选）

1. [ ] `spawn_foe("ghoul")` 带火器减半标记；射击偶数伤减半向下；近战不减半；深潜者护甲语义不回退。
2. [ ] 咬住成功后可持续 1D4；对抗 STR 挣脱成功清除、失败继续受伤；自检锁死。
3. [ ] `ghast` / `byakhee` 字段与附录平均值一致，可 spawn 并进入近战/射击。
4. [ ] 跑团页可选新敌人；可发动/挣脱咬住（或文档写死的等价操作）。
5. [ ] 相关自检退出码 0；`check_combat_sanity.py`、`check_act_kind.py` 不回归；`npm run build` 过。
6. [ ] AGENT/README 写清 C 已落地，并写明：遭遇状态机、60°、完整武器总表、自动装填、完整图鉴仍未做；提示词路径保留。

---

## 7. 环境

- 后端 `127.0.0.1:8000`，前端 `http://localhost:5173`。
- 自检在 `backend/` 下用 `.venv\Scripts\python.exe`。
- 勿提交 `.env` 或密钥；勿把 `资料/` 大段正文粘进可分发代码。

做完后汇报：减半字段名与结算顺序、咬住选了扩 maneuver 还是新 kind、新敌人 id、拜亚基吸血做到哪一档、自检摘要、页面上如何打一轮「射击食尸鬼减半 + 咬住/挣脱」。
