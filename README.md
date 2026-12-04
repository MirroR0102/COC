# 旧日低语 · COC 跑团

网页端克苏鲁跑团（Call of Cthulhu 第七版）：AI 守秘人（KP）主持单人冒险；
玩家在浏览器里建卡、选剧本、行动、检定、战斗与理智结算。

仓库：https://github.com/MirroR0102/COC  
本机默认：后端 `127.0.0.1:8000`，前端 `http://localhost:5173`，API 文档 `/docs`。

**文档分工：** 人类读本 README；后续智能体请只读仓库根目录 [`AGENT.md`](./AGENT.md)。  
完成一项开发任务后，必须**同时更新** `README.md` 与 `AGENT.md`，两份口径保持一致。

---

## 当前状态（2026-10-18）

旧的 `backend/` 与 `frontend/` 已清空，重做成可启动的骨架。规则底稿留在本地 [`资料/rulebook-kb/`](./资料/rulebook-kb/)（守秘人 + 调查员）和 `资料/rulebook-text/`。

现在能做的事：大厅查看调查记录和原创短篇；建卡向导掷属性、看派生、选职业并提交技能点，确认后可保存为会话。建卡页可以打开顾问，要一段姓名、背景或分配思路；这个开关默认关着，关掉时不会请求大模型。顾问只写文案，填进姓名或简介不会改已经掷出的属性，也不能代替技能提交。选中剧本后可以写入会话再开跑；跑团页加载会话后提交行动，技能和射击可以带奖励骰或惩罚骰，也可以使用战技。需要检定时先停住，点「掷骰」后才看到出目和叙事。结算之后的叙事会附上最多两条规则摘录；规则库缺失时仍是原来的固定句。也可以读当前剧本的开场。检索页按词查找规则书章节摘录。规则接口负责检定、战斗、战技、寡不敌众、寻找掩体、半遮掩、连射惩罚封顶、全自动弹幕和理智。战技还包括持续劣势、撞落、推出窗外和吸取属性。临时疯狂成功后会再掷战斗轮和表Ⅶ症状；也可以改用表Ⅷ，并查恐惧或躁狂百表。检索和剧本都不改数值。大厅可以注册本机账号并登录；登录后只看到自己的会话，不登录仍可掷骰、建卡和检索，并看到没有主人的旧会话。账号和会话默认都在这台电脑的文件里。`.env` 里把 `COC_MYSQL_ENABLED` 或 `COC_CHROMA_ENABLED` 设成 true 并且真能连上，才会改用 MySQL 或 Chroma；连不上就自动退回文件和关键词检索。示范剧本是原创教学短篇，不是市售模组。

### 规则真源

| 优先级 | 路径 | 说明 |
| --- | --- | --- |
| 主源 | `资料/rulebook-kb/keeper/` + `investigator/` | 《守秘人规则书》《调查员手册》中译章节切块 |
| 全文校验 | `资料/rulebook-text/` | 同书 PDF 抽取全文 |
| 仅对照 | 基础规则 / 快速启动 / 第三稿（同在 rulebook-text） | 不作唯一真源 |

社群汉化，**仅本地**；勿公开分发。说明见 [`资料/rulebook-kb/README.md`](./资料/rulebook-kb/README.md)。

## 当前待办

