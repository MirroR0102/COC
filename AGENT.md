# AGENT.md — 后续智能体唯一入口

新对话请**只读本文件**即可接着干活，不必先通读全仓，也不必依赖 `README.md` 里的智能体段落。

- 人类文档：`README.md`（项目介绍、启动、API 摘要）
- 智能体文档：本文件（约束、改哪里、待办、自检、收尾）
- 仓库：https://github.com/MirroR0102/COC ，默认分支 `main`
- 本机：后端 `127.0.0.1:8000`，前端 `http://localhost:5173`，API 文档 `/docs`
- 工作区以 `COC` 仓库为准（不要在并列的 langchain 笔记目录里改本项目）
- Cursor 用 `.cursor/rules/agent.mdc`（alwaysApply）把本文件设为新对话必读；不要另写一份 `AGENTS.md` 以免分叉

---

## 强制：用户任务完成后必须同步两份文档

**每完成一项用户明确要求的工作，必须同时修改 `AGENT.md` 与 `README.md`。** 禁止只改其中一个。这是硬约束，不是建议。

收尾检查（完成功能 / 修 bug / 改流程之后、准备告诉用户「做完了」之前）：

1. **`AGENT.md`（本文件）**
   - 勾选或改写「当前待办 / 已完成」
   - 若改了骰点、图节点、API、标记、自检脚本：更新对应章节
   - 若新增硬约束或回归点：写入「硬约束」
2. **`README.md`**
   - 人类能看见的能力摘要、待办、启动方式、架构/API 若有变，必须同步
   - 目录结构里若新增人类需要知道的入口文件，补一行
3. **口径一致**：两份文件对「谁掷骰、待办还剩什么、主要 API」不得互相矛盾
4. **即使对外行为没变**（纯重构、修脚本类型、文案）：也要在两份文件各留一句准确状态（例如待办未变、已完成摘要仍成立），不能假装没发生过文档义务

未同步这两份文件，视为任务未完成。

---

## 项目方向

整仓已推倒。2026-10-17 清空旧 `backend/`、`frontend/`，重建为可启动的骨架。`资料/`（含 `rulebook-text/`、`rulebook-kb/`）保留，未改规则正文。

规则真源 = `资料/rulebook-kb/`（keeper + investigator）。数值结算只走 `backend/app/rules/*`。d100、技能检定、建卡派生值、职业技能点、战斗和理智损失已经落地。KP 图会在玩家出目之后叙事。会话默认是本地 JSON。MySQL 和 Chroma 只有显式打开并且连得上才启用，连不上就退回文件和关键词。剧本是仓库里的原创短篇，只提供开场和场景，不代替检定。

### 当前状态（2026-10-26）


- **前端 shadcn 重建已落地**：Vite + React 18 + TypeScript + React Router + Tailwind CSS + shadcn/ui。大厅、建卡、剧本、检索、跑团已改用 `frontend/src/components/ui` 与 `fields.tsx`。暗色克苏鲁色板在 `frontend/src/index.css` 的 CSS 变量里。这次只改界面，**不改后端 API**。提示词：`docs/阶段-前端shadcn重建-Cursor提示词.md`。约定：`.cursor/rules/frontend-ui.mdc`。
- **M0 骨架已落地**：FastAPI `127.0.0.1:8000`，React `http://localhost:5173`，`GET /api/health`。健康检查的 `stage` 是 `playable`，表示主路径可玩。这个标签不随本机是否配置 MySQL 或密钥变化；未接项仍看「未接」。它不作出目依据。
- **M1 规则侧已落地**：检定、建卡派生、职业技能点、战斗、理智。自检 `scripts/check_rules_core.py`、`scripts/check_occupations.py`、`scripts/check_combat_sanity.py`。
- **M2 KP 图已落地**：LangGraph。行动若要检定，先 `pending_roll`，玩家提交出目或点掷后才结算并叙事。自检 `scripts/check_kp.py`。
- **M3 UI 已落地**：大厅读健康检查；建卡向导走属性、派生、职业技能和确认；跑团对话流在 `pending_roll` 后等玩家点「掷骰」。浏览器里走过大厅、合法技能提交、非法点数 400、技能先暂停再出目。
- **M4 检索已接入叙事**：`GET /api/knowledge/search` 与 `POST /api/knowledge/ask` 仍只返回摘录。结算完成、没有 `pending` 时，`narrate` 再按行动种类检索 keeper 章节，最多两条短摘录。默认是固定句加引用；`llm=true` 且有密钥时，模型只能根据已结算结果和这些摘录改写。待掷不检索。目录缺失或检索失败时退回原来的固定句。自检 `scripts/check_knowledge.py`、`scripts/check_kp_knowledge.py`。
- **轻量存档已落地**：`backend/data/sessions/*.json`。可创建、读取、改备注、整场克隆、只克隆角色、删除。不存在的 id 返回 404。`PUT` 不能改高生命、魔法、理智或技能。带 `session_id` 的 `POST /api/game/act` 只把引擎已经给出的待掷和体征写回。已登录创建的会话带 `owner_id`；别人读改删或写回得到 403，未登录碰到有主会话得到 401。没有 `owner_id` 的旧会话仍只在未登录时列出。自检 `scripts/check_sessions.py`。
- **剧本选择已落地**：`backend/scenarios/*.md` 是可提交的原创短篇，不是市售模组。大厅可选本并写入会话的 `scenario_id`；跑团可读取开场摘录。不存在的剧本 id 返回 404。未知剧本号不能写入会话。自检 `scripts/check_scenarios.py`。
- **规则底稿仍在**：`资料/rulebook-text/` 全文 + `资料/rulebook-kb/` 章节切块。
- **奖励骰与惩罚骰已落地**：对照 `keeper/05` 第 5.8 节。一枚奖励与一枚惩罚抵消；净奖励在额外十位里取较低结果，净惩罚取较高结果。`00` 先读成 100 再比较。自检 `scripts/check_bonus_penalty.py`。
- **战技已落地**：对照 `keeper/06` 第 6.3 节和附录战技摘要。体格每低 1 级加 1 枚惩罚骰，低 3 级或更多则无法发动。成功等级比较与近战相同。缴械、击倒、抱摔、拖拽、持续劣势只改状态。撞落和推出窗外默认也只改状态；调用方同时给出坠落高度和材质时，才按表Ⅲ结算坠落伤害。吸取属性只扣 STR、CON、POW、DEX、APP。旧名「持续伤害」记成持续劣势，不每轮扣血。反击成功仍按普通近战伤害结算。自检 `scripts/check_maneuver.py`。
- **连射惩罚封顶已落地**：净惩罚超过 2 枚时停在 2，多出的每枚把难度按常规、困难、极难、大成功、不可能升级。到顶后不再升。自检 `scripts/check_autofire_difficulty.py`。
- **全自动弹幕已落地**：一组上限是射击技能的十分之一，至少 3 发。短点射固定 2 或 3 发。换目标按间距浪费弹药，不改惩罚。常规或困难成功命中一半，极难成功全部命中且前一半贯穿；难度已是极难时极难成功不贯穿。故障后停火，卡壳另掷 1D6。复用上面的惩罚封顶，不改单发射击。自检 `scripts/check_autofire_barrage.py`。
- **寡不敌众已落地**：本轮闪避或反击次数达到目标每轮攻击次数后，后续近战攻击加 1 枚奖励骰。远程不加。`immune_outnumbered` 为真不加。次数由调用方传入。
- **掩体已落地**：寻找掩体是闪避检定。成功才让射击者承受 1 枚惩罚；无论成败都失去下一次攻击，每轮多攻则失去全部攻击机会。半遮掩由射击的 `half_hidden` 传入。不改生命，也不做材质护甲。
- **临时疯狂扣轮与表Ⅶ已落地**：智力检定成功后，引擎在 1D10 小时之后再掷 1D10 战斗轮和 1D10 症状。默认只标记恐惧或躁狂，不展开百表。失败不掷这些骰。表Ⅶ的正整数战斗轮会拦住主动攻击和战技；表Ⅷ的空战斗轮不拦。
- **表ⅧⅨⅩ已落地**：`symptom_table=viii` 是总结症状，没有战斗轮。`expand_tables=true` 时，9 和 10 再查表Ⅸ或表Ⅹ。出目 N 对第 N 条，100 是双零。不自动改生命、物品或角色卡。自检 `scripts/check_sanity_tables.py`。
- **建卡顾问已落地**：`POST /api/create/advise`。种类是起名、背景、解释、点数思路、职业建议、润色、剧本建议。`llm` 默认 false，只返回固定中文文案；数字只复述请求里已有的 context，或只读职业表和剧本目录。无密钥时 `llm_used=false`，并写明未调用模型。解释和点数思路最多带两条短摘录，规则库打不开也不失败。剧本 id 只来自 `list_scenarios()`，职业 id 只来自 `list_occupations()`。模型文字若声称已加点、已掷骰、给出伤害，或写出目录里没有的 id，就丢掉，仍用模板。不调用 `allocate_skills`，响应里没有技能表。建卡页复选框默认关闭，关闭时不发请求。填入姓名或背景只改文案，备注进会话的 `notes`，不加生命。自检 `scripts/check_create_advise.py`。
- **轻量登录已落地**：`POST /api/auth/register`、`/login`、`/logout` 和 `GET /api/auth/me`。默认账号和可作废 token 在 `backend/data/users/`（gitignore）。密码只存 PBKDF2 哈希。请求带 `Authorization: Bearer`，前端键名 `coc-auth-token`。默认健康检查 `auth` 为 `file`。建卡、检索和规则掷骰仍可匿名。自检 `scripts/check_auth.py`。
- **MySQL 与 Chroma 可选已落地**：`COC_MYSQL_ENABLED` 和 `COC_CHROMA_ENABLED` 默认 false。关着时 health 的 `mysql` / `chroma` 是 `unwired`，行为与文件账号、JSON 会话、关键词检索相同。MySQL 打开并且连得上时，`mysql` 为 `ok`，`auth` 为 `mysql`，用户、token 和会话正文进库；会话仍是整份 JSON，隔离和禁改生命不变。连不上时 `mysql` 为 `error`，可带不含密码的 `mysql_error`，业务退回文件，`auth` 仍是 `file`。Chroma 打开并且集合可用时，`chroma` 为 `ok`，`knowledge.backend` 为 `chroma`，分数是 `1/(1+距离)`。失败或未安装时退回关键词，`chroma` 为 `error` 或 `fallback`。不在启动时自动导入。需要时跑 `scripts/migrate_file_to_mysql.py`，开关关着只打印 skip。依赖 PyMySQL、chromadb 不在默认安装里。自检 `scripts/check_mysql_chroma.py`。没有测试库时成功路径 skip，退出码仍是 0。本机可以打开 MySQL 和 DeepSeek；仓库默认仍关闭；库名用 `coc_trpg`。本机这个库里原来已有别的表，本项目账号写在 `coc_users`，不改原来的 `users`、角色和旧会话。写了 `OPENAI_API_KEY` 时 health 的 `llm` 为 `configured`，没有密钥仍是 `unwired`。`configured` 只表示配置里有密钥，健康检查不会为了显示 ok 去调用模型。密钥和数据库密码只留在 gitignore 的 `.env`。
- **战技下拉与发作跳过已落地**：跑团页两个战技下拉都有持续劣势、撞落、推出窗外、吸取属性。没选这些效果时，请求体仍和原来的缴械等战技一样。持续劣势可选方向，默认目标承受 1 惩罚；页面不因此自动改后续骰。撞落和推出窗外的高度、材质都空着时只记状态。吸取属性带属性、骰式，永久默认勾上；POW 对抗仍等点击，页面不掷骰。战技 `applied` 之后，会话记下对应人物的状态，以及已经结算的属性变化。`PUT` 仍不能抬高生命或属性。调查员 `bout_rounds` 为正整数时，近战、射击、战技在结算前被拒绝，不产生 `pending_roll`，也不扣轮。`kind=wait` 是「跳过本轮」，只把正整数减 1，不掷骰。`None` 不是发作。交谈、技能、理智、智力和治疗不拦、不扣。自检 `scripts/check_bout_skip.py`。
- **恐惧与躁狂惩罚已落地**：`symptom_penalty_dice` 不掷骰。潜在疯狂，或正整数战斗轮且症状是恐惧/躁狂，再加人物已有的恐惧症或躁狂症，并且本次声明面对诱因，才加惩罚。战斗或逃跑不加恐惧惩罚；已经沉浸不加躁狂惩罚。两条同时触发仍只加 1 枚，先并入 `penalty_dice`，再走现有净骰、体格惩罚和连射封顶。理智、智力和交谈不加。半自动也先加这 1 枚，再按发累计。结果带 `symptom_penalty` 和原因。展开表或 `kind=phobia` / `mania` 后按 id 追加进会话，同 id 不重复。自检 `scripts/check_symptom_penalty.py`。
- **半自动连射与弹匣已落地**：`resolve_semiauto` 只打一个目标，第 1/2/3 发的累计惩罚是 0/1/2，再走现有封顶。跑团页可选「手枪连射 / 半自动」，发数 1 到 3。缺一发出目就停在这一发，点一次只掷这一发。调查员有整数 `magazine` 时，单发和半自动在整轮结算后扣减；不够打的后续发数截断。缺这个字段或为 `null` 的旧档不扣弹。`PUT` 可以改弹匣，仍不能抬高生命。自检 `scripts/check_semiauto_ammo.py`。
- **不定性疯狂疗程已落地**：`resolve_indefinite_treatment_month` 在 `backend/app/rules/insanity_treatment.py`。私人护理 01–95 成功，96–00 拒绝；收容机构默认 01–50 成功、51–95 无疗效、96–00 拒绝，阈值可在 5–95。成功由引擎加 1D3，再暂停等玩家的理智检定，成功才把 `underlying_insanity` 清掉。拒绝失去 1D6，并让下一次疗程空转。精神分析技能可以代替百分骰，大失败同样失去 1D6 并挡下个月；它不缩短月数。一日内损失达到起始理智五分之一时，`kind=sanity` 写回会自动打开潜在疯狂。恐惧和躁狂列表不因治愈而清空。`PUT` 仍不能抬理智。跑团页在潜在疯狂下点「进行本月疗程」。自检 `scripts/check_indefinite_treatment.py`。提示词：`docs/不定性疯狂疗程-Cursor提示词.md`。
- **幕间成长已落地（原「战利品」）**：这里的战利品就是 COC7 §5.11 的技能成长，不是掉落、商店或经济。成功使用技能且净奖励骰不大于 0 时，会话 `skill_marks` 记下该技能，同一技能只留一个。克苏鲁神话和信用评级永不标记。对抗只有胜者标记。`used_luck` 为真时不标记，没有幸运花费系统。`kind=development` 对每个标记做一次玩家百分骰；缺出目只暂停。出目高于当前技能或大于 95 时，引擎加 1D10，可以超过 100。从低于 90 跨到 90 及以上时，引擎再加 2D6 理智，不超过 99；本来已经不低于 90 的技能不再发这枚奖励。结束后擦掉全部标记。`PUT` 仍不能改技能或理智。经济回顾已单独落地，见幕间补全 B。背景编辑已单独落地，见幕间补全 C。神话书已单独落地，见幕间补全 D。花费幸运改出目仍没做。幸运回复、习惯恐惧和四月训练已单独落地，见下。自救是另一项，见下。跑团页可看标记并点「幕间成长」。自检 `scripts/check_development.py`。提示词：`docs/幕间成长-Cursor提示词.md`。
- **全自动弹幕跑团页已落地**：射击方式增加「全自动」和「短点射」。`POST /api/game/act` 的 `kind=autofire` 复用 `resolve_autofire`、`plan_autofire_barrages` 和 `cap_penalty_escalate_difficulty`，不改分组或命中公式。缺某一组出目只返回 `pending_roll`（`kind` 为弹幕，带 `check_index`），`click=true` 一次只补下一组。整轮没有待掷时，才用 `note_spent_round` 把 `magazine_left` / `ammo_spent` 写回会话里已有的 `magazine`；待掷不扣弹。弹匣为 0 时走 `empty_magazine`。没有 `magazine` 的旧档不扣弹。正整数战斗轮拒绝弹幕，与射击相同。直连 `POST /api/rules/combat/autofire` 仍不写会话。自检 `scripts/check_autofire_game.py`。提示词：`docs/全自动弹幕跑团页-Cursor提示词.md`。
- **全自动多目标已落地**：跑团全自动可加最多三个目标，每行填写发数、与上一目标的间距和半遮掩。第一段间距不计。间距只浪费弹药。短点射仍只能单目标，多目标返回 400。整轮结束后弹匣按耗弹（含浪费）扣减。自检 `scripts/check_autofire_multitarget_ui.py`。提示词：`docs/弹幕多目标UI-Cursor提示词.md`。
- **寻找掩体跑团页已落地**：`POST /api/game/act` 的 `kind=seek_cover` 复用 `resolve_seek_cover`。缺出目只暂停。点「掷骰」后做闪避检定。成功才标记下一次射击可以半遮掩，页面会勾上半遮掩；无论成败都失去攻击机会，每轮攻击多于 1 次则失去全部。不改生命，不写会话掩体字段。正整数战斗轮与射击一样拒绝。自检 `scripts/check_seek_cover_game.py`。提示词：`docs/寻找掩体跑团页-Cursor提示词.md`。
- **Act kind 已收紧**：`ActIn.kind` 与前端 `ActPayload.kind` 都是同一套字面量：skill、melee、maneuver、shot、reload、semiauto、autofire、seek_cover、first_aid、medicine、sanity、insight、talk、wait、treatment、development、self_help、psycho_cure、luck_recover、habit_fear、training、economy、background、tome_skim、tome_study、learn_spell、phobia、mania。非法 kind 返回 422，不写会话。自检 `scripts/check_act_kind.py`。提示词：`docs/ActKind类型收紧-Cursor提示词.md`。
- **幕间自救已落地**：`resolve_self_help` 在 `backend/app/rules/self_help.py`。`kind=self_help`。支柱不能含恐惧、躁狂、创伤或克苏鲁神话。玩家先做理智检定；动用关键连接时这枚检定有 1 枚奖励骰。失败失去 1 点理智，并提示改背景；若动用了关键连接则失去它。成功由引擎加 1D6，不超过 `99 - 克苏鲁神话`（没有神话技能时上限 99）。动用关键连接并且成功时，清掉潜在疯狂。出目 01 可以带一条新的关键连接。成功也可以把这条支柱收成关键连接。会话字段是 `key_connection` 和 `background_anchor`。`PUT` 仍不能抬理智。经济回顾已落地，见幕间补全 B。背景编辑已落地，见幕间补全 C。神话书已落地，见幕间补全 D。花费幸运改出目仍未做。幸运回复、习惯恐惧和四月训练已落地。自检 `scripts/check_self_help.py`。提示词：`docs/幕间自救回SAN-Cursor提示词.md`。
- **精神分析消除恐惧或躁狂已落地**：`resolve_psycho_cure` 在 `backend/app/rules/psycho_cure.py`。`kind=psycho_cure`，与 `kind=treatment` 的不定性疗程分开。先做精神分析，通过后再做病人的理智检定。两次都成功才按 id 删掉这一条，`san_gain` 为 0，不加 1D3。任一步普通失败不删除。任一步大失败由引擎减 1D6；精神分析大失败另记 `psycho_relation_broken`。`PUT` 不能抬理智，也不能靠保存删条目。删掉之后，惩罚骰不再因为这一条触发。不定性疗程治愈仍不清恐惧或躁狂列表。自检 `scripts/check_psycho_cure.py`。提示词：`docs/精神分析消恐惧躁狂-Cursor提示词.md`。
- **幕间补全 A 已落地**：`kind=luck_recover` 是幸运回复。缺出目只暂停。出目大于当前幸运时引擎加 1D10，不超过 99；小于等于则不加。会话写回 `stats.LUCK`。`PUT` 不能改属性。`kind=habit_fear` 把账本每条已损失各减 1，没有玩家骰。会话字段是 `habit_fear`：`creature`、`lost`、`cap`。理智检定带上存在名字时，实际损失不超过剩余额度，并写回累计；已有条目沿用账本里的上限。`kind=training` 是四月训练，对一项技能做一次成长检定。高于技能或大于 95 才加 1D10，可以超过 100，不因跨过 90 加理智，也不动成长标记。克苏鲁神话和信用评级拒绝。`PUT` 不能改技能或账本。背景编辑已落地，见幕间补全 C。神话书已落地，见幕间补全 D。花费幸运改出目仍未做。自检 `scripts/check_luck_recover.py`、`check_habit_fear.py`、`check_training.py`。提示词：`docs/幕间补全A-Cursor提示词.md`。
- **幕间补全 B 已落地**：`kind=economy` 是经济回顾。七种结果是 `struck_rich`、`improved`、`unchanged`、`belt_tightening`、`selling_assets`、`hard_times`、`ruined`。骰点由引擎掷，没有玩家待掷。现金按结算后的信用评级加入余额；角色卡还没有现金时，现金等于表值，不是再加一次。工作变动才按表重算其他资产。发家保留已经提高的资产，变卖保留卖剩下的资产。哈维例：信用评级 41、现金 80、其他资产 50，变卖出目 7 后信用评级 34、现金 148、其他资产仍是 50。生活水平和消费水平跟着最终信用评级。会话字段是 `cash`、`assets`、`spending_level`、`living_standard`、`economy_hard_times`。信用评级写回技能「信用评级」。`PUT` 不能改信用评级、现金、资产、消费水平或生活水平。不逐笔记日常开销，也不自动连做下一次回顾。花费幸运改出目和日常消费记账仍未做。神话书已落地，见幕间补全 D。自检 `scripts/check_economy.py`。提示词：`docs/幕间补全B-Cursor提示词.md`。
- **幕间补全 C 已落地**：`kind=background` 是幕间背景编辑。操作是 `add`、`update`、`delete`、`set_key`、`clear_key`。玩家只能增改删自己的六种条目：形象描述、思想/信念、重要之人、意义非凡之地、宝贵之物、特质。`source=keeper` 或 `locked=true` 的条目不能改、不能删。恐惧和躁狂不能在这里删除，仍走 `kind=psycho_cure`。会话字段是 `background_entries`，每条有 `id`、`category`、`text`、`source`、`locked`。关键连接仍是顶层 `key_connection`，另有 `key_connection_entry_id` 指向条目。删掉当前关键连接那一条时，连接一并清空。改那一条正文时，连接文本跟着变。没有玩家待掷。`PUT` 不能改关键连接，不能拆锁定条目，也不能清掉恐惧或躁狂。自救公式不变，会读到新的关键连接。花费幸运改出目和日常消费记账仍未做。神话书已落地，见幕间补全 D。自检 `scripts/check_background.py`。提示词：`docs/幕间补全C-Cursor提示词.md`。
- **幕间补全 D 已落地**：`kind=tome_skim` 是泛读，`kind=tome_study` 是精读，`kind=learn_spell` 是学法术。内置样例 `ibon_en_incomplete` 是伊波恩之书英文残本：理智损失 `2D4`，泛读 +3，精读 +8，神话等级 33，32 周，法术提示只有「时空门创建术」和「刀具附魔术」。短测样例是 `azathoth_and_others`。其它书只带请求里的同等字段，不把第十一章全书目写进代码。泛读先做语言检定，默认困难；缺出目只暂停。读懂后，相信者由引擎掷书上的理智损失，不再另做理智检定。不信者仍加神话并降低最大理智，但不扣这次理智损失；当前理智若高于新上限，仍压到上限。最大理智是 `min(原上限, 99−新神话)`。同一本书不能再拿一次泛读。精读没有玩家骰，这一段结束就结算。周数按 `study_weeks × 2^(轮次−1)` 显示，第一轮 32，第二轮 64。神话低于书的等级加精读点数，否则只加泛读点数。语言名打一个成长标记，不自动做幕间成长。学法术必须已经泛读，而且名字在提示里。默认由引擎掷 `2D6` 周，玩家做困难智力；缺出目只暂停，暂停时还不掷周数。学会才写入 `spells`，失败不学会，学习本身不扣理智。同一时段只研究一本，`tome_study_active` 记书号；`abandon=true` 才放下，不收回已经泛读的进度。会话还有 `tomes`、`spells`、`san_max` 和技能「克苏鲁神话」。哈维例：神话 0→3，`2D4` 出 6，理智 70→64，最大理智 96。`PUT` 不能改神话技能、理智、最大理智、法术或书的进度。自救公式不变，会读到新的神话值。不做施法，不花费幸运，不记账日常开销。自检 `scripts/check_mythos_tomes.py`。提示词：`docs/幕间补全D-Cursor提示词.md`。
- **战斗遭遇深化 A 已落地**：武器子集和三名敌人接到现有近战、射击，没有新的 `kind`。武器是徒手、黄铜指虎、小型棍棒、大型刀具、中型刀具、.38 左轮、.38 自动手枪、20 号双管霰弹枪。左轮伤害 `1D10`、贯穿、故障 100、装弹 6；大型刀具 `1D8` 且贯穿；徒手 `1D3` 不贯穿。伤害加值仍走人物的 `db`，不写进伤害骰。20 号双管按附录最近档套用 `2D6`，10/20/50 码的 `2D6/1D6/1D3` 也在 `damage_bands` 里，这一行不贯穿。敌人是人造邪教徒（`source=synthetic`，非第十四章）、食尸鬼、深潜者，都用平均值。食尸鬼生命 13、格斗 40、体格 1、伤害加值 1D4、每轮 3 攻，护甲先记 0。深潜者护甲 1、格斗 45、伤害 `1D6`。跑团页可选武器和敌人；`combatant()` 带上 `impaling`、`armor`，火器再带 `malfunction`。默认不覆盖已有弹匣。会话可记 `encounter` 名单，只供刷新回填，不改调查员生命。完整武器总表、60° 几何、自动装填、遭遇状态机仍未做。食尸鬼减半和咬住见战斗遭遇深化 C。价格、距离档和单发故障见战斗遭遇深化 B。自检 `scripts/check_weapons_foes.py`。提示词：`docs/战斗遭遇深化A-Cursor提示词.md`。
- **战斗遭遇深化 B 已落地**：在 A 的八件武器上增加 `.30-06` 栓动步枪、加兰德 M1/M2、12 号双管霰弹枪。栓动和加兰德都是 `2D6+4`、110 码、贯穿、故障 100；装弹量分别是 5 和 8。加兰德时代是 `postwar` 与 `modern`，1920 年代价格为空。12 号双管默认近档 `4D6`，中远是 `2D6` / `1D6`，不贯穿。每件武器补了 `price_1920s`、`price_modern` 和 `era`。徒手时代是 `any`，所以每个时代筛选都还在。`GET /api/rules/weapons?era=1920s` 留下栓动步枪、排除加兰德。不认识的时代返回空列表和 200。`select_weapon_band` 按 0、1、2 取近中远；20 号中档是 `1D6`。单发 `resolve_shot` 增加可选 `malfunction` 和 `fault_kind`，仍用弹幕那套门槛：攻击骰达到故障值就停火，不另掷故障骰，也不扣血。卡壳记 1D6 轮和维修文案，哑弹不掷。这一发已经击发，所以单发故障仍扣 1 发；空仓仍先返回空弹匣。半自动和全自动公式不改，卡住的弹幕组仍然不算已开火。命中不会把弹匣填回装弹量。`kind=reload` 花一个动作装满或塞 1 发，不掷骰，不改生命。有 `weapon_id` 时容量以武器表为准。非火器拒绝。同一函数也有 `POST /api/rules/weapons/reload`，那条不写会话。跑团页用时代筛选、距离档、单发故障值和「装满 / 塞 1 发」。价格只用于显示和筛选，不扣现金。完整武器总表、自动装填、60° 几何、遭遇状态机仍未做。食尸鬼减半和咬住见战斗遭遇深化 C。自检 `scripts/check_weapons_foes.py`，并再跑 `check_act_kind.py`、`check_combat_sanity.py`。提示词：`docs/战斗遭遇深化B-Cursor提示词.md`。
- **战斗遭遇深化 C 已落地**：食尸鬼 spawn 带 `firearm_damage_half`。射击、半自动和全自动先把掷出的伤害向下取整减半，再减整数护甲。近战不减半。深潜者仍只减护甲 1。结果可带 `raw_damage`、`after_half`。咬住是 `kind=maneuver` 的 `bite_hold` / `咬住`，成功当回合扣 1D4，并记下 `bite_held`、`bite_holder_id`。挣脱是同一 kind 的 `escape_bite` / `挣脱咬住`，对抗 STR；玩家缺出目只暂停。失败再扣 1D4。不新增 kind。`kp_note` 提醒停用剩余爪击，本包不做多攻 AI。新增妖鬼 `ghast`（生命 20、格斗 45、闪避 35、体格 3、加值 2D6、每轮 2、护甲 0、理智 0/1D8、移动 10）和拜亚基 `byakhee`（生命 14、格斗 55、闪避 33、体格 2、加值 1D6、每轮 2、护甲 2、理智 1/1D6、移动 5）。拜亚基 `blood_drain_hold` / `紧咬吸血` 是极简档：附着后含首回合扣 3D10 STR，STR 到 0 即死，对抗 STR 挣脱。每日 1D10+5 回血未做。会话 `combat_status` 记下咬住。跑团页敌人下拉有这两个；战技可选咬住、挣脱咬住、紧咬吸血；对方自动时可以勾「由对方发动」。遭遇状态机、60° 几何、完整武器总表、自动装填、完整图鉴仍未做。自检 `scripts/check_foes_c.py`，并再跑 `check_weapons_foes.py`、`check_combat_sanity.py`、`check_act_kind.py`、`check_maneuver.py`。提示词：`docs/战斗遭遇深化C-Cursor提示词.md`。
- **战斗遭遇深化 D 已落地**：最小遭遇回合状态机。`backend/app/rules/encounter.py` 提供 `start_encounter` / `advance_encounter`，复用 `combat.turn_order`；存活者按敏捷 → 格斗排序，已死者被跳过。开始遭遇后会话 `encounter` 扩展为 `{ foes, notes, round, order, active_index, combatants }`，`round` 从 1 起，`active_index` 指向当前行动者。新 `kind`：`encounter_start`（无玩家骰）和 `encounter_next`（推进 / 跨轮）。`PUT /api/sessions/{id}` 合并式更新 `encounter`，不会清掉已有 round/order。`vitals` 事件会把参战者生命同步回 `encounter.combatants`，因此死者推进时会被跳过。可选直连 `POST /api/rules/combat/encounter/start|next`。跑团页在武器/敌人区新增「开始遭遇」和「下一行动者」，显示当前轮次、行动顺序与当前行动者；旧的「本轮行动顺序」仍只读预览。`kind=wait`（发作跳过）语义不变，不用来推进遭遇。正整数 `bout_rounds` 不拦 `encounter_start`/`encounter_next`。60° 几何、完整武器总表、自动装填、追逐、多敌 AI、完整怪物图鉴仍未做。自检 `scripts/check_encounter_turn.py`，并再跑 `check_weapons_foes.py`、`check_foes_c.py`、`check_combat_sanity.py`、`check_maneuver.py`、`check_act_kind.py`。提示词：`docs/战斗遭遇深化D-Cursor提示词.md`。
- **全站体验改版 A 已落地**：壳子与大厅。顶栏改为品牌 + 居中导航 + 右侧账户入口（`AccountMenu`，侧栏里登录/注册/退出）；导航只在 `App.tsx` 的 `LINKS` 一张表里维护。大厅 `Lobby.tsx` 改成英雄区（衬线标题「旧日低语」、一个主按钮「继续调查」或「创建调查员」、次级链接、一行续玩摘要）加「调查记录」区（剧本下拉、记录行 加载 / 更多：带上剧本开跑、复制整场、只复制角色、删除；有建卡摘要时可「用刚做好的角色开跑」）。玩家界面不再出现服务状态卡、阶段、MySQL、规则目录路径、接口原文、会话 id 等开发信息；失败只给白话提示（`Friendly` 错误类 + 兜底文案）。`getHealth()` 仍在内部使用，只在连不上或规则书不齐时给一句白话提示。标题字体为思源宋体（`@fontsource/noto-serif-sc` 300/500 切片，SIL OFL），`index.css` 加 `--font-title`、`.hall-atmosphere` 极轻背景、圆角收小。其余页面只换壳，内容与间距不变（B/C 再改）。不改后端 API。提示词：`docs/阶段-全站体验改版A-壳子与大厅-Cursor提示词.md`，示意图在 `docs/ui-redesign/`。
- **全站体验改版 B 已落地**：建卡、剧本、检索三页换成同一套视觉与玩家文案。建卡是线形四步条，门槛、幸运两次取高、来源筛选、顾问各按钮、草稿写入 `INVESTIGATOR_KEY` 都保留；职业改为左侧可搜索可滚动列表（只显示职业名与来源，不显示 id）加右侧档案；按钮改称「确认技能分配」「记入调查记录」「去开场」；技能分配被拒时只转述含中文、较短的规则原因（`friendlyReason`），其余失败用兜底白话。剧本目录区分加载中 / 空目录 / 读取失败，年代排成「一九二五年」，正文是窄栏阅读排版，「回大厅，把这篇带进调查」仍只跳 `/`，不存在的篇目显示「这篇不在目录里。」。检索结果只显示书名、标题、摘录；不显示路径、分数、`llm_note`；归纳说明默认关闭，没写成说明时说「这次只列出了原文摘录，没有写成说明。」。顾问返回的正文是模型生成内容，不由前端改写。不改后端 API，不改 `create/model.ts`，跑团页布局和文案未动（残留「建卡摘要」等说法留给 C）。提示词：`docs/阶段-全站体验改版B-建卡剧本检索-Cursor提示词.md`。
- **全站体验改版 C 已落地**：跑团页 `Game.tsx` 改成「调查现场」。有打开的调查记录时顶部是一条状态条（调查名称、调查员与剧本、生命 / 理智 / 幸运档案格、读开场、保存备注；名称与备注收进原生 `<details>`）；没有时是「还没有打开调查记录」引导（带上刚做好的角色、回大厅、创建调查员）。`/game` 套 `App.tsx` 的 `WidePageFrame`（`max-w-6xl`），其余路由仍是 `PageFrame`（`max-w-5xl`）。宽屏左故事右行动，窄屏故事在上；故事是阅读排版，待掷卡在末尾且唯一的「掷骰」在那里。右栏分「现场」（11 个标签，默认只显示当前行动的设置）和「幕间」（成长与训练、幸运回复、习惯恐惧、经济回顾、背景与关键连接、神话书、自救、消除恐惧或躁狂、潜在疯狂时的护理疗程；经济回顾、背景、神话书选中时设置对应行动种类，面板按钮照常发原请求）。武器选择留在射击 / 近战 / 战技设置里。遭遇板只在 `encounterRound !== null` 时于同页右栏「提交行动」之下展开，只读这段调查是否已有进行中的冲突；「载入对方」与「开始这场冲突」（仍发 `encounter_start`）只在近战、射击、战技下且没有进行中的冲突时出现。叙述改写、症状与触发、「带上刚做好的角色」收进「更多」。急救、医学没有对方设置，对象是当前对方（本阶段的取舍）。`api/client.ts`、请求体、`kind` 集合、后端与规则均未改；错误统一 `friendlyError` / `friendlyReason`，玩家界面不出现引擎、接口、服务端、会话、本机、建卡摘要、模型、样例、报错原文等词。现有五个页面的三段体验改版（A 壳子与大厅、B 建卡剧本检索、C 跑团）已全部完成。提示词：`docs/阶段-全站体验改版C-跑团-Cursor提示词.md`。
- 建卡摘要仍会写浏览器 `sessionStorage`（键 `coc-investigator-draft`），确认页还可以另存为会话。默认叙事是固定句子，结算后可附最多两条短摘录；只有请求里 `llm=true` 且配了密钥，才会让模型改写已经结算的结果。读开场不调用模型，也不检索。建卡顾问默认关闭，打开后也只写文案，不能代替技能提交。
- 本地 `backend/.env` 在清空时备份并放回；规则引擎不靠它出目。