- **幕间补全 A 已落地**：跑团页可以点「幸运回复」「习惯恐惧消退」和「四月训练」。幸运出目高于当前值才加 1D10，不超过 99。习惯恐惧按神话存在记账，满了再遇到就不再扣理智，幕间每种减 1。训练只长一项技能，不加理智。提示词：`docs/幕间补全A-Cursor提示词.md`。
- **幕间补全 B 已落地**：跑团页可以点「经济回顾」。选好结果后由服务端掷骰，页面上没有「掷骰」等待。现金按结算后的信用评级加进余额。变卖家产的例子：原来现金 80，加上表内 68，变成 148，其他资产仍是 50。提示词：`docs/幕间补全B-Cursor提示词.md`。
- **幕间补全 C 已落地**：跑团页可以添加自己的背景，再点「标为关键连接」。伤口、神话书和守秘人写下的条目不能在这里改。恐惧和躁狂仍要点「本月尝试消除」。保存备注不能改关键连接。花费幸运改出目和逐日开销账仍未做。神话书已落地，见下。提示词：`docs/幕间补全C-Cursor提示词.md`。
- **幕间补全 D 已落地**：跑团页可以选择伊波恩之书英文残本，再点「泛读」「精读」或「学法术」。泛读和学法术如果没填出目，会停在「掷骰」；精读没有这一步。相信书里的内容时，理智损失由服务端掷。哈维例：神话从 0 到 3，理智从 70 减去 6 变成 64，最大理智变成 96。不信者不加这次理智损失。保存备注不能改神话、已学法术或书的进度。这里不施法，也不花费幸运，也不逐笔记日常开销。提示词：`docs/幕间补全D-Cursor提示词.md`。
- **战斗遭遇深化 A 已落地**：近战或射击里可以选武器、载入对方。徒手是 1D3，.38 左轮是 1D10 并贯穿。载入深潜者后对方护甲是 1，生命 13。点「本轮行动顺序」看谁先动。没有新的行动种类。完整武器表、60° 弹幕、多敌人自动战斗仍未做。提示词：`docs/战斗遭遇深化A-Cursor提示词.md`。
- **战斗遭遇深化 B 已落地**：射击页可以按时代筛选武器，霰弹可以选近、中、远档。新增 .30-06 栓动步枪、加兰德 M1/M2 和 12 号双管霰弹枪。单发的攻击骰达到故障值就停火，这一发仍算打出。点「装满」或「塞 1 发」花一个动作补弹，命中不会自动把弹匣填满。完整武器表、自动装填、60° 弹幕仍未做。提示词：`docs/战斗遭遇深化B-Cursor提示词.md`。
- **战斗遭遇深化 C 已落地**：射击打食尸鬼会先把掷出的伤害减半再扣生命。战技里可以咬住（当回合 1D4）和挣脱（对抗力量）。敌人名单增加妖鬼和拜亚基。拜亚基的紧咬吸血只做每回合 3D10 力量，不回复。提示词：`docs/战斗遭遇深化C-Cursor提示词.md`。
- **战斗遭遇深化 D 已落地**：跑团页可以「开始这场冲突」，看到当前轮次、行动顺序和当前行动者，并点「下一行动者」推进。遭遇状态写入会话，刷新后回填；已死者自动跳过。`encounter_start` 和 `encounter_next` 是新行动种类，无玩家骰。旧的「本轮行动顺序」仍只读预览。60° 几何、完整武器表、自动装填、追逐、多敌人自动战斗仍未做。提示词：`docs/战斗遭遇深化D-Cursor提示词.md`。
- **全站体验改版 A 已落地**：新壳子和新大厅。顶栏是品牌、居中导航和右侧账户入口，登录、注册、退出都收进账户侧栏。大厅是一屏英雄区：衬线大标题「旧日低语」、一个主按钮（有记录时是「继续调查」，没有时是「创建调查员」）、两个次级链接，加一行续玩摘要（剧本、生命、理智、有没有骰没掷）。下面是「调查记录」：选剧本、加载、复制整场、只复制角色、删除、用刚做好的角色开跑，能力都还在。玩家界面不再出现服务状态、数据库、规则目录路径、接口原文这类开发信息，失败只说白话。标题改用思源宋体。其余页面只换了壳子，内容没动。不改后端 API。提示词：`docs/阶段-全站体验改版A-壳子与大厅-Cursor提示词.md`。
- **全站体验改版 B 已落地**：建卡、剧本、检索三页换成同一套样子和玩家说法。建卡仍是四步，职业改成可搜索、可滚动的列表（来源筛选还在），确认页的按钮是「记入调查记录」和「去开场」；技能分配不合法时会说明原因（例如本职点超限）。剧本目录能区分「正在读取」和「暂时没有」，年代写成「一九二五年」，正文是适合阅读的窄栏排版。检索结果只显示书名、标题和摘录，不再显示文件路径；「请人根据摘录写一段说明」默认关闭。这三页的失败提示都是白话。不改后端 API，跑团页没动。提示词：`docs/阶段-全站体验改版B-建卡剧本检索-Cursor提示词.md`。
- **全站体验改版 C 已落地**：跑团页改名「调查现场」。有打开的调查记录时，上面是一条状态条：衬线的调查名称、「调查员 · 剧本」一行、生命 / 理智 / 幸运三格，右边是「读开场」「保存备注」；名称与备注收在折叠区里。没有打开时给一段引导，可以「带上刚做好的角色」或回大厅，不显示遭遇板、武器或症状。宽屏左边是故事、右边是行动，窄屏故事在上。故事是阅读排版；要掷骰时末尾只有一张「等你掷骰」卡和一个「掷骰」按钮。右栏分「现场」和「幕间」：现场默认只显示当前这一种行动的设置，武器选择留在射击、近战、战技里；这段调查有进行中的冲突时，同一页右栏展开遭遇板，「开始这场冲突」在「载入对方」之后。幕间按成长与训练、幸运回复、习惯恐惧、经济回顾、背景与关键连接、神话书、自救、消除恐惧或躁狂、护理疗程分类。叙述改写、症状与触发和「带上刚做好的角色」收进「更多」。急救、医学的对象是当前对方。能力都保留，不改后端 API。提示词：`docs/阶段-全站体验改版C-跑团-Cursor提示词.md`。现有五个页面的三段体验改版（A、B、C）已全部完成。
- **上批已落地**：弹幕多目标、寻找掩体、自救和消症。全自动最多三个目标，间距只浪费弹药。跑团可以寻找掩体，成功后下一次射击可半遮掩，不改生命。幕间可以自救：失败失去 1 点理智，成功由服务端加 1D6。已有的恐惧或躁狂可以本月尝试消除，两次检定都通过才删掉一条，不加理智。这和每月护理疗程不是同一个按钮。写错的行动种类会得到 422。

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
- [x] **补强 · 连射难度**：第三枚及以后的净惩罚改为升难度
- [x] **补强 · 全自动弹幕**：分组、短点射、换目标浪费弹、半中与贯穿、故障停火
- [x] **补强 · 寡不敌众**：达标后的近战加 1 枚奖励骰
- [x] **补强 · 掩体**：寻找掩体和半遮掩。不改生命
- [x] **补强 · 临时疯狂扣轮**：1D10 战斗轮和表Ⅶ症状。默认不展开百表
- [x] **补强 · 剩余战技**：持续劣势、撞落、推出窗外、吸取属性。不每轮自动扣血
- [x] **补强 · 战技下拉与发作跳过**：跑团页可选这八种战技。正整数战斗轮不能主动攻击或用战技。跳过本轮减 1。状态会记在会话里
- [x] **补强 · 表ⅧⅨⅩ**：总结症状，以及恐惧和躁狂各 100 条。不自动改生命或物品
- [x] **补强 · 建卡顾问**：默认关闭。只写姓名、背景和建议。掷骰和技能提交仍走规则接口
- [x] **补强 · 轻量登录**：大厅可注册、登录和退出。会话按账号分开。默认存在本地文件
- [x] **补强 · 可选 MySQL / Chroma**：默认关闭。配好并连上才保存账号、会话或改用向量检索
- [x] **补强 · 恐惧躁狂惩罚骰**：面对诱因时，技能和战斗最多加 1 枚惩罚骰。理智检定不加
- [x] **补强 · 半自动连射与弹匣**：同一目标一次最多 3 发，按发加惩罚。会话里记下的弹匣会在结算后减少
- [x] **补强 · 不定性疯狂疗程**：潜在疯狂下每月可选私人护理或收容机构。成功后再掷一次理智，通过才脱离
- [x] **已落地 · 幕间成长（原「战利品」）**：战利品 = 幕间成长。成功使用技能会打标记，幕间再点掷决定是否加 1D10。不是掉落或商店
- [x] **已落地 · 全自动弹幕跑团页**：射击里可选全自动或短点射。待掷不扣弹，整轮结束才减少会话弹匣
- [x] **已落地 · 弹幕多目标**：全自动可再加目标并填写间距。短点射仍只有一组
- [x] **已落地 · 寻找掩体**：跑团行动里可以找掩体。成败都失去下次攻击，生命不变
- [x] **已落地 · 行动种类**：前后端使用同一份行动名。不认识的名字直接拒绝
- [x] **已落地 · 幕间自救**：选一条背景支柱，点「自救」，再点「掷骰」
- [x] **已落地 · 消除恐惧或躁狂**：选中一条，精神分析和理智检定都通过后，这一条消失
- [x] **已落地 · 幕间补全 A**：点「幸运回复」「习惯恐惧消退」或「四月训练」
- [x] **已落地 · 幕间补全 B**：点「经济回顾」
- [x] **已落地 · 幕间补全 C**：点「添加条目」或「标为关键连接」。花费幸运和逐日开销账仍未做
- [x] **已落地 · 幕间补全 D**：点「泛读」「精读」或「学法术」。不施法
- [x] **已落地 · 战斗遭遇深化 A**：近战或射击里选武器、载入对方。完整武器表仍未做
- [x] **已落地 · 战斗遭遇深化 B**：步枪、12 号霰弹、时代筛选、单发故障和装弹。自动装填仍未做
- [x] **已落地 · 战斗遭遇深化 C**：食尸鬼枪械减半、咬住/挣脱、妖鬼和拜亚基
- [x] **已落地 · 战斗遭遇深化 D**：开始这场冲突、下一行动者、轮次与顺序，写入会话并跳过死者
- [x] **已落地 · 全站体验改版 A**：新壳子（顶栏账户入口）和新大厅（英雄区 + 调查记录），玩家界面去掉开发信息。其余页面改版见 B、C。
- [x] **已落地 · 全站体验改版 B**：建卡、剧本、检索三页换新样子与玩家文案。跑团页改版见 C。
- [x] **已落地 · 全站体验改版 C**：跑团页「调查现场」，故事与行动两栏、待掷卡、现场 / 幕间、遭遇板和「更多」。现有五页的体验改版（A、B、C）全部完成。提示词 `docs/阶段-全站体验改版C-跑团-Cursor提示词.md`