### 规则真源

| 优先级 | 路径 | 用途 |
| --- | --- | --- |
| 主源全文 | `资料/rulebook-text/守秘人.txt`、`调查员.txt` | 校验与全文检索 |
| 主源切块 | `资料/rulebook-kb/keeper/`、`investigator/` | 按章对照实现；见该目录 `README.md` / `MANIFEST.md` |
| 仅对照 | 同目录《基础规则》《快速启动》《第三稿》 | **不作**唯一真源 |

以上汉化稿为**社群学习交流底稿，仅本地使用**；勿提交公开仓库、勿再分发。`资料/` 已写入 `.gitignore`。

重做时：数值结算仍须由确定性规则引擎完成；条文叙述可检索 `rulebook-kb`，**禁止**让 LLM 发明骰点或与主源冲突的规则。

### 已落地的规则口径

对照 `keeper/05-game-system.md` 与 `keeper/03-creating-investigator.md`。调查员手册第三章写明属性公式在规则书里，不另算一套。

- d100：十位、个位各 0–9，`00` 读作 100。
- 六级：大成功 = 01；极难 ≤ 五分之一；困难 ≤ 半值；常规 ≤ 技能或属性值；其余为失败。半值、五分之一向下取整。
- 大失败看这次检定需要骰出的上限。上限 ≥ 50 只有 100；上限 < 50 则 96–100。困难/极难会先把上限降到半值或五分之一。
- 01 先于大失败。技能 100 掷出 100 仍是大失败。
- 属性：STR / CON / DEX / APP / POW = 3D6×5；SIZ / INT / EDU = (2D6+6)×5；LUCK = 3D6×5。15–19 岁幸运骰两次取高。
- 派生：HP = (CON+SIZ)//10；MP = POW//5；初始理智 = POW（只是建卡数字）；兴趣点 = INT×2；母语 = EDU。伤害加值与体格查力量+体型表，524 之后每满 80（不足按 80）再 +1D6、体格 +1。移动：力量与敏捷都小于体型为 7，都大于为 9，其余为 8，再减年龄。
- 教育增强：1D100 大于当前教育才加 1D10，上限 99。体能池由调用方分配，引擎不替玩家挑属性。
- 哈维例子里「教育 84 的半值写成 41」「力量+体型合计 80」与规则句不符。84 的半值按向下取整和速查表都是 42；20+80=100，伤害加值 0、体格 0。实现跟规则句和表。
- 战斗顺序：敏捷从高到低；持平则格斗技能高者先。准备开火的枪在排序时敏捷 +50。
- 近战：反击平手算攻击方命中，但双方都失败则谁也不受伤。闪避平手算躲开。无法闪避或反击时，只有大失败失手。书中的招架/挡开就是反击，没有单独的格挡技能。
- 极限伤害只出现在攻击者自己回合的攻击上，反击不取最大伤害。极难成功或大成功：非贯穿武器取满伤害骰和伤害加值；贯穿武器再加一枚武器伤害骰。枪械不加伤害加值。超射程只有大成功才贯穿。
- 护甲先减伤害，最少到 0。单次伤害大于等于最大生命值的一半（15 点生命则 8 点起）是重伤并倒地，还要体质检定以免昏迷。大于最大生命值即死。等于最大生命值是重伤而不是即死。轻伤把生命打到 0 只昏迷，不濒死，也不记负数。
- 已有重伤再被打到 0 点才濒死。倒下的那一轮结束时不做体质维持，从下一轮结束起每轮一次，失败即死。急救成功得到 1 点临时生命并稳定，不因此发动攻击。未稳定的濒死不能直接用医学。
- 理智：成功损失取斜线左侧，失败取右侧，大失败取失败项的最大值。一次损失达到 5 点且理智仍大于 0，才进入临时疯狂门槛；智力检定成功才真正临时疯狂（1D10 小时由引擎掷），失败则压抑记忆。一日内损失达到起始理智的五分之一是不定性疯狂。理智到 0 是永久性疯狂。
- 本职技能点按职业公式计算。常见是教育×4，或教育×2 再加一项属性×2；公式里的「或」由调用方指定，不能改投别的属性。兴趣点 = 智力×2。
- 点数加在 keeper/04 的技能底值上，建卡合计不超过 99。母语底值是教育，闪避底值是敏捷的一半，信用评级从 0 起，最终必须落在该职业给出的范围内。创建时不能把点数投入克苏鲁神话。
- 本职点只能进本职技能（含社交、自选、专攻名额）和信用评级。兴趣点可以进除克苏鲁神话外的任何技能，包括本职技能。没花完的点数不保留；少花会在结果里报出，多花、投错技能、超过 99、信用出界都会拒绝。
- 格斗和射击不写专攻就不能加点。职业只列了「格斗」或「射击」时，可以选多个专攻。其他类属（艺术、科学、外语、生存、驾驶）一条名额对应一个专攻。
- 哈维例子在信用评级上写了 41 点，但同一章记者的范围是 9–30。引擎跟职业范围，不跟那句举例。
- 奖励骰与惩罚骰：额外十位。奖励取较低的百分结果，惩罚取较高的。`00` 等于 100，是较差的结果。一枚奖励与一枚惩罚抵消。净惩罚超过 2 枚时封顶为 2，每多出 1 枚把难度升一级：常规、困难、极难、大成功、不可能。已经是不可能则停在不可能和 2 枚惩罚。大成功难度只有出目 01 算成功。不可能难度恒失败，出目 01 仍报告大成功等级。
- 全自动：声明发数按弹幕分组，每组上限为技能的十分之一且至少 3。可以少打。短点射是武器决定的 2 或 3 发，只有一组。第 n 次攻击检定的累计惩罚是 n-1，再与瞄准、半遮掩等调用方给出的骰一起交给现有的惩罚封顶。换目标每米或每码浪费 1 发，这笔消耗不增加惩罚，也不改变组弹数。成功时一半子弹命中，至少 1 发；极难成功或大成功则全部命中，前一半贯穿。难度已经是极难时，极难成功只命中不贯穿，大成功仍可贯穿。每发单独减护甲。出目大于等于故障值时该组没开火，默认停掉后面的组。卡壳掷 1D6 战斗轮并标记需要修理；哑弹不掷。大失败同时故障时只返回两个标记，不自动选中队友或自己。不做武器总表，不做 60 度几何，不自动装填。跑团 `kind=autofire` 在整轮没有待掷时，把本轮耗弹写进会话已有的 `magazine`；直连规则接口仍只返回耗弹，不写会话。跑团全自动可以提交最多三个目标，间距只浪费弹药。短点射仍只能一个目标。半自动整轮逐发调用单发射击，第 n 发累计惩罚是 n-1。会话人物有整数 `magazine` 时，单发、半自动和全自动在没有待掷的结算后扣减，不够则截断；字段缺失或为 `null` 不追踪。
- 战技先比体格。发动方体格比目标低 1 级承受 1 枚惩罚骰，低 2 级承受 2 枚，低 3 级或更多则不能发动。体格相同或更高不加惩罚。闪避平手算躲开；反击或战技回击平手算发动方的战技成功。战技成功默认不造成伤害。对方用普通反击取胜时，伤害仍走近战，且反击不取极限伤害。
- 已实现的战技效果：缴械、击倒、抱摔、拖拽、持续劣势、撞落、推出窗外、吸取属性。持续劣势只记 `disadvantaged` 和方向：`penalty_on_target` 表示目标之后的行动应受 1 枚惩罚骰，`bonus_vs_target` 表示他人对目标应有 1 枚奖励骰；引擎不因此改写后续检定。旧名「持续伤害」映射成持续劣势，原因里注明旧名，不扣生命。撞落记 `knocked_off` 与 `moved`；推出窗外再加 `through_window`。两者都不给坠落参数时伤害为 0。`fall_feet` 与 `fall_surface` 必须同时给出。表Ⅲ按每满 10 英尺一段：淤泥 1D3、草地 1D6、水泥 1D10，多段合成一枚骰式后走现有伤害（含护甲）。不足 10 英尺公式为 `0`。吸取属性只接受 STR、CON、POW、DEX、APP，人物字典用小写键，缺键报错，不改生命，降到 0 只注明归零后果交调用方。`opposed_pow` 时双方做 POW 检定，平手算吸取方取胜，双方失败或不取胜则不扣属性。战技出目未齐时先暂停战技；出目齐了才暂停缺的 POW。`apply_drain` 可单独再扣一次，没有每轮自动吸取，也不写怪物表。未知效果仍是对抗有效、效果未施加。`unsupported` 现为空。寡不敌众不是战技效果，而是其它战斗情况：目标本轮已完成与其攻击次数相同的闪避或反击后，后续近战获得 1 枚奖励骰；射击不加；`immune_outnumbered` 为真不加。脱离近战按书是花费行动，没有单独的逃离检定。
- 寻找掩体用闪避检定。成功时下一次射击可由调用方传 `half_hidden` 或惩罚骰。无论成败都失去下一次攻击；每轮能攻击多次时失去全部攻击机会。半遮掩是射击者 1 枚惩罚骰，再与连射惩罚一起封顶。不做掩体材质护甲，也不做延迟行动狙杀。跑团 `kind=seek_cover` 只复用这个函数，不改生命，也不把掩体写进会话。
- 临时疯狂：智力检定成功后，表Ⅶ依次掷 1D10 小时、1D10 战斗轮、1D10 症状。症状为失忆、假性残疾、暴力倾向、偏执、人际依赖、昏厥、逃避行为、竭嘶底里、恐惧、躁狂。表Ⅷ用于独处或在场者同时疯狂，queue 只有小时和症状，`bout_rounds` 为空。表Ⅷ短名是失忆、被窃、遍体鳞伤、暴力倾向、极端信念、重要之人、被收容、逃避行为、恐惧、躁狂；与表Ⅶ同号不同义。9 和 10 仍先给 `needs_phobia_roll` / `needs_mania_roll`。只有 `expand_tables=true` 才掷表Ⅸ或表Ⅹ。百表出目 N 对第 N 条。失败是压抑记忆，不掷后续骰。正整数战斗轮拒绝近战、射击、半自动和战技，跳过本轮才减 1。表Ⅷ不自动扣生命或物品。展开后的恐惧和躁狂写入会话。面对恐惧源且不是战斗或逃跑，或面对躁狂诱因且未沉浸时，技能、近战、射击和战技先加最多 1 枚惩罚骰，再走现有封顶。理智检定不加。
- KP 图先结算再叙事。事件依次可以是 `pending_roll`、`roll`、`vitals`、`narration`、`done`。`narration` 可带 `refs`，每条只是章节名和短摘录。出目前没有 `narration`，也不检索，也不在事件里写成败。不使用 `[[SAN]]` / `[[MOB]]`，数值放在这些事件里。
- 条文检索只读本地 Markdown，不代替检定。目录、附录、怪物表和模组里的重复词会降权，规则章优先。KP 叙事最多引用两条，检索失败就只说固定句。
- 幕间成长：成功且没有净奖励骰才勾标记。神话和信用评级永不标记。对抗只标记胜者。玩家百分骰高于技能或大于 95 才成长，引擎立即加 1D10，技能可以超过 100。本次从 90 以下跨到 90 及以上时，引擎加 2D6 当前理智，封顶 99。已在 90 及以上的技能不再因此加理智。全部检定后擦掉标记。自救是单独的 `kind=self_help`，不进技能成长。经济回顾是 `kind=economy`，七种结果由引擎掷骰，现金按最终信用评级加入余额。发家和变卖保留已有资产。背景编辑是 `kind=background`，玩家只能改自己的六种条目；锁定项和恐惧躁狂不能靠保存备注删掉。神话书是 `kind=tome_skim`、`tome_study` 和 `learn_spell`，见幕间补全 D。花费幸运改出目和日常消费记账仍未做。幸运回复是 `kind=luck_recover`：出目大于当前幸运才加 1D10，不超过 99。习惯恐惧记在会话 `habit_fear`，达上限后再遭遇不再扣理智，幕间 `kind=habit_fear` 每条减 1。四月训练是 `kind=training`，一次成长检定，不加跨 90 的理智。提示词：`docs/幕间补全A-Cursor提示词.md`。
- 示范剧本只提供开场、场景和检定提示。提示不会自动掷骰，也不会规定伤害或理智损失。