---

## 技术栈

| 层 | 现在 | 以后 |
| --- | --- | --- |
| HTTP | FastAPI | 同左 |
| 前端 | Vite + React 18 + TS + React Router + Tailwind + shadcn/ui | 同左 |
| 规则 | d100、检定、建卡、职业技能点、战斗、理智 | 同左 |
| 编排 | LangGraph | 同左 |
| LLM | 叙事和建卡顾问默认都不调用。有密钥且明确打开时，叙事只改写已结算结果，顾问只写中文文案 | OpenAI 兼容 API（默认 DeepSeek）或 Ollama |
| 存储 | 默认本地 JSON。打开 `COC_MYSQL_ENABLED` 且连上后，账号和会话改走 MySQL | 同左 |
| 检索 | 默认关键词。打开 `COC_CHROMA_ENABLED` 且集合可用后走 Chroma，失败退回关键词 | 同左 |


## 前端 UI

界面是 **Vite + React 18 + TypeScript + React Router + Tailwind CSS + shadcn/ui**。暗色克苏鲁色板在 `frontend/src/index.css`。组件在 `frontend/src/components/ui`，页内组合在 `fields.tsx`。提示词见 [`docs/阶段-前端shadcn重建-Cursor提示词.md`](docs/阶段-前端shadcn重建-Cursor提示词.md)。这次重建不改变后端 API 与规则引擎。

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
│   ├── app/api/create.py     # 建卡文案
│   ├── app/create/advise.py  # 不掷骰，不分配技能
│   ├── app/api/auth.py       # 注册、登录、退出
│   ├── app/auth/store.py     # 默认文件账号，密码只存哈希
│   ├── app/db/mysql.py       # 可选 MySQL
│   ├── app/knowledge/search.py
│   ├── app/knowledge/chroma_index.py
│   ├── app/sessions/store.py # 默认 JSON 会话
│   ├── app/api/sessions.py
│   ├── app/scenarios/loader.py
│   ├── scenarios/            # 原创短篇，可提交
│   ├── data/sessions/        # 运行时会话，gitignore
│   ├── data/users/           # 账号与 token，gitignore
│   ├── app/rules/            # dice · creation · skills · occupations · combat · sanity · sanity_tables
│   ├── app/graph/game.py     # LangGraph。检索只在结算后的叙事里
│   ├── scripts/check_skeleton.py
│   ├── scripts/check_rules_core.py
│   ├── scripts/check_occupations.py
│   ├── scripts/check_combat_sanity.py
│   ├── scripts/check_weapons_foes.py
│   ├── scripts/check_foes_c.py
│   ├── scripts/check_encounter_turn.py
│   ├── scripts/check_sanity_tables.py
│   ├── scripts/check_autofire_difficulty.py
│   ├── scripts/check_autofire_barrage.py
│   ├── scripts/check_kp.py
│   ├── scripts/check_kp_knowledge.py
│   ├── scripts/check_knowledge.py
│   ├── scripts/check_sessions.py
│   ├── scripts/check_scenarios.py
│   ├── scripts/check_create_advise.py
│   ├── scripts/check_auth.py
│   ├── scripts/check_mysql_chroma.py
│   ├── scripts/migrate_file_to_mysql.py
│   ├── requirements.txt
│   ├── .env                  # 本地密钥（gitignore）
│   └── run.py                # http://127.0.0.1:8000
└── frontend/
    ├── src/pages/            # Lobby · Create · Game · Rules · Scenarios
    ├── src/components/ui/    # shadcn 组件
    ├── src/components/fields.tsx
    ├── src/index.css         # Tailwind 与暗色变量
    ├── src/create/model.ts   # 临时摘要键 coc-investigator-draft
    ├── src/api/client.ts     # 规则请求与 SSE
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

不配库也能跑。`.env` 可以先留空；默认不连接模型，也不连接 MySQL 或 Chroma。要启用时看 `backend/.env.example` 里的开关，并自行安装 PyMySQL 或 chromadb。已有文件可在开关打开后用 `scripts/migrate_file_to_mysql.py` 导入。本机可以打开 MySQL 和 DeepSeek；仓库默认仍关闭；库名用 `coc_trpg`。本机这个库里原来已有别的表，本项目账号写在 `coc_users`，不改原来的 `users`、角色和旧会话。密钥和数据库密码只留在 gitignore 的 `.env`。

---

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 服务名与 `stage=playable` |
| GET | `/api/health` | 进程正常，并报告规则库目录和条文索引是否就绪。`stage` 是 `playable`，表示主路径可玩，不随本机是否配置数据库或密钥变化 |
| POST | `/api/rules/roll` | 掷 d100。可选 `seed`、`bonus_dice`、`penalty_dice` |
| POST | `/api/rules/check` | 给出技能值和出目，或个位与十位。返回大成功 / 极难 / 困难 / 常规 / 失败 / 大失败 |
| POST | `/api/rules/derive` | 由属性计算生命、魔法、初始理智、伤害加值、体格、移动等 |
| POST | `/api/rules/characteristics` | 按规则书掷一组属性。可选 `seed` |
| POST | `/api/rules/combat/order` | 敏捷顺序。准备开火的枪排序时敏捷 +50 |
| POST | `/api/rules/combat/encounter/start` | 开始遭遇。返回 `round`、`order`、`active_index`。可选直连预览 |
| POST | `/api/rules/combat/encounter/next` | 推进到下一存活行动者；本轮结束时重排并进入下一轮 |
| GET | `/api/rules/weapons` | 武器子集。可选 `era=1920s`、`modern` 或 `postwar`。不认识的时代是空列表。单件路径未知时返回 404 |
| POST | `/api/rules/weapons/reload` | 装满或塞 1 发。不写会话。跑团页用行动 `reload` |
| GET | `/api/rules/foes` | 邪教徒、食尸鬼、深潜者、妖鬼、拜亚基的简表 |
| POST | `/api/rules/foes/spawn` | 按 id 生成一名可战斗的敌人。未知 id 返回 404 |
| POST | `/api/rules/combat/melee` | 反击、闪避或无法防御。缺玩家出目时返回 `pending`。可选奖罚骰和寡不敌众次数；不传时与原来相同 |
| POST | `/api/rules/combat/maneuver` | 战技。体格差距决定惩罚骰。缺出目时暂停。默认不另造伤害。效果含缴械、击倒、抱摔、拖拽、持续劣势、撞落、推出窗外、吸取属性、咬住、挣脱咬住、紧咬吸血。旧名「持续伤害」按持续劣势处理。坠落要同时给高度和材质。吸取可带 POW 对抗，战技出目先于 POW。咬住当回合扣 1D4。挣脱是对抗力量。也可传寡不敌众字段 |
| POST | `/api/rules/combat/shot` | 单发射击。失败不造成伤害。可传奖罚骰、连射累计惩罚和 `half_hidden`。超过 2 枚净惩罚会升难度。传入 `magazine` 时，打出后剩余减 1；不传则不扣弹。可选故障值：攻击骰达到它就停火，这一发仍扣 1 |
| POST | `/api/rules/combat/semiauto` | 一轮半自动，单一目标，1 到 3 发。第 n 发累计惩罚是 n-1。缺任一出目就停在这一发。`magazine` 不够时截断，并返回耗弹和剩余 |
| POST | `/api/rules/combat/autofire` | 一轮全自动或短点射。按技能分组，换目标浪费弹药，命中一半或极难全中。可传故障值和卡壳/哑弹。缺出目时暂停。这条规则接口不写会话弹匣 |
| POST | `/api/rules/combat/seek-cover` | 寻找掩体。缺出目时暂停。成功才让射击者受罚；无论成败都失去下次攻击。不改生命 |
| POST | `/api/rules/combat/first-aid` | 急救。稳定濒死，不因此发动攻击 |
| POST | `/api/rules/sanity` | 理智检定。成功/失败损失写在斜线两侧，例如 `0/1D6` 要拆成 `success` 与 `failure` |
| POST | `/api/rules/sanity/insight` | 智力检定。成功才临时疯狂。默认表Ⅶ，带小时、战斗轮和症状。`symptom_table=viii` 是总结症状，没有战斗轮。`expand_tables=true` 才展开恐惧或躁狂。失败不掷后面的骰 |
| POST | `/api/rules/sanity/phobia` | 表Ⅸ恐惧。出目或指定条目 1–100。100 是双零 |
| POST | `/api/rules/sanity/mania` | 表Ⅹ躁狂。与恐惧相同，返回 `mania_id` 等 |
| POST | `/api/rules/sanity/treatment` | 一个月的私人护理或收容。成功时理智已加 1D3，还要另做理智检定才脱离。96–00 失去 1D6 |
| POST | `/api/rules/development` | 幕间成长。每个已标记技能一次百分骰。高于技能或大于 95 时加 1D10，可以超过 100。本次跨过 90 再加 2D6 理智，不超过 99。缺出目时暂停。不做商店或经济 |
| POST | `/api/rules/self-help` | 幕间自救。缺理智出目时暂停。失败 −1，成功由引擎加 1D6。动用关键连接有 1 枚奖励骰。恐惧、躁狂、创伤和神话不能当支柱 |
| POST | `/api/rules/luck-recover` | 幸运回复。缺出目时暂停。出目大于当前幸运才加 1D10，不超过 99 |
| POST | `/api/rules/habit-fear/record` | 按存在记账。实际损失不超过剩余额度。达上限后再损为 0 |
| POST | `/api/rules/habit-fear/tick` | 幕间把每条已损失减 1，不低于 0。不掷骰 |
| POST | `/api/rules/training` | 四月训练。一次成长检定。改善加 1D10，可以超过 100，不加理智。神话和信用评级拒绝 |
| POST | `/api/rules/background` | 幕间背景编辑。玩家可增改删自己的六种条目，并可设置或清空关键连接。锁定条目和恐惧躁狂拒绝 |
| POST | `/api/rules/tomes/skim` | 泛读神话书。语言检定缺出目时暂停。读懂后加泛读点数，相信者再掷书上的理智损失 |
| POST | `/api/rules/tomes/study` | 精读。没有玩家骰。神话低于书的等级加精读点数，否则加泛读点数。周数逐轮加倍 |
| POST | `/api/rules/tomes/learn-spell` | 学法术。困难智力，缺出目时暂停。默认再掷 2D6 周。学会才记入法术，不扣理智 |
| POST | `/api/rules/tomes/reference` | 已精读后检索。玩家 d100 不高于神话等级才找到。引擎另掷 1D4 小时。不改神话和理智 |
| POST | `/api/rules/economy/derive` | 按表Ⅱ给还没有现金的角色填初值。现金等于表值 |
| POST | `/api/rules/economy/review` | 经济回顾。七种结果由引擎掷骰。现金按结算后的信用评级加入余额。发家和变卖保留已有的其他资产 |
| POST | `/api/rules/development/mark` | 判断这次成功能不能给技能打成长标记。净奖励骰、神话和信用评级都不能标记 |
| GET | `/api/rules/occupations` | 职业公式、信用范围、本职技能名额。可选 `source` |
| POST | `/api/rules/skills` | 提交本职点和兴趣点。投错技能、超过 99、信用不在职业范围内，返回 400 |
| POST | `/api/game/act` | SSE。事件为 `pending_roll`、`roll`、`vitals`、`narration`、`done`。没出目时只有暂停，没有成败叙事，也不检索。结算后的 `narration` 可带最多两条 `refs`。`kind=maneuver` 是战技，可选持续劣势、坠落和吸取参数。`kind=wait` 是跳过本轮，不掷骰。`kind=semiauto` 是手枪连射，`shots` 为 1 到 3。`kind=reload` 是装弹，不掷骰，不改生命。`kind=autofire` 是全自动或短点射，缺某一组出目只暂停，整轮结束后才扣弹匣。带 `session_id` 时，把待掷、生命、理智、战技状态、发作轮和已结算的弹匣写回会话。人物有整数 `magazine` 才扣弹；没有这个字段的旧档不扣。会话里的正整数战斗轮会拒绝近战、射击、半自动、全自动和战技。`opening=true` 只摘当前剧本的开场，不掷骰、不检索。`kind=treatment` 是本月疗程。成功时先暂停，再点掷骰做脱离用的理智检定。上月若被拒绝，这一月只说明没有进展。成功且没有净奖励骰的技能会在会话里留下一个成长标记。`kind=development` 是幕间成长：先列出标记，点「掷骰」后才加 1D10，并擦掉标记。`kind=self_help` 是自救。`kind=psycho_cure` 是消除一条恐惧或躁狂。`kind=seek_cover` 是寻找掩体。`kind=luck_recover` 是幸运回复。`kind=habit_fear` 是习惯恐惧消退。`kind=training` 是四月训练。`kind=economy` 是经济回顾，没有玩家待掷，现金按结算后的信用评级加入余额。`kind=background` 是背景编辑，没有玩家待掷。`kind=tome_skim` 是泛读，`kind=tome_study` 是精读，`kind=learn_spell` 是学法术。精读没有玩家待掷。`kind=encounter_start` 开始遭遇，`kind=encounter_next` 推进下一行动者，无玩家骰，会把 `round` / `order` / `active_index` / `combatants` 写回会话。带 `session_id` 时，神话、理智、最大理智、书的进度和已学法术以角色卡为准。`PUT` 不能改这些。理智检定可以带神话存在名字来截断损失。全自动 `targets` 可带多个目标和 `gap`。不认识的 `kind` 返回 422。保存备注不能改技能点 |
| POST | `/api/auth/register` | 注册本机账号。密码至少 8 位。重名返回 400 |
| POST | `/api/auth/login` | 返回 token。密码不对返回 401 |
| GET | `/api/auth/me` | 带 `Authorization: Bearer`。失效返回 401 |
| POST | `/api/auth/logout` | 作废 token |
| POST | `/api/sessions` | 用建卡结果创建会话。登录后写入主人；不登录则仍是无主会话 |
| GET | `/api/sessions` | 会话列表。登录后只有自己的；未登录只有无主的 |
| GET | `/api/sessions/{id}` | 详情。没有这个 id 时返回 404 |
| PUT | `/api/sessions/{id}` | 改名称、备注和剧本号。剧本号必须在目录中。不能把生命改高 |
| POST | `/api/sessions/{id}/clone` | `{"scope":"full"}` 克隆整场；`{"scope":"investigator"}` 只克隆角色 |
| DELETE | `/api/sessions/{id}` | 成功无内容。再删同一个 id 返回 404 |
| GET | `/api/scenarios` | 原创短篇列表 |
| GET | `/api/scenarios/{id}` | 正文。没有这个 id 时返回 404 |
| GET | `/api/knowledge/search` | 例如 `q=战技` 或 `q=临时疯狂`。可选 `source` 与 `limit`。返回章节、路径和摘录 |
| POST | `/api/knowledge/ask` | 先检索。默认不调用模型。有密钥且 `llm=true` 时，也只能根据摘录归纳 |
| POST | `/api/create/advise` | 建卡文案。默认不调用模型。可以要姓名、背景、属性或派生的解释、点数思路、职业建议、润色和剧本建议。没有密钥时仍给一段模板，并说明没调用模型。职业和剧本只从现有目录里挑。不会返回技能表，也不能代替提交技能点 |
| GET | `/docs` | 自动文档 |