## 硬约束（违反即视为回归）

1. **骰点与数值结算只走** `backend/app/rules/{dice,combat,sanity,sanity_tables,symptom_penalty,insanity_treatment,psycho_cure,self_help,development,luck_recover,habit_fear,training,economy,background,mythos_tomes,creation,skills,occupations}.py`。禁止 LLM、前端 `Math.random` 或图节点编造出目、伤害、理智损失、技能点、恐惧或躁狂条目。登录、会话和检索不得介入这些数字。默认账号和会话仍是本地文件，检索仍是关键词。只有 `COC_MYSQL_ENABLED` 或 `COC_CHROMA_ENABLED` 显式为真并且连得上，才使用 MySQL 或 Chroma。连不上就退回，不要为了 health 显示 ok 去假装连上。骰点不读这些库。
2. **玩家骰必须先有出目再结算**：攻击、闪避、反击、战技、射击、弹幕、寻找掩体、急救、医学、理智检定、临时疯狂的智力检定、技能检定、幕间成长检定、自救的理智检定、消除症状时的精神分析和理智检定、幸运回复和四月训练的百分骰、神话书泛读的语言检定、学法术的困难智力，以及吸取属性时非自动一方的 POW，没给出目就只返回 `pending` / `pending_roll`。习惯恐惧消退和神话书精读没有玩家骰。战技出目先于 POW。点掷是 `click=true`，由引擎按净奖励或净惩罚掷十位；POW、幕间成长、幸运回复和训练的玩家骰是普通 d100。不是模型编的。出目前 KP 不得叙述成败。
3. 敌人攻击骰、全部伤害骰、重伤体质检定、濒死体质维持、理智损失骰、临时疯狂的 1D10 小时、1D10 扣轮、表Ⅶ或表Ⅷ症状骰、恐惧和躁狂的 D100、全自动卡壳的 1D6、幕间成长的 1D10 和跨过 90 的 2D6、自救成功的 1D6、消除症状时大失败的 1D6、幸运回复和四月训练的 1D10、神话书上的理智损失骰、学法术未指定周数时的 2D6、已精读后检索的 1D4 小时，由引擎掷。习惯恐惧消退不掷骰。学习法术不因此失去理智。弹幕命中发数和贯穿发数也只在规则层计算。
4. KP 叙事走 `backend/app/graph/game.py` 的 LangGraph。节点是 `play` 然后才是 `narrate`。有 `pending` 时图在 `play` 结束，不进入叙事，也不检索。
5. 不使用 `[[SAN]]` / `[[MOB]]`。玩家可见的机制信息只在 SSE 事件里：`pending_roll`、`roll`、`vitals`、`narration`、`done`。`narration.refs` 只放章节摘录，不另造出目或数值。
6. 濒死只做体质维持和急救/医学。急救成功不会生成一次反击或新的攻击。临时疯狂的扣轮和症状由引擎掷出。正整数战斗轮拒绝近战、射击、半自动和战技。表Ⅷ不自动改生命或物品。展开后的恐惧和躁狂写入会话，并按硬约束里的条件给技能和战斗加最多 1 枚惩罚骰，不加在理智检定上。生命回复不能靠存档接口加血，只能由规则回合写回引擎已经算出的体征。
7. 条文检索不得产生出目、伤害、理智损失或技能点。模型若参与，只能复述已经检索到的摘录，或改写规则引擎已经结算的叙事。建卡顾问同样不得产生这些数字，也不得声称已经改过角色卡。它只返回中文文案；技能点仍只走 `POST /api/rules/skills`。
8. 勿提交：`.env`、`资料/`、`backend/.venv`、`backend/data/sessions/`、`backend/data/users/`、`backend/knowledge/private/`、密钥、密码和 token。
9. 用户未明确要求时：**不要** `git push`、不要改 git config、不要 `--force`。
10. 用户说「提交」通常指 **本地 commit**；「上传 / 推送」才 `git push`。
11. **完成本次用户要求后，同步更新 `AGENT.md` 与 `README.md`（见上文）。**

---

## 改哪里

| 目标 | 优先打开 |
| --- | --- |
| 服务入口 / CORS | `backend/app/main.py`、`backend/app/config.py` |
| HTTP 健康检查 | `backend/app/api/routes.py` |
| 规则 HTTP | `backend/app/api/rules.py`（只转发规则模块） |
| KP HTTP | `backend/app/api/game.py`（SSE，不在这里结算） |
| 检定 / 伤害骰式 | `backend/app/rules/dice.py` |
| 建卡骰与派生值 | `backend/app/rules/creation.py` |
| 技能底值 | `backend/app/rules/skills.py` |
| 职业技能点 | `backend/app/rules/occupations.py`（职业表在 `occupations_data.py`） |
| 战斗 | `backend/app/rules/combat.py` |
| 遭遇回合 | `backend/app/rules/encounter.py` |
| 理智 | `backend/app/rules/sanity.py` |
| KP 图 | `backend/app/graph/game.py`（`play` 只结算；`narrate` 在出目之后检索摘录） |
| 条文检索 | `backend/app/knowledge/search.py`、`backend/app/knowledge/chroma_index.py`、`backend/app/api/knowledge.py` |
| 建卡顾问 | `backend/app/create/advise.py`、`backend/app/api/create.py` |
| 本地会话 | `backend/app/sessions/store.py`、`backend/app/api/sessions.py` |
| 轻量登录 | `backend/app/auth/store.py`、`backend/app/api/auth.py` |
| 可选 MySQL | `backend/app/db/mysql.py`、`backend/scripts/migrate_file_to_mysql.py` |
| 原创剧本 | `backend/scenarios/*.md`、`backend/app/scenarios/loader.py`、`backend/app/api/scenarios.py` |
| 规则真源 | `资料/rulebook-kb/keeper/03`、`04`、`05`、`06`、`08`；`investigator/04` |
| 大厅 / 建卡 / 跑团 / 检索 / 剧本 | `frontend/src/pages/{Lobby,Create,Game,Rules,Scenarios}.tsx` |
| 前端组件与主题 | `frontend/src/components/ui/`、`frontend/src/components/fields.tsx`、`frontend/src/index.css` |
| 建卡行模型 | `frontend/src/create/model.ts` |
| 前端 API | `frontend/src/api/client.ts`（规则请求与 SSE 解析） |
| 不定性疗程 | `backend/app/rules/insanity_treatment.py` |
| 幕间成长 | `backend/app/rules/development.py` |
| 幕间自救 | `backend/app/rules/self_help.py` |
| 消除恐惧或躁狂 | `backend/app/rules/psycho_cure.py` |
| 幸运回复 | `backend/app/rules/luck_recover.py` |
| 习惯恐惧 | `backend/app/rules/habit_fear.py` |
| 四月训练 | `backend/app/rules/training.py` |
| 经济回顾 | `backend/app/rules/economy.py` |
| 背景编辑 | `backend/app/rules/background.py` |
| 神话书 | `backend/app/rules/mythos_tomes.py` |
| 自检 | `backend/scripts/check_skeleton.py`、`check_rules_core.py`、`check_bonus_penalty.py`、`check_autofire_difficulty.py`、`check_autofire_barrage.py`、`check_autofire_game.py`、`check_combat_sanity.py`、`check_sanity_tables.py`、`check_maneuver.py`、`check_bout_skip.py`、`check_symptom_penalty.py`、`check_semiauto_ammo.py`、`check_indefinite_treatment.py`、`check_development.py`、`check_autofire_multitarget_ui.py`、`check_seek_cover_game.py`、`check_act_kind.py`、`check_self_help.py`、`check_psycho_cure.py`、`check_luck_recover.py`、`check_habit_fear.py`、`check_training.py`、`check_economy.py`、`check_background.py`、`check_mythos_tomes.py`、`check_weapons_foes.py`、`check_foes_c.py`、`check_encounter_turn.py`、`check_kp.py`、`check_kp_knowledge.py`、`check_sessions.py`、`check_scenarios.py`、`check_create_advise.py`、`check_auth.py`、`check_mysql_chroma.py` |