`/api/health` 里，没有密钥时 `llm` 是 `unwired`，写了密钥是 `configured`。`configured` 只表示配置里有密钥，健康检查不会为了显示 ok 去调用模型。`mysql` 和 `chroma` 默认是 `unwired`；MySQL 打开并连上后 `mysql` 为 `ok`。条文检索看 `knowledge.ready`。玩家的攻击、闪避、射击、急救、技能和理智检定都要带上出目，或在 KP 请求里写 `click=true`，才会结算。伤害骰和敌人的攻击骰由服务掷。检索摘录只出现在叙事里，不参与这些结算。规则库打不开时，叙事退回固定句，接口不因此失败。

重伤线是最大生命值的一半，15 点生命从 8 点伤害起算。轻伤打到 0 只昏迷。已重伤再到 0 点才濒死。理智一次损失达到 5 点才进入临时疯狂门槛；智力检定成功才会真正疯狂，失败则压抑记忆。成功后的扣轮和症状也由引擎掷，不会自动跳过战斗轮。

职业技能点加在技能底值上，建卡不超过 99。母语从教育起算，闪避从敏捷的一半起算，信用评级必须落在职业范围内。创建时不能投入克苏鲁神话。记者范围是 9–30；书里哈维举例写了 41，接口会拒绝。