---

## 建议工作流

1. 改骰点或建卡 → `check_rules_core.py`。改建卡顾问 → `check_create_advise.py`，并再跑 `check_rules_core.py`、`check_occupations.py`、`check_knowledge.py`。改奖励骰或惩罚骰 → `check_bonus_penalty.py`。改连射惩罚封顶 → `check_autofire_difficulty.py`。改全自动弹幕公式 → `check_autofire_barrage.py`。改跑团页弹幕或弹匣写回 → `check_autofire_game.py`，并再跑 `check_autofire_barrage.py`、`check_semiauto_ammo.py`。改职业技能点 → `check_occupations.py`。改战斗、掩体或理智 → `check_combat_sanity.py`。改武器子集、距离档、单发故障、装弹或敌人简表 → `check_weapons_foes.py`，并再跑 `check_combat_sanity.py`、`check_act_kind.py`。改枪械减半、咬住、妖鬼或拜亚基 → `check_foes_c.py`，并再跑 `check_weapons_foes.py`、`check_combat_sanity.py`、`check_maneuver.py`。改遭遇回合状态机 → `check_encounter_turn.py`，并再跑 `check_weapons_foes.py`、`check_foes_c.py`、`check_combat_sanity.py`、`check_maneuver.py`、`check_act_kind.py`。改表ⅧⅨⅩ → `check_sanity_tables.py`。改战技或寡不敌众 → `check_maneuver.py`。改发作跳过或战技回写 → `check_bout_skip.py`，并再跑 `check_maneuver.py`、`check_sessions.py`、`check_kp.py`。改恐惧或躁狂惩罚 → `check_symptom_penalty.py`，并再跑 `check_combat_sanity.py`、`check_bout_skip.py`。改半自动连射或弹匣 → `check_semiauto_ammo.py`，并再跑 `check_combat_sanity.py`、`check_bout_skip.py`、`check_sessions.py`。改不定性疗程 → `check_indefinite_treatment.py`，并再跑 `check_combat_sanity.py`、`check_symptom_penalty.py`、`check_bout_skip.py`。改幕间成长 → `check_development.py`，并再跑 `check_combat_sanity.py`、`check_symptom_penalty.py`、`check_bout_skip.py`、`check_indefinite_treatment.py`。改跑团多目标弹幕 → `check_autofire_multitarget_ui.py`，并再跑 `check_autofire_game.py`、`check_autofire_barrage.py`。改寻找掩体跑团接线 → `check_seek_cover_game.py`，并再跑 `check_combat_sanity.py`。改行动 kind 字面量 → `check_act_kind.py`，并再跑 `check_kp.py`。改自救 → `check_self_help.py`，并再跑 `check_development.py`、`check_indefinite_treatment.py`。改精神分析消症 → `check_psycho_cure.py`，并再跑 `check_symptom_penalty.py`、`check_indefinite_treatment.py`。改幸运回复 → `check_luck_recover.py`。改习惯恐惧 → `check_habit_fear.py`，并再跑 `check_combat_sanity.py`、`check_sessions.py`。改四月训练 → `check_training.py`，并再跑 `check_development.py`。改经济回顾 → `check_economy.py`，并再跑 `check_act_kind.py`、`check_sessions.py`。改背景编辑 → `check_background.py`，并再跑 `check_act_kind.py`、`check_self_help.py`、`check_sessions.py`。改神话书 → `check_mythos_tomes.py`，并再跑 `check_act_kind.py`、`check_self_help.py`、`check_sessions.py`。改 KP 图 → `check_kp.py`。改叙事检索 → `check_kp_knowledge.py`。改检索本身 → `check_knowledge.py`。改会话 → `check_sessions.py`。改登录或会话主人 → `check_auth.py`，并再跑 `check_sessions.py`。改 MySQL 或 Chroma 开关 → `check_mysql_chroma.py`，并再跑 `check_auth.py`、`check_sessions.py`、`check_knowledge.py`、`check_kp_knowledge.py`。改剧本目录 → `check_scenarios.py`。改健康检查再跑 `check_skeleton.py`。都在 `backend/` 下用 `.venv\Scripts\python.exe scripts\...`。默认不要为了顾问自检去调用外网模型。
2. 改前端 → `npm.cmd run dev`，需要看服务状态时直接访问 `/api/health`（大厅不再给玩家展示这些）；有浏览器时要点过大厅、建卡、检索、跑团。
3. 默认自检不连接 MySQL 或 Chroma。不要为了让 health 变成 ok 去装库凑数。LangGraph 已经是 KP 图的依赖。默认不要为了自检去调用外网模型。
4. 提交前：`git status`；**先同步 `AGENT.md` + `README.md`**。确认没有把 `资料/` 或 `.env` 加进暂存区。
5. 推 GitHub 仅当用户明确要求；若 443 失败，走本机代理（常见 `127.0.0.1:7892`），不要改全局 git config。

Windows / PowerShell：用 `backend\.venv\Scripts\python.exe`，不要用系统 `python`。前端必须用 `npm.cmd`，不要用 `npm`（ExecutionPolicy Restricted）。

**8000 只能有一份后端。** 排查：`netstat -ano | findstr :8000`，只留当前这次 `run.py`。

---

## 重建里程碑

- [x] **M0 骨架**：清空 backend/frontend；FastAPI + React 可启动；`GET /` 与 `GET /api/health`；KP 图只占位
- [x] **M1 最小闭环**：d100、技能检定六级、建卡属性骰与派生值（`keeper/05`、`keeper/03`）
- [x] **M1 规则侧**：`keeper/06` 战斗、`keeper/08` 理智。玩家检定先暂停再结算；敌人攻击、伤害和濒死维持由引擎掷。仍无 KP 图
- [x] **职业技能分配**：对照 `investigator/04` 与 `keeper/03`、`keeper/04`。自检 `check_occupations.py`
- [x] **M2 KP 图**：LangGraph。`pending_roll` 之后才叙事。不使用 `[[SAN]]` / `[[MOB]]`，机制放在 SSE 事件里
- [x] **M3 UI**：大厅、建卡向导、跑团对话流。掷骰按钮对应 `pending_roll`，不自动替玩家点骰
- [x] **M4 检索**：本地关键词检索 `资料/rulebook-kb/`。结算后的叙事可引用短摘录。待掷不检索，摘录不改数值
- [x] **补强 · 存档**：本地 JSON 会话。整场克隆、角色快照克隆、删除缺失 id 返回 404
- [x] **补强 · 剧本**：原创短篇目录。可选本写入 `scenario_id`，跑团可读开场。缺失 id 返回 404
- [x] **补强 · 奖励骰与惩罚骰**：净骰取高或取低。`00` 读作 100 后再比较
- [x] **补强 · 战技**：体格惩罚、成功等级比较、缴械/击倒/抱摔/拖拽。不另造伤害
- [x] **补强 · 连射难度**：第三枚及以后的净惩罚改为升难度，封顶 2 枚
- [x] **补强 · 寡不敌众**：达标后的近战 +1 奖励骰。远程不加
- [x] **补强 · 掩体**：寻找掩体与半遮掩。不改生命
- [x] **补强 · 临时疯狂扣轮**：1D10 战斗轮和表Ⅶ。默认不展开恐惧/躁狂百表
- [x] **补强 · 剩余战技**：持续劣势、撞落、推出窗外、吸取属性。旧名持续伤害只记持续劣势。坠落和吸取都不自动跨回合
- [x] **补强 · 全自动弹幕**：分组、短点射、换目标浪费弹、半中与极难全中、故障停火。复用惩罚封顶
- [x] **补强 · 表ⅧⅨⅩ**：总结症状，以及恐惧和躁狂各 100 条。默认不展开，也不改生命或物品
- [x] **补强 · 建卡顾问**：默认关闭。只写姓名、背景和建议。不掷骰，不改技能点
- [x] **补强 · 轻量登录**：本地文件账号和可作废 token。会话按主人隔离。默认不连库
- [x] **补强 · 可选 MySQL / Chroma**：默认关闭。打开并且连得上才接管账号、会话或检索；失败退回文件和关键词
- [x] **补强 · 战技下拉与发作跳过**：八种战技可在跑团页选择。正整数战斗轮拦住攻击和战技。跳过本轮减 1。状态写回会话
- [x] **补强 · 恐惧躁狂惩罚骰**：面对诱因时技能和战斗最多加 1 枚惩罚骰。理智不加。条目写入会话
- [x] **补强 · 半自动连射与弹匣**：同一目标最多 3 发，按发累计惩罚。会话里的整数弹匣在结算后减少
- [x] **补强 · 不定性疯狂疗程**：每月私人护理或收容机构。成功后点掷脱离用的理智检定。拒绝治疗会让下个月空转
- [x] **已落地 · 幕间成长（原「战利品」）**：战利品 = 幕间成长。成功技能打标记，幕间点掷百分骰，出目够高才加 1D10。不是掉落、商店或经济
- [x] **已落地 · 全自动弹幕跑团页**：射击里可选全自动或短点射。待掷不扣弹，整轮结束后写入同一个 `magazine`。直连规则接口仍不写会话
- [x] **已落地 · 弹幕多目标**：全自动最多三个目标，间距只浪费弹药。短点射仍是单目标
- [x] **已落地 · 寻找掩体跑团页**：`kind=seek_cover`。成功可半遮掩，成败都失去攻击，不改生命
- [x] **已落地 · Act kind 收紧**：前后端同一套字面量。非法 kind 返回 422
- [x] **已落地 · 幕间自救**：理智检定后失败 −1 或成功 +1D6。关键连接成功可脱离潜在疯狂
- [x] **已落地 · 精神分析消恐惧或躁狂**：两次检定都成功才删一条。不加 1D3。与不定性疗程分开
- [x] **已落地 · 幕间补全 A**：幸运回复、习惯恐惧消退、四月训练。提示词 `docs/幕间补全A-Cursor提示词.md`
- [x] **已落地 · 幕间补全 B**：信用评级 / 经济回顾。跑团页点「经济回顾」。花费幸运和日常消费记账仍未做。提示词 `docs/幕间补全B-Cursor提示词.md`
- [x] **已落地 · 幕间补全 C**：背景编辑。跑团页点「添加条目」或「标为关键连接」。提示词 `docs/幕间补全C-Cursor提示词.md`
- [x] **已落地 · 幕间补全 D**：神话书泛读 / 精读 / 学法术。跑团页点「泛读」「精读」或「学法术」。提示词 `docs/幕间补全D-Cursor提示词.md`。施法、花费幸运和日常消费记账仍未做
- [x] **已落地 · 战斗遭遇深化 A**：近战或射击里选武器、载入敌人。没有新行动种类。完整武器总表、60°、遭遇状态机仍未做。提示词 `docs/战斗遭遇深化A-Cursor提示词.md`
- [x] **已落地 · 战斗遭遇深化 B**：步枪和 12 号霰弹、时代筛选、单发故障、`kind=reload` 装弹。自动装填和完整武器总表仍未做。提示词 `docs/战斗遭遇深化B-Cursor提示词.md`
- [x] **已落地 · 战斗遭遇深化 C**：食尸鬼枪械减半、咬住/挣脱、妖鬼和拜亚基。遭遇状态机、60°、完整总表、自动装填仍未做。提示词 `docs/战斗遭遇深化C-Cursor提示词.md`
- [x] **已落地 · 战斗遭遇深化 D**：遭遇回合状态机（start/next + 会话 round/order/active）。60°、完整武器总表、自动装填、追逐、多敌 AI 仍未做。提示词 `docs/战斗遭遇深化D-Cursor提示词.md`
- [x] **已落地 · 全站体验改版 A**：新壳子（顶栏账户入口）+ 新大厅（英雄区 + 调查记录）；玩家界面去开发信息。其余页面改版见 B、C。提示词 `docs/阶段-全站体验改版A-壳子与大厅-Cursor提示词.md`
- [x] **已落地 · 全站体验改版 B**：建卡四步、剧本目录与正文、规则检索收进新壳子，玩家文案去掉内部词。跑团页改版见 C。提示词 `docs/阶段-全站体验改版B-建卡剧本检索-Cursor提示词.md`
- [x] **已落地 · 全站体验改版 C**：跑团页改成调查现场（状态条、故事 / 行动两栏、待掷卡、现场 / 幕间、遭遇板、更多），清掉玩家可见的内部说法。现有五页的体验改版全部完成。提示词 `docs/阶段-全站体验改版C-跑团-Cursor提示词.md`

## 已完成（摘要）

- **规则知识库**：`资料/rulebook-text/` 全文抽取 + `资料/rulebook-kb/` 章节切块（守秘人 17 文件 / 调查员 11 文件）
- **M0 骨架（2026-10-17）**：旧 backend/frontend 已删除；新服务可启动；健康检查能看见规则库目录在磁盘上
- **规则最小闭环（2026-10-17）**：d100、六级检定、属性掷骰、年龄调整与派生值
- **战斗与理智（2026-10-17）**：轮次、近战对抗、射击、护甲、重伤/昏迷/濒死、理智损失与临时疯狂门槛
- **职业技能点（2026-10-17）**：本职公式、兴趣点、信用范围、技能上限、母语与闪避底值
- **M2 KP 图（2026-10-17）**：未掷返回 `pending_roll`，掷后结算再叙事
- **M3 UI（2026-10-17）**：大厅、建卡四步、跑团行动面板。叙事只展示 SSE 的 `narration` / `roll` / `vitals`
- **M4 检索（2026-10-17）**：关键词检索章节摘录。健康检查另报 `knowledge`。叙事在结算后引用最多两条短摘录；待掷不查书
- **轻量存档（2026-10-17）**：JSON 会话。当时还没有账号层。不用 MySQL。`PUT` 不改生命；回合写回只接受引擎体征
- **剧本选择（2026-10-17）**：两篇原创短篇。大厅写入会话；`opening=true` 只摘开场，不掷骰
- **奖励骰、惩罚骰与战技（2026-10-17）**：净十位由引擎选取。战技成功只改缴械、倒地、压制或拖拽；撞落等效果明确未实现
- **连射、寡不敌众、掩体与表Ⅶ（2026-10-18）**：净惩罚封顶 2 并升难度。寡不敌众只加近战奖励骰。寻找掩体无论成败都失去下次攻击。临时疯狂成功后再掷扣轮和症状
- **剩余战技（2026-10-18）**：持续劣势只记账。撞落和推出窗外默认不扣血，给出高度和材质才按表Ⅲ坠落。吸取属性只扣五项属性；POW 对抗未取胜则不扣。当时会话还不记住这些状态
- **全自动弹幕（2026-10-18）**：按技能分组，短点射 2 或 3 发。换目标只浪费弹药。命中一半或极难全中。故障后停火。单发射击接口不变
- **表ⅧⅨⅩ（2026-10-18）**：总结症状与当场症状分开编号。恐惧和躁狂各 100 条。默认只做标记，展开后才查百表
- **建卡顾问（2026-10-18）**：默认关闭。打开后可要姓名、背景、解释、点数思路、职业建议、润色或剧本建议。文案不能代替 `POST /api/rules/skills`
- **轻量登录（2026-10-18）**：大厅可注册和退出。密码只存哈希。已登录只看见自己的会话；不登录仍可掷骰，并看见无主旧会话
- **可选 MySQL / Chroma（2026-10-18）**：两个开关默认关闭。MySQL 管账号和会话 JSON；Chroma 管条文摘录。连不上就退回原来的文件和关键词。`stage` 不随这两个开关变化
- **战技下拉与发作跳过（2026-10-23）**：跑团下拉含八种战技。持续劣势只记账，不自动改后续骰。坠落参数不齐不扣血。正整数 `bout_rounds` 拒绝近战、射击和战技，且不扣轮；`wait` 才减 1。表Ⅷ的空值不拦。生效后的状态和吸取结果写入会话，保存按钮不能改回去
- **恐惧与躁狂惩罚（2026-10-23）**：面对恐惧源且不是战斗或逃跑，或面对躁狂诱因且未沉浸，技能和战斗先加 1 枚惩罚骰。两条一起也只加 1 枚。理智检定不加。展开后的条目留在会话里
- **半自动连射与弹匣（2026-10-23）**：手枪连射一次声明 1 到 3 发，第 2 发起多惩罚骰。缺出目逐发暂停。整数弹匣在整轮结算后扣减；旧档没有这个字段就不扣
- **全自动弹幕跑团页（2026-10-23）**：跑团射击可以选全自动或 2/3 发短点射。每一组单独点「掷骰」。整轮结束才扣会话弹匣。规则公式没有改
- **不定性疯狂疗程（2026-10-23）**：每月一次私人护理或收容。成功加 1D3 后再做玩家的理智检定。拒绝治疗扣 1D6，下个月没有进展。不定性会自动记下潜在疯狂。治愈不清恐惧或躁狂条目
- **幕间成长（2026-10-23）**：原待办「战利品」就是这项技能成长，不是物品掉落。成功且没有净奖励骰才打标记。幕间每个标记掷一次百分骰，高于技能或大于 95 才加 1D10。跨过 90 时理智加 2D6，封顶 99。做完擦掉标记。商店和经济没有做
- **弹幕多目标、寻找掩体、行动种类、自救与消症（2026-10-23）**：全自动可打多个目标，间距只浪费弹药。跑团可以寻找掩体，不改生命。`kind` 收成字面量，写错返回 422。自救失败减 1 点理智，成功加 1D6。精神分析加理智检定都通过，才删掉一条恐惧或躁狂，不加 1D3
- **幕间补全 A（2026-10-26）**：幸运回复出目大于当前幸运才加 1D10，不超过 99。习惯恐惧按存在记账，达上限不再扣理智，幕间每条减 1。四月训练做一次成长检定，不加跨 90 的理智
- **幕间补全 B（2026-10-26）**：经济回顾按表Ⅱ刷新现金。七种结果由引擎掷骰，没有玩家待掷。变卖例：现金 80 加上表内 68 得 148，其他资产保持 50。提示词 `docs/幕间补全B-Cursor提示词.md`
- **幕间补全 C（2026-10-26）**：幕间可以增改自己的六种背景，并设置或清空关键连接。锁定条目和恐惧躁狂不能在这里删。花费幸运和日常消费记账仍未做。提示词 `docs/幕间补全C-Cursor提示词.md`
- **幕间补全 D（2026-10-26）**：可以泛读、精读神话书，并学习泛读提示过的法术。样例是伊波恩之书英文残本。哈维例：神话 0 到 3，理智 70 减 6 得 64，最大理智 96。不施法。提示词 `docs/幕间补全D-Cursor提示词.md`
- **战斗遭遇深化 A（2026-10-26）**：八件武器和三名敌人接到现有近战、射击。深潜者护甲 1。没有新行动种类。完整武器总表、60°、遭遇状态机仍未做。提示词 `docs/战斗遭遇深化A-Cursor提示词.md`
- **战斗遭遇深化 B（2026-10-26）**：增加栓动步枪、加兰德和 12 号双管。单发用攻击骰判故障，并扣这一发。`kind=reload` 装满或塞 1 发，不自动装填。提示词 `docs/战斗遭遇深化B-Cursor提示词.md`
- **战斗遭遇深化 C（2026-10-27）**：食尸鬼枪械伤害先减半再减护甲。咬住走战技，当回合扣 1D4，对抗 STR 挣脱。新增妖鬼和拜亚基。拜亚基吸血是 3D10 STR 极简档。提示词 `docs/战斗遭遇深化C-Cursor提示词.md`
- **战斗遭遇深化 D（2026-10-27）**：会话 encounter 记 round/order/active_index/combatants；`kind=encounter_start` / `encounter_next` 复用 turn_order，死者跳过；跑团页可开始遭遇与下一行动者，不自动选招。60°、追逐、多敌 AI 仍未做。提示词 `docs/战斗遭遇深化D-Cursor提示词.md`
- **全站体验改版 A（2026-12-03）**：`App.tsx` 新壳子 + `AccountMenu.tsx`；`Lobby.tsx` 重写，保留登录/会话/剧本/克隆/删除/建卡摘要开跑全部能力；衬线标题字体与大厅氛围背景；玩家界面隐藏服务状态与开发信息。不改后端 API
- **全站体验改版 B（2026-12-03）**：`Create.tsx`、`Scenarios.tsx`、`Rules.tsx` 重排；新增 `frontend/src/lib/friendly.ts`（`friendlyError` / `friendlyReason`）；`PageIntro` 改成 kicker + 衬线标题（跑团页同样受益，布局文案未动）；`index.css` 加 `color-scheme: dark`。不改后端 API，不改 `create/model.ts`、`Game.tsx`、`Lobby.tsx`
- **全站体验改版 C（2026-12-04）**：`Game.tsx` 重排为调查现场，玩家文案与错误提示改白话；`App.tsx` 新增 `WidePageFrame`，只有 `/game` 用 `max-w-6xl`。未改 `api/client.ts`、`create/model.ts`、后端与规则。

---

## 架构（当前）

```
浏览器 http://localhost:5173
  → Vite 代理 /api
  → GET /api/health          进程与规则库目录
  → POST /api/rules/roll     引擎掷 d100；可带净奖励或净惩罚
  → POST /api/rules/check    已有出目或骰面 → 六级成败（不在判定时另掷）
  → POST /api/rules/derive   已有属性 → 派生值
  → POST /api/rules/characteristics   引擎掷属性
  → POST /api/rules/combat/melee|maneuver|shot|autofire|seek-cover|first-aid
       玩家缺出目 → pending；出目到齐后才结算。战技默认不另造伤害；坠落参数齐了才扣血
       射击可带连射累计惩罚和半遮掩。寻找掩体不改生命。autofire 是一轮弹幕，shot 仍是单发
  → POST /api/rules/sanity        理智检定与损失
  → POST /api/rules/sanity/insight  临时疯狂的智力检定；默认表Ⅶ。表Ⅷ不掷战斗轮
  → POST /api/rules/sanity/phobia|mania  表Ⅸ、表Ⅹ。出目 N 对第 N 条
  → GET  /api/rules/weapons       武器子集。可选 era=1920s|modern|postwar。未知时代是空列表。未知 id 返回 404
  → POST /api/rules/weapons/reload  装满或塞 1 发。不写会话。跑团用 kind=reload
  → GET  /api/rules/foes          敌人简表（含妖鬼、拜亚基）。POST /api/rules/foes/spawn 给出可战斗的人物字典
  → GET  /api/rules/occupations  职业公式、信用范围、本职技能名额
  → POST /api/rules/skills        提交本职点与兴趣点，非法分配返回 400
  → GET  /api/knowledge/search    本地章节摘录，不结算
  → POST /api/knowledge/ask       默认固定摘要；llm=true 才根据摘录归纳
  → POST /api/create/advise       建卡文案。默认不调用模型，不返回技能表
  → POST /api/game/act            SSE：pending_roll / roll / vitals / narration / done
       narration 可带 refs。检索不改 resolution
       可选 session_id：只把上述事件写回 JSON，不在存档层重算
  → /api/auth/register|login|me|logout   本地文件账号。Bearer token 可作废
  → /api/sessions                 本地 JSON 会话：创建、列表、详情、改备注、克隆、删除。按 owner_id 隔离
  → GET  /api/scenarios           原创短篇目录
  → GET  /api/scenarios/{id}      正文。不存在返回 404
```

`/api/game/act` 是 KP 回合。同一个行动要自己把上一次带回的 `attacker_roll` 再提交。会话文件在 `backend/data/sessions/`，已 gitignore。账号在 `backend/data/users/`，也已 gitignore。有本机登录。MySQL 和 Chroma 默认关闭。剧本是 `backend/scenarios/` 里的原创短篇；`opening=true` 只把开场摘进叙事，不结算检定。

克隆有两种：`scope=full` 带走待掷和记录；`scope=investigator` 只留角色快照，清掉进行中的回合。