---

## 自检

```powershell
cd backend
.venv\Scripts\python.exe scripts\check_skeleton.py
.venv\Scripts\python.exe scripts\check_rules_core.py
.venv\Scripts\python.exe scripts\check_occupations.py
.venv\Scripts\python.exe scripts\check_combat_sanity.py
.venv\Scripts\python.exe scripts\check_weapons_foes.py
.venv\Scripts\python.exe scripts\check_foes_c.py
.venv\Scripts\python.exe scripts\check_encounter_turn.py
.venv\Scripts\python.exe scripts\check_sanity_tables.py
.venv\Scripts\python.exe scripts\check_autofire_difficulty.py
.venv\Scripts\python.exe scripts\check_autofire_barrage.py
.venv\Scripts\python.exe scripts\check_autofire_game.py
.venv\Scripts\python.exe scripts\check_bonus_penalty.py
.venv\Scripts\python.exe scripts\check_maneuver.py
.venv\Scripts\python.exe scripts\check_kp.py
.venv\Scripts\python.exe scripts\check_kp_knowledge.py
.venv\Scripts\python.exe scripts\check_knowledge.py
.venv\Scripts\python.exe scripts\check_sessions.py
.venv\Scripts\python.exe scripts\check_auth.py
.venv\Scripts\python.exe scripts\check_mysql_chroma.py
.venv\Scripts\python.exe scripts\check_scenarios.py
.venv\Scripts\python.exe scripts\check_create_advise.py
.venv\Scripts\python.exe scripts\check_development.py
.venv\Scripts\python.exe scripts\check_economy.py
.venv\Scripts\python.exe scripts\check_background.py
.venv\Scripts\python.exe scripts\check_mythos_tomes.py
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
- **骨架**：后端健康检查的阶段是 `playable`；健康检查仍返回阶段、规则库和条文索引状态，但大厅不再向玩家展示这些，只在连不上或规则书不齐时给一句白话提示
- **规则最小闭环**：d100、六级技能检定、属性掷骰和派生值
- **战斗与理智**：近战、射击、护甲、重伤/昏迷/濒死、理智损失和临时疯狂门槛
- **职业技能点**：本职公式、兴趣点、信用范围、母语与闪避底值。建卡页提交非法点数时展示 400 原因
- **KP 回合**：`POST /api/game/act`。页面先提交不含出目的行动；出现「掷骰」后才带 `click=true`。叙事只用返回的文字。结算后可展开「参考章节」，里面最多两条短摘录
- **条文检索**：打开「检索」，搜索战技、伤害加值、本职技能或临时疯狂。摘录来自本机章节，不改数值。跑团叙事也会按行动去查同一套章节
- **本地会话**：大厅「调查记录」可新建、加载、复制整场、只复制角色、删除。跑团加载后，结算结果写回生命和理智；保存备注不会加血
- **原创剧本**：大厅选《雾码头的收据》或《末班广播》，写入会话后到跑团读开场。正文可在「剧本」页阅读。不代替检定
- **奖励骰与战技**：跑团里技能、射击和战技可以填奖励骰或惩罚骰。两个战技下拉都有缴械、击倒、抱摔、拖拽、持续劣势、撞落、推出窗外、吸取属性、咬住、挣脱咬住、紧咬吸血。持续劣势只选方向，不自动改下一轮的骰。撞落和推出窗外只有同时给出高度和材质才按坠落表扣血。吸取只扣力量、体质、意志、敏捷或外貌，骰子仍由引擎掷。咬住当回合扣 1D4，挣脱要对抗力量。生效后的状态会留在会话里，重新打开还能看见
- **连射、寡不敌众、掩体、表Ⅶ**：净惩罚超过两枚就升难度。寡不敌众只给后续近战一枚奖励骰。寻找掩体和半遮掩已接到规则接口。临时疯狂成功后会给出战斗轮和症状名。战斗轮是正整数时，近战、射击和战技不能提交；选「跳过本轮」才减 1。表Ⅷ没有战斗轮，不会误拦。默认不展开恐惧和躁狂
- **表ⅧⅨⅩ**：独处时可以用总结症状。恐惧和躁狂各有 100 条，出目几就是第几条。这些结果不会自动扣生命或删物品。跑团里展开后的条目会留在会话里
- **恐惧与躁狂惩罚**：勾上「面对恐惧源」或「面对躁狂诱因」后，技能、近战、射击和战技会多 1 枚惩罚骰。正在战斗或逃跑、或已经沉浸，就不加对应的那一种。两种一起也只加 1 枚。理智检定不加。页面会写明这枚骰来自症状
- **半自动连射与弹匣**：射击里可以改成「手枪连射 / 半自动」，一次选 1 到 3 发。第 2 发多 1 枚惩罚骰，第 3 发再多 1 枚；还要再罚时由服务端升难度。每一发单独点「掷骰」。会话上如果有弹匣数字，整轮打完才减少，不够的发数不会打出去。页面会显示剩余。没有弹匣数字的旧会话不扣弹
- **不定性疯狂疗程**：一日内理智掉到当日起始值的五分之一，会话会标成潜在疯狂。勾上之后可以选私人护理或收容机构，点「进行本月疗程」。成功会先加一点理智，再等你点「掷骰」决定是否脱离。掷出 96–00 会掉理智，并且下个月没有进展。治好了也不会自动删掉恐惧或躁狂
- **幕间成长**：原来的「战利品」就是这项，不是捡东西或买东西。技能检定要填技能名。成功且没有奖励骰时，页面会出现这个技能的成长标记。点「幕间成长」，再点「掷骰」。出目高于技能，或大于 95，才会加 1D10。从 90 以下涨到 90 以上时，理智再加 2D6，不超过 99。做完标记会清空。克苏鲁神话和信用评级不会标记
- **幸运回复、习惯恐惧和四月训练**：成长标记下面有三个按钮。幸运回复先暂停，再点「掷骰」；出目高于当前幸运才加。理智检定可以填神话存在和上限，记录里会看到已损失和上限；点「习惯恐惧消退」后每条减 1。四月训练填技能名和当前值，点按钮后再掷。成功只加技能，不加理智。保存备注不能改幸运、技能或这本账
- **经济回顾**：同一块里点「经济回顾」。先选结果，默认是 1920 年代的「生活如常」。服务端直接结算，不会再出现「掷骰」。现金是加上表里的数额。变卖后其他资产留在卖剩下的数字上。保存备注不能改信用评级、现金或其他资产。这里不记每天花了多少钱
- **背景编辑**：填一条正文，点「添加条目」。点中那一条，再点「标为关键连接」。自救可以改从这条背景填支柱。保存备注不能改关键连接，也不能删掉锁定条目或恐惧躁狂
- **全自动弹幕**：跑团的射击方式里可以选全自动或短点射。全自动可以加到三个目标，每行填发数和与上一目标的间距；间距只浪费弹药。短点射只有一组，不能加第二个目标。每一组单独点「掷骰」。有弹匣时，整轮打完才减少；还停在待掷时不会扣。故障值填 0 表示这支枪不故障。规则接口 `POST /api/rules/combat/autofire` 仍然只返回结果，不写会话
- **寻找掩体**：行动里选「寻找掩体」，填写每轮攻击次数，再点「掷骰」。成功时下一次射击可以勾半遮掩。失败同样失去这次攻击机会。生命不变
- **自救**：在成长标记下面填一条背景支柱，点「自救」，再点「掷骰」。失败失去 1 点理智。成功由服务端加 1D6。勾上关键连接后，成功可以脱离潜在疯狂，失败则失去这条连接
- **消除恐惧或躁狂**：列表里选一条，点「本月尝试消除」。先点精神分析，通过后再点理智检定。两次都通过，这一条才消失，理智不会因此增加。这和「进行本月疗程」不是同一次操作
- **界面**：Vite + React + Tailwind + shadcn 的暗色克苏鲁界面。大厅、建卡、跑团、检索、剧本共用同一套组件。这次只改页面，不改 API。登录入口在顶栏右侧。不配库时账号仍在本地文件
- **可选数据库**：MySQL 保存账号和会话，Chroma 保存规则摘录。两个开关默认关着。关着或连不上时，掷骰、登录和检索都还在。本机可以打开 MySQL 和 DeepSeek；仓库默认仍关闭；库名用 `coc_trpg`。本机这个库里原来已有别的表，本项目账号写在 `coc_users`，不改原来的 `users`、角色和旧会话。
- **本机账号**：默认用户名和密码写在本地文件里，密码不是明文。打开 MySQL 后账号进 `coc_users`。退出后 token 作废。别人不能打开你的会话。建卡和检索不用先登录
- **建卡顾问**：建卡页的「启用建卡顾问（大模型）」默认不勾。勾上之后可以要姓名或一段说明，再决定要不要填进姓名和简介。属性、派生和技能数字仍只来自规则接口

## 设计原则

- 骰点、伤害、理智损失、临时疯狂的小时、扣轮、症状编号，以及恐惧和躁狂的条目，只由规则引擎产生。玩家检定要先有出目，再判成败。建卡顾问只写中文，不能掷骰，也不能替你提交技能点。
- 检索只展示本机章节摘录。模型不能靠检索编出新的规则数字。跑团里的摘录同样不能改出目、伤害或理智。
- 会话只保存状态。把已有角色的生命或属性改高会被拒绝。剧本只提供叙事和场景，不在这里结算。战技成功默认不另造伤害；只有调用方给出坠落高度和材质时才扣生命。生效后的战技状态和吸取结果由回合写回，保存按钮改不了。登录只决定谁能看见哪份会话，不参与掷骰。MySQL 和 Chroma 同样不能产生出目或伤害。
- 急救可以稳住濒死，不会因此打回去。
- 旧代码已不在工作区。按规则书章节重写，不要把旧实现整段搬回来。
- 完成开发任务后必须同时改 `README.md` 与 `AGENT.md`。
- 用户说「提交」通常指 commit；「上传 / 推送」才 push。