---

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 服务名、`stage=playable`、文档与健康检查入口 |
| GET | `/api/health` | `status` / `stage=playable`。`llm` 为 `configured`（配置里有密钥）或 `unwired`（没有密钥），不会为了显示 ok 去调用模型。`mysql` 为 `unwired`、`ok` 或 `error`；`chroma` 为 `unwired`、`ok`、`error` 或 `fallback`。默认 `auth=file`，MySQL 用户库连上后为 `mysql`。`knowledge.backend` 为 `keyword` 或 `chroma`。失败时可有 `mysql_error`，不含密码 |
| POST | `/api/rules/derive` | STR…EDU，可选 `LUCK` 与 `age`。返回半值、五分之一、HP、MP、初始理智、伤害加值、体格、MOV、兴趣点、母语 |
| POST | `/api/rules/characteristics` | 可选 `seed`、`luck_rolls`（1 或 2）。返回属性骰明细 |
| POST | `/api/rules/combat/order` | 按敏捷、格斗技能和准备开火排序 |
| GET | `/api/rules/weapons` | 武器子集。可选 `era=1920s`、`modern` 或 `postwar`。不认识的时代返回空列表和 200。单件未知 id 返回 404。不掷骰 |
| GET | `/api/rules/weapons/{id}` | 一件武器的伤害、贯穿、装弹量、故障值、价格和距离档 |
| POST | `/api/rules/weapons/reload` | 装满或塞 1 发。有 `weapon_id` 时容量以武器表为准。不写会话，不掷骰 |
| GET | `/api/rules/foes` | 敌人简表：邪教徒、食尸鬼、深潜者、妖鬼、拜亚基 |
| GET | `/api/rules/foes/{id}` | 一名敌人的平均值。未知 id 返回 404 |
| POST | `/api/rules/foes/spawn` | 按 id 生成可交给近战或射击的人物字典。未知 id 返回 404 |
| POST | `/api/rules/roll` | 可选 `seed`、`bonus_dice`、`penalty_dice`、`queue`（0–9 的个位再加各个十位）。无奖罚时仍是普通 d100 |
| POST | `/api/rules/check` | `value`、`roll` 或 `ones`+`tens_dice`，可选 `difficulty` 与奖罚骰。有骰面时由引擎选十位，再判六级 |
| POST | `/api/rules/combat/melee` | `response` 为反击 / 闪避 / 无。玩家缺 `attacker_roll` 或 `defender_roll` 时返回 `pending`。可选 `bonus_dice`、`penalty_dice`、`defenses_used_this_round`、`defender_attacks_per_round`、`immune_outnumbered`。缺省时与旧近战相同 |
| POST | `/api/rules/combat/maneuver` | `effect` 可为缴械、击倒、抱摔、拖拽、持续劣势、撞落、推出窗外、吸取属性、咬住、挣脱咬住、紧咬吸血。旧名「持续伤害」按持续劣势处理。缺战技出目时 `pending`。咬住当回合扣 1D4。挣脱是对抗 STR，缺出目只暂停。吸取且 `opposed_pow` 时，战技出目齐了才暂停缺的 POW。体格差达到 3 级直接返回无法发动。默认不另造伤害。可选寡不敌众字段，以及 `disadvantage_mode`、`fall_feet`、`fall_surface`、`drain_characteristic`、`drain_formula`、`drain_permanent`、`opposed_pow`、`attacker_pow_roll`、`defender_pow_roll`。不传时与原来的缴械等战技相同。`unsupported` 为空 |
| POST | `/api/rules/combat/shot` | 射击。难度可以是常规 / 困难 / 极难 / 大成功 / 不可能。可选 `bonus_dice`、`penalty_dice`、`accumulated_penalty`、`half_hidden`。净惩罚超过 2 枚时封顶并升难度。玩家缺 `roll` 时暂停，并带回最终难度和净骰。可选 `malfunction` 与 `fault_kind`：攻击骰达到故障值就停火，不另掷故障骰，已击发仍扣 1 发。这是单发，不拆弹幕 |
| POST | `/api/rules/combat/autofire` | 一轮全自动或短点射。`mode` 为 `full_auto` 或 `short_burst`。目标可带 `bullets`、`gap`、`half_hidden` 和自己的奖罚骰。可选 `burst_size`（2 或 3）、`bullets_per_target`、`magazine`、`malfunction`、`fault_kind`（哑弹或卡壳）、`rolls`、`queue`。缺玩家出目时 `pending.kind` 为弹幕。返回分组、浪费弹、耗弹和故障。这条直连接口不写会话。不改单发射击 |
| POST | `/api/rules/combat/seek-cover` | 寻找掩体。缺出目时 `pending.kind` 为寻找掩体。成功才标记射击者惩罚；无论成败都失去下次攻击。`attacks_per_round` 大于 1 时失去全部攻击机会。不改生命 |
| POST | `/api/rules/combat/first-aid` | 急救。濒死时稳定为 1 点生命，不生成攻击 |
| POST | `/api/rules/sanity` | `success` / `failure` 形如 `0`、`1D6`、`1D4+1`。大失败取失败项最大值 |
| POST | `/api/rules/sanity/insight` | 智力检定成功才临时疯狂。默认 `symptom_table=vii`：`queue` 是小时、扣轮、症状。`viii` 只有小时和症状，`bout_rounds` 为空。`expand_tables` 默认 false，9/10 只标 `needs_phobia_roll` / `needs_mania_roll`。设为 true 才附 `phobia_*` 或 `mania_*`。缺智力出目仍暂停。不改生命和物品 |
| POST | `/api/rules/sanity/phobia` | 表Ⅸ。`roll` 或 `entry` 为 1–100；都不传则引擎 `draw(100)`。100 是双零。返回 `phobia_roll`、`phobia_id`、`phobia_summary`、`phobia_latin` |
| POST | `/api/rules/sanity/mania` | 表Ⅹ。字段与恐惧对称，前缀是 `mania_` |
| POST | `/api/rules/sanity/treatment` | 一个月疗程。`care` 为 `private` 或 `asylum`。私人 01–95 成功，96–00 拒绝。收容默认 01–50 成功、51–95 无疗效、96–00 拒绝；`asylum_threshold` 夹在 5–95。成功返回 `needs_recovery_san_check`，1D3 已由引擎掷。给出 `psychoanalysis` 且没有 `psychoanalysis_roll` 时 `pending` 为精神分析。`blocked_this_month` 为真时空转并清掉阻挡。不在这里做脱离检定 |
| POST | `/api/rules/development` | 幕间成长。`entries` 为 `{label,value,marked}`。玩家 `rolls` 与可成长的标记对齐。缺出目时 `pending.kind` 为幕间成长。改善时引擎从 `queue` 取 1D10；本次跨过 90 再取 2D6 加理智，封顶 `san_max`（默认 99）。返回逐项结果、新理智和空的 `marks`。不改掉落或经济 |
| POST | `/api/rules/development/mark` | 只判断一次能否打成长标记。成功、净奖励不大于 0、对抗取胜，且不是神话或信用，才把技能名放进 `marks` |
| GET | `/api/rules/occupations` | 可选 `source=keeper` 或 `investigator`。返回公式、信用范围和技能名额 |
| POST | `/api/rules/skills` | `occupation` 可用 id（如 `keeper/记者`）或唯一中文名。`occupation_points` / `interest_points` 是技能名到点数。非法分配 400 |
| POST | `/api/game/act` | `text/event-stream`。`kind` 为 skill / melee / maneuver / shot / semiauto / autofire / first_aid / medicine / sanity / insight / talk / wait / treatment / development。缺出目时只有 `pending_roll` 和 `done`，不检索。`click=true` 由引擎掷玩家的 d100；若带了奖励骰或惩罚骰，按净骰取十位。结算后的 `narration` 可带最多两条 `refs`。默认固定句加引用；`llm=true` 且有密钥时，模型只根据 resolution 和摘录改写。`wait` 不调用模型。目录缺失时仍是固定句。可选 `session_id`：回合后把待掷、生命、理智、战技状态和发作轮写入该会话。会话里的 `bout_rounds` 覆盖请求体。正整数时，近战、射击、战技返回 400，不写待掷。`wait` 把正整数减 1。会话有主且 token 不是这位主人时拒绝写回，无主会话仍可匿名写回。`opening=true` 时，若会话已有剧本，用开场摘录替换交谈句子，并且不调用模型、不检索。`kind=treatment` 是本月疗程：成功分支先暂停，`phase=recovery` 再带出目或 `click=true` 做脱离理智检定。会话里的 `treatment_blocked_next` 会让这一月空转并清除阻挡。理智结果 `indefinite` 为真时写回 `underlying_insanity`、`san_day_start` 和 `san_lost_today`。技能、射击、急救、医学，以及近战或战技的胜者，在成功且没有净奖励时把 `skill_mark` 写入 `skill_marks`；请求可带 `skill_label`，技能检定没给名字就不标记。`kind=development` 用会话上的标记和技能值做幕间成长。缺玩家出目只暂停；`rolls` 或 `click=true` 之后才加 1D10、可能的 2D6，并清空标记。客户端不能用这次请求改高技能值。`kind=luck_recover` 写回 `stats.LUCK`。`kind=habit_fear` 把 `habit_fear` 每条减 1。理智检定可带 `creature` 和 `habit_cap` 来截断损失。`kind=training` 只改一项技能，不加理智。`kind=autofire` 是全自动或短点射：`mode` 为 `full_auto` 或 `short_burst`，`targets` 可带 `bullets`、`gap` 和 `half_hidden`。全自动可有多个目标，短点射多个目标返回 400。缺某一组出目只暂停，不扣弹。整轮结束后才把 `magazine_left` 写回会话弹匣。正整数战斗轮同样拒绝 `autofire`、`semiauto` 和 `seek_cover`。`kind=seek_cover` 是寻找掩体，缺出目只暂停，不改生命。`kind=self_help` 是幕间自救。`kind=psycho_cure` 是消除一条恐惧或躁狂，相位先是 `psychoanalysis`，再是 `symptom_san`。`kind` 不是这套字面量时返回 422 |
| POST | `/api/auth/register` | `username` 与 `password`。密码至少 8 位。重名或过短返回 400。响应只有 `id` 和 `username` |
| POST | `/api/auth/login` | 成功返回 `token` 和 `user`。密码不对返回 401，不说明是哪一项错 |
| GET | `/api/auth/me` | `Authorization: Bearer <token>`。无 token 或已作废返回 401 |
| POST | `/api/auth/logout` | 作废服务端 token。成功 204 |
| POST | `/api/sessions` | 创建。请求体可带建卡结果。当前生命不能高于最大生命。带了有效 token 时写入 `owner_id`；不带则仍是无主会话 |
| GET | `/api/sessions` | 列表摘要：id、名称、更新时间、是否待掷、生命、理智。已登录只含自己的；未登录只含无主会话 |
| GET | `/api/sessions/{id}` | 详情。不存在返回 404 |
| PUT | `/api/sessions/{id}` | 可改名称、备注、剧本号、待掷。剧本号必须在目录里，或传空以清空。不能改高或重写生命、魔法、理智、属性和技能。不存在返回 404 |
| POST | `/api/sessions/{id}/clone` | `scope=full` 整场深拷贝；`scope=investigator` 只克隆角色并清空记录与待掷 |
| DELETE | `/api/sessions/{id}` | 成功 204。不存在返回 404 |
| GET | `/api/scenarios` | 原创短篇列表：id、标题、时代、简介、标签 |
| GET | `/api/scenarios/{id}` | 详情含正文。不存在或 id 不合法时返回 404 |
| GET | `/api/knowledge/search` | `q`、`limit`、`source=keeper\|investigator\|all`。返回 path、章节、标题、分数和摘录。目录缺失时 `ready=false` 且结果为空，不崩溃 |
| POST | `/api/knowledge/ask` | 先检索。`llm` 默认 false，只返回固定摘要和引用。`llm=true` 且有密钥时，模型只能根据摘录复述；无密钥不会假装已调用 |
| POST | `/api/create/advise` | 建卡文案。`kind` 为 `name` / `backstory` / `explain` / `occupation_tips` / `occupation_suggest` / `polish` / `scenario_suggest`。`llm` 默认 false。返回 `suggestion`、`suggestions`、`llm_used`、`llm_note`，解释和点数思路可带 `refs`。无密钥时 `llm_used=false`，备注为未配置密钥。职业 id 和剧本 id 只来自现有目录。未知种类返回 400。不返回 `roll`、`skills` 或 `occupation_spent` |
| GET | `/docs` | FastAPI 自动文档 |

有本机文件登录。MySQL 和 Chroma 要在 `.env` 里显式打开，默认不连。示范剧本是原创教学短篇，不是官方模组全文。玩家战斗和理智检定不在接口里自己补骰，除非请求写了 `click=true`。默认叙事不连模型。存档不负责加血。剧本正文不负责结算。规则、建卡、检索和剧本目录不要求登录。

---

## 技术栈与目录

| 层 | 现在 | 以后 |
| --- | --- | --- |
| HTTP | FastAPI + Uvicorn | 同左 |
| 前端 | Vite + React 18 + TS + React Router + Tailwind + shadcn/ui | 同左 |
| 规则 | d100、检定、建卡、职业技能点、战斗、理智 | 同左 |
| 编排 | LangGraph：`play` 结算，`narrate` 只在出目之后 | 同左 |
| 检索 | 默认关键词。`COC_CHROMA_ENABLED=true` 且集合可用后走 Chroma，失败退回关键词 | 同左 |
| LLM | 叙事和建卡顾问默认都不调用。`llm=true` 且有密钥时，叙事只改写已结算结果；顾问只写中文文案 | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 存储 | 默认本地 JSON。`COC_MYSQL_ENABLED=true` 且连上后，账号和会话改走 MySQL | 同左 |

```
COC/
├── AGENT.md                  # 本文件
├── README.md                 # 人类入口
├── 资料/                     # 本地保留；gitignore
│   ├── rulebook-text/
│   └── rulebook-kb/          # 主源：keeper + investigator
├── backend/
│   ├── app/main.py           # FastAPI
│   ├── app/api/routes.py     # /api/health
│   ├── app/api/rules.py      # 规则 HTTP，只转发
│   ├── app/api/game.py       # KP 回合 SSE
│   ├── app/api/knowledge.py  # 条文检索 HTTP
│   ├── app/knowledge/search.py
│   ├── app/sessions/store.py # 本地 JSON 会话
│   ├── app/api/sessions.py
│   ├── app/scenarios/loader.py
│   ├── app/api/scenarios.py
│   ├── scenarios/            # 原创短篇，可提交
│   ├── data/sessions/        # 运行时会话，gitignore
│   ├── data/users/           # 账号与 token，gitignore
│   ├── app/rules/            # dice · creation · skills · occupations · combat · sanity · sanity_tables
│   ├── app/create/advise.py  # 建卡文案。不掷骰，不分配技能
│   ├── app/api/create.py     # POST /api/create/advise
│   ├── app/auth/store.py     # 本地账号。密码哈希，token 可作废
│   ├── app/api/auth.py       # /api/auth/register|login|me|logout
│   ├── app/db/mysql.py       # 可选 MySQL。连不上就退回文件
│   ├── app/knowledge/chroma_index.py  # 可选 Chroma。失败退回关键词
│   ├── app/graph/game.py     # LangGraph：先结算，后叙事。检索只进 narrate
│   ├── scripts/check_skeleton.py
│   ├── scripts/check_rules_core.py
│   ├── scripts/check_occupations.py
│   ├── scripts/check_combat_sanity.py
│   ├── scripts/check_sanity_tables.py
│   ├── scripts/check_kp.py
│   ├── scripts/check_kp_knowledge.py
│   ├── scripts/check_knowledge.py
│   ├── scripts/check_sessions.py
│   ├── scripts/check_bonus_penalty.py
│   ├── scripts/check_autofire_difficulty.py
│   ├── scripts/check_autofire_barrage.py
│   ├── scripts/check_maneuver.py
│   ├── scripts/check_scenarios.py
│   ├── scripts/check_create_advise.py
│   ├── scripts/check_auth.py
│   ├── scripts/check_mysql_chroma.py
│   ├── scripts/migrate_file_to_mysql.py
│   ├── scripts/gen_occupations.py   # 本机有资料/ 时重抽职业表
│   ├── requirements.txt
│   ├── .env                  # 本地密钥（gitignore，骨架不使用）
│   └── run.py                # uvicorn --reload :8000
└── frontend/src/
    ├── pages/                # Lobby · Create · Game · Rules · Scenarios
    ├── components/ui/        # shadcn：按钮、表单、卡片、对话框
    ├── components/fields.tsx # 页头、步进器、提示等组合
    ├── index.css             # Tailwind 与暗色 CSS 变量
    ├── create/model.ts       # 本职行；摘要键 coc-investigator-draft
    └── api/client.ts         # 规则请求、SSE、条文检索
```

---

## 环境启动（Windows / PowerShell）

后端：

```powershell
cd backend
# 若尚无 venv：
# D:\anaconda\python.exe -m venv .venv
# .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

.venv\Scripts\python.exe run.py
```

前端：

```powershell
cd frontend
npm.cmd install --registry=https://registry.npmmirror.com   # 首次
npm.cmd run dev
```

不需要 `init_db.py`。MySQL 和 Chroma 默认关闭，要导入时再跑 `scripts/migrate_file_to_mysql.py`。KP 默认不调用模型。

---

## 自检

在 `backend/` 下：

```powershell
.venv\Scripts\python.exe scripts\check_skeleton.py
```

通过条件：`GET /` 与 `GET /api/health` 为 200，`stage` 为 `playable`，守秘人与调查员规则目录都在。

规则闭环：

```powershell
.venv\Scripts\python.exe scripts\check_rules_core.py
```

通过条件：d100 的 `00` 读作 100；六级成败与大失败上限符合 `keeper/05`；哈维的派生值、伤害加值表边界、年龄表和属性骰公式成立。

战斗与理智：

```powershell
.venv\Scripts\python.exe scripts\check_combat_sanity.py
```

通过条件：比尔奇老爹的极难拳击造成 7 点；反击平手由攻击方命中；15 点生命的重伤线是 8；轻伤到 0 只昏迷；濒死维持从下一轮结束开始；急救不生成攻击；食尸鬼理智例子损失 4；一次损失 5 点才进入临时疯狂门槛，且智力检定成功才会疯狂。寻找掩体成功才标记射击惩罚，失败同样失去下次攻击，多攻失去全部机会，生命不变。半遮掩给射击者 1 枚惩罚骰。智力成功时 `queue` 先出小时再出扣轮和症状；9 是恐惧且默认结果里没有 `phobia_roll`；失败不消耗这两枚骰。

表ⅧⅨⅩ：

```powershell
.venv\Scripts\python.exe scripts\check_sanity_tables.py
```

通过条件：表Ⅶ的 4 仍是偏执，并保留扣轮。表Ⅷ的 2、3、4、6 分别是被窃、遍体鳞伤、暴力倾向、重要之人，且没有战斗轮。默认不展开百表。`expand_tables` 后 9 带出洗澡恐惧症，指定 100 带出喜兽癖。恐惧和躁狂各 100 条；1 与 100 对上书的首尾；`00` 读作 100。非法出目返回 400。

连射难度：

```powershell
.venv\Scripts\python.exe scripts\check_autofire_difficulty.py
```

通过条件：2 枚惩罚仍是常规；第 3 枚变成困难和 2 枚惩罚；继续升到极难、大成功、不可能；已经不可能时不再升。大成功难度只有 01 成功。不可能难度即使 01 也失败。射击累计 3 枚惩罚后，技能 50 出目 40 不再命中。`ShotIn` 能把奖罚和累计惩罚传进暂停结果。

全自动弹幕：

```powershell
.venv\Scripts\python.exe scripts\check_autofire_barrage.py
```

通过条件：技能 47、63、20、40 的组上限是 4、6、3、4。短点射只打 2 或 3 发。技能 63 的第四组是 2 枚惩罚加困难难度。三目标间距各 3 米浪费 6 发，总耗弹 18，惩罚仍是 0、1、2。常规成功命中一半；极难成功 4 发全中且前两发贯穿；难度已是极难时不贯穿。半遮掩加在第三次检定上会封顶并升到困难。卡壳后停火，`queue` 锁住 1D6。玩家没出目只返回弹幕暂停。`/api/rules/combat/autofire` 能提交多目标。单发射击仍不带故障字段。

跑团页弹幕：

```powershell
.venv\Scripts\python.exe scripts\check_autofire_game.py
```

通过条件：缺出目只有暂停，弹匣不变。点一次只补下一组。整轮结束后 `ammo_spent` 和 `magazine_left` 写回会话。空匣不打，弹不够会截断。短点射只扣 2 或 3 发。第 n 组累计惩罚是 n-1。正整数战斗轮拒绝弹幕。直连接口仍不带 `magazine_left`。

多目标弹幕：

```powershell
.venv\Scripts\python.exe scripts\check_autofire_multitarget_ui.py
```

通过条件：双目标间距 3 浪费 3 发，弹匣扣掉耗弹。各组出目带目标名。短点射两个目标返回 400 且弹匣不变。单目标缺出目仍只暂停。

寻找掩体跑团：

```powershell
.venv\Scripts\python.exe scripts\check_seek_cover_game.py
```

通过条件：缺出目只暂停，生命不变。点掷成功带 `cover_penalty_on_shooter`，失败仍 `lose_next_attack`。每轮 2 次攻击则 `attacks_lost` 为 2。正整数战斗轮返回 400。直连 `/api/rules/combat/seek-cover` 仍可用。

行动种类：

```powershell
.venv\Scripts\python.exe scripts\check_act_kind.py
```

通过条件：`ActKind` 与图里的 kind 一致。非法 kind 返回 422，不写待掷。技能、交谈和寻找掩体仍能进图。

幕间自救：

```powershell
.venv\Scripts\python.exe scripts\check_self_help.py
```

通过条件：待掷不改理智，动用关键连接时待掷带 1 枚奖励骰。成功加队列里的 1D6，封顶。失败减 1，并失去关键连接。关键连接成功可清潜在疯狂。恐惧、躁狂、创伤和神话支柱返回 400。`PUT` 不能抬理智。

消除症状：

```powershell
.venv\Scripts\python.exe scripts\check_psycho_cure.py
```

通过条件：先暂停精神分析，通过后再暂停理智检定。两次都成功才删除该条，理智不加。普通失败不删。大失败减 1D6。删除后这条不再提供惩罚骰。`PUT` 不能抬理智。

幸运回复：

```powershell
.venv\Scripts\python.exe scripts\check_luck_recover.py
```

通过条件：待掷不改幸运。出目 37、当前 15、队列 6 时幸运变成 21。出目不超过当前幸运则不变。加值后不超过 99。请求里更低的幸运会被会话覆盖。`PUT` 不能改幸运。

习惯恐惧：

```powershell
.venv\Scripts\python.exe scripts\check_habit_fear.py
```

通过条件：累计达到上限后再遭遇，实际损失为 0。幕间每条减 1，不会减成负数。理智检定带存在名字时写回 `habit_fear`。客户端不能把已有上限改高来多扣。`PUT` 不能改账本。

四月训练：

```powershell
.venv\Scripts\python.exe scripts\check_training.py
```

通过条件：待掷不改技能。出目 08、技能 20 不涨。出目 68、技能 55、队列 3 变成 58。跨过 90 不加理智，也不清成长标记。神话和信用评级返回 400。`PUT` 不能改技能。

经济回顾：

```powershell
.venv\Scripts\python.exe scripts\check_economy.py
```

通过条件：信用评级 41 在 1920 年代是标准，表内现金 82、其他资产 2050、消费水平 10。已有现金 80、结算后信用评级 34 时，现金变成 148。没有现金时按表填 68，不是 136。发家队列 4、3、9 从 41 到 57，其他资产保持遗产数额。变卖出目 7 后其他资产仍是 50。生活如常不改信用评级和其他资产，仍加入表内现金。`PUT` 不能改信用评级、现金或其他资产。没有玩家待掷。

背景编辑：

```powershell
.venv\Scripts\python.exe scripts\check_background.py
```

通过条件：玩家可以新增六种背景之一。非法种类、锁定条目和守秘人条目都不能改或删。删掉当前关键连接指向的条目时，连接清空。`set_key` 之后关键连接等于该条正文。恐惧和躁狂不能经背景编辑删除。`PUT` 不能改关键连接、不能拆锁定条目、不能清掉恐惧。旧档没有 `background_entries` 时按空表处理。自救会读到新的关键连接。没有玩家待掷。

职业技能点：

```powershell
.venv\Scripts\python.exe scripts\check_occupations.py
```

通过条件：会计师是教育×4、信用 30–70；记者本职点 336、兴趣点 170；母语底值等于教育，闪避底值是敏捷的一半；信用 41 被拒绝；克苏鲁神话、投错技能、超过 99 都被拒绝。

KP 图：

```powershell
.venv\Scripts\python.exe scripts\check_kp.py
```

通过条件：技能检定、玩家攻击和理智检定在没有出目时只返回 `pending_roll`，且不调用叙事；提交出目或 `click=true` 之后才有 `roll`、`vitals` 和叙事。敌人攻击可以先掷，但在玩家闪避掷出之前不叙述成败。

叙事检索：

```powershell
.venv\Scripts\python.exe scripts\check_kp_knowledge.py
```

通过条件：技能待掷时不调用检索，也没有 `refs`。技能值 55、出目 40 仍是常规成功，叙事里有固定句和至多两条短摘录，且摘录指向 `keeper/05`。规则库目录缺失或检索抛错时，叙事退回「骰子落定，这一下是常规成功。」模型提示词只包含已结算结果和摘录，并写明不得改数字。

剧本目录：

```powershell
.venv\Scripts\python.exe scripts\check_scenarios.py
```

通过条件：列表里有两篇原创短篇；详情含开场与检定提示；不存在的 id 返回 404；未知剧本号不能写入会话；`opening=true` 把开场摘进叙事且不要求掷骰。没有剧本时读开场返回 400。

奖励骰与惩罚骰：

```powershell
.venv\Scripts\python.exe scripts\check_bonus_penalty.py
```

通过条件：个位 4、十位 4 与 2 的奖励取 24；个位 1、十位 2 与 4 的惩罚取 41；一奖励一惩罚只留一个十位；两枚奖励取最低；`00` 先读成 100。技能检定在出目前只返回净骰，点掷后才叙事。

战技：

```powershell
.venv\Scripts\python.exe scripts\check_maneuver.py
```

通过条件：体格低 1 级是 1 枚惩罚骰，低 3 级不能发动；哈维例子里 12 与 22 取 22，反击方更高成功等级时由反击造成伤害且不取极限；缴械、击倒不改生命；闪避平手不算战技成功。持续劣势成功且伤害为 0；旧名持续伤害记成持续劣势。撞落不给坠落参数时不扣血；20 英尺水泥、队列 3 和 4 时为 2D10、伤害 7。推出窗外复用坠落公式。吸取属性按队列扣 STR；POW 对抗未取胜则属性不变。规则接口可提交持续劣势。`unsupported` 为空，其中不再包含寡不敌众。本轮已防御达标的近战和战技净骰为 +1 奖励；免疫或次数不够则为 0；射击不加。

发作跳过与回写：

```powershell
.venv\Scripts\python.exe scripts\check_bout_skip.py
```

通过条件：正整数战斗轮拒绝近战、射击和战技，轮数不变，也没有待掷。技能、交谈和急救仍可提交。`wait` 从 2 减到 0 之后近战恢复。`bout_rounds` 为 `None` 不拦截。表Ⅶ成功写入战斗轮，失败不清除。持续劣势、撞落和吸取写回会话；没给坠落参数时生命不变，25 英尺水泥按队列扣血。缺出目只暂停。保存不能把属性加回去。

恐惧与躁狂惩罚：

```powershell
.venv\Scripts\python.exe scripts\check_symptom_penalty.py
```

通过条件：潜在疯狂且面对恐惧源时，技能待掷的惩罚比基线多 1；战斗或逃跑则不多。躁狂对称，已沉浸则不多。两条同时触发仍是 1。理智检定的事件里没有 `symptom_penalty`。不带这些字段的近战惩罚仍是 0。智力检定展开表Ⅸ后，会话读到洗澡恐惧症；同 id 再记一次不重复。

半自动连射与弹匣：

```powershell
.venv\Scripts\python.exe scripts\check_semiauto_ammo.py
```

通过条件：3 发的累计惩罚是 0、1、2；再多 1 枚惩罚时第 3 发升难度。缺第 2 发出目就停住，后面的不结算；点一次只补一发。`magazine=2` 声明 3 发只打 2 发，耗弹 2，剩余 0。会话在整轮结算后弹匣减少，待掷时不变。单发再减 1。没有 `magazine` 的旧射击不出现 `magazine_left`。保存仍不能抬高生命。

---

## Git / 代理

- 远程：`origin` → `https://github.com/MirroR0102/COC.git`，主分支 `main`
- 用户未要求 push 时，本地可以超前 origin 多个 commit
- 直连 443 失败时（不要改全局 git config）：

```powershell
$env:HTTPS_PROXY="http://127.0.0.1:7892"
git -c http.proxy=http://127.0.0.1:7892 -c https.proxy=http://127.0.0.1:7892 push origin main
```

---

## 设计原则

- 旧实现已删除。不要从 git 历史把整份 `game.py` 或规则引擎贴回来硬修；按 `rulebook-kb` 主源重写。
- 新规则口径先写进 `app/rules/*` 与 check 脚本，再让叙事引用条文。摘录不能改写已经结算的数字。
- 前端是 Vite + React + Tailwind + shadcn。暗色主题在 `frontend/src/index.css`。建卡、跑团和剧本用同一套 shadcn 组件。界面重建不改 API。页面不掷骰、不算成败。
- 会话只保存状态。把已有角色的生命改高会被拒绝。剧本只保存 id 和展示用正文，不在存档层重算规则。
- 用户说「提交」= commit；「上传 / 推送」= push。
- **做完用户要求 → 改 `AGENT.md` + `README.md` →（若用户要求）再 commit。**
