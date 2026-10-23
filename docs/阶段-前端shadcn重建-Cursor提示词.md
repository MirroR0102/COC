# Cursor 提示词：阶段 · 前端 shadcn/ui 重建（Vite）

把本文件**整份**粘贴进 Cursor 新对话（已打开 `COC` 仓库）。按 **A → B → C → D** 顺序做；每步可 `npm run build` 验证。本批只改前端与 `.cursor/rules` / 文档，**禁止改后端规则引擎与 LangGraph**。

对照共享约定：shadcn/ui + Tailwind；有 Figma 用 Figma MCP，无稿按 rules；可用 shadcn MCP 按需 `add` 组件。

---

## 0. 现状（禁止臆造 / 另起炉灶）

### 0.1 栈

- 路径：`frontend/`（**Vite + React 18 + TS + react-router-dom v6**，**不是 Next**）
- 依赖：目前仅 `react` / `react-dom` / `react-router-dom`；**无** Tailwind、**无** shadcn
- 样式：自研 `frontend/src/styles/theme.css` + 自研 `frontend/src/components/ui.tsx`（`Button`/`Banner`/`Spinner`/表单控件等）
- 入口：`main.tsx` → `BrowserRouter` → `App.tsx`
- API 客户端：`frontend/src/api/client.ts`（Bearer、会话、建卡、SSE `act` 等）——**本批保持接口路径与 payload 语义不变**

### 0.2 路由与页面（必须保留路由，可换实现）

| 路由 | 文件 | 职责 |
| --- | --- | --- |
| `/` | `pages/Lobby.tsx` | 大厅、登录/注册、会话列表 |
| `/create` | `pages/Create.tsx` | 建卡向导 |
| `/scenarios`、`/scenarios/:id` | `pages/Scenarios.tsx` | 剧本列表/详情 |
| `/rules` | `pages/Rules.tsx` | 规则检索 |
| `/game` | `pages/Game.tsx` | 跑团工作台（掷骰、战技、半自动、疯狂/症状开关等） |

导航在 `App.tsx` 顶栏：大厅 / 建卡 / 剧本 / 检索 / 跑团。品牌文案「旧日低语」可保留。

### 0.3 硬约束（前端也必须遵守）

- 骰点与数值结算只在后端 `rules/*`；前端**禁止** `Math.random` 作出目
- 玩家骰：出现 `pending_roll` 后由用户点击再带 `click=true` 提交
- 不提交 `backend/.env`；本批不要改后端 API 契约

---


---

## 0.5 视觉与气质（本批必须遵守）

目标：少 demo 感、少「AI 随便生成」感，做成**克苏鲁气质的产品界面**。

1. **色调**：深色为主（冷灰 / 墨绿 / 暗赭点缀即可）；高对比用在正文与主操作，不要彩虹色、霓虹、花哨渐变。
2. **形态**：克制圆角与阴影（偏扁平、轻描边）；信息层级清楚（标题 / 正文 / 辅助）；卡片不要无意义堆叠。
3. **文案**：克制、短句；少营销腔和空洞形容词。
4. **动画**：允许淡入淡出、短过渡；只用于关键交互或叙事段落出现，**不要处处动**、不要弹跳炫技。
5. **背景图**：可用（建议 `frontend/public/assets/` + Tailwind `bg-*`）；必须加遮罩/渐变保证文字可读；注意素材版权与体积（优先小图或 CSS 氛围，勿塞超大无压缩图）。
6. shadcn 主题变量按上述气质定制（zinc/slate 深色 + 少量 accent），不要用默认「亮色 SaaS 蓝」交差。


## 1. 目标

### A. 初始化 Tailwind + shadcn/ui（Vite）

1. 在 `frontend/` 按官方 Vite 路径初始化 Tailwind v4 或项目当前 shadcn 默认推荐版本（与 `shadcn@latest` 文档一致）。
2. `npx shadcn@latest init`（client/路径指向本 Vite 项目），生成 `components.json`、`src/components/ui/*`、CSS 变量主题。
3. 按需 `shadcn add`：至少覆盖本站会用到的 `button`、`input`、`label`、`card`、`tabs`、`select`、`checkbox`、`switch`、`textarea`、`badge`、`alert`、`dialog`/`sheet`、`scroll-area`、`separator`、`dropdown-menu`（缺什么再加，禁止手写平行组件库）。
4. `main.tsx` 改为导入 shadcn/Tailwind 全局样式；旧 `theme.css` 中与 shadcn 冲突的全局类逐步淘汰（可暂留兼容一层，但新页面不得依赖旧 `.btn` 体系作为主路径）。

### B. `.cursor/rules` 前端约定

新增（或扩充）例如 `.cursor/rules/frontend-ui.mdc`（alwaysApply 或对 `frontend/**` globs），写明：

1. 只用 shadcn/ui 与 `src/components/ui`；禁止再造 Button/Input 体系或引入其它 UI 库（MUI/Antd 等）。
2. 间距 / 色板 / 字号走 CSS 变量与 Tailwind scale（`p-4`、`gap-2`、`text-sm` 等）；禁止随意魔法数字像素堆砌（确需例外写注释）。
3. 表单：Label + Input/Select/Checkbox/Switch；表格/列表用 Card 或约定 Table。
4. 有 Figma：先读选中 frame 再映射 shadcn；**本项目当前无稿时按本 rules 用 shadcn 做页**。
5. 用 Cursor 内置浏览器边改边看 `http://127.0.0.1:5173`。
6. rules 中写入「0.5 视觉与气质」全文要点（深色、克制圆角阴影、克制动画、背景遮罩、禁彩虹花哨渐变）。

保留现有 `.cursor/rules/agent.mdc`（AGENT 硬约束）；不要删掉项目级硬约束。

### C. 用 shadcn 重建主要页面

在**不改变 API 调用**的前提下，重做 UI（可拆子组件到 `src/components/`）：

1. **App 壳**：顶栏导航用 shadcn 风格（如边框底栏 + 清晰 Nav 状态）；登录态展示保留。
2. **Lobby**：登录/注册、会话列表、进入跑团/建卡入口。
3. **Create**：分步建卡（属性/职业/技能/确认）；顾问开关若已有则保留。
4. **Scenarios**：列表 + 详情。
5. **Rules**：检索表单与结果列表。
6. **Game**：工作台信息架构整理——行动 kind、待掷骰按钮、战技/半自动/症状与弹药等现有能力**功能不删**；用 Card/Tabs/ScrollArea 降低一屏堆砌感。

自研 `components/ui.tsx`：迁移完成后删除或变为对 shadcn 的薄封装（优先删除重复）。

### D. 文档

更新 `AGENT.md` / `README.md`：前端现为 Vite + React + **Tailwind + shadcn/ui**；指向本提示词；说明 UI 重建不改 API。

---

## 2. 文件清单（预计）

| 路径 | 改动 |
| --- | --- |
| `frontend/package.json` 等 | Tailwind、shadcn 依赖 |
| `frontend/components.json`、`src/components/ui/*` | shadcn 初始化 |
| `frontend/src/styles/*`、`index`/全局 css | Tailwind 入口 |
| `frontend/src/pages/*.tsx`、`App.tsx` | 页面重建 |
| `frontend/src/components/ui.tsx` | 淘汰或薄封装 |
| `.cursor/rules/frontend-ui.mdc` | 新增约定 |
| `AGENT.md` / `README.md` | 同步 |

`frontend/src/api/client.ts`、`create/model.ts`：**尽量只读**；仅为类型/导入路径微调时可改，禁止改后端 URL 语义。

---

## 3. 明确不做

- 改 `backend/app/rules/*`、`graph/game.py`、会话/MySQL/LLM 行为
- 换 Next.js、换路由库、引入第二套 UI 库
- 删除跑团已接能力（战技八效果、bout 跳过、症状惩罚、半自动与弹匣等）
- 提交 `.env`、`git push`（除非用户另说）
- 为 Agent 安装无关美化扩展

---

## 4. 验收标准

0. [ ] 深色克制、无彩虹花哨渐变；动画克制；若有背景图则有遮罩且可读。

1. [ ] `frontend` 下 shadcn + Tailwind 可构建：`npm run build` 通过。
2. [ ] 开发服打开后，五大路由可进；顶栏导航可用。
3. [ ] 登录/会话列表、建卡关键步骤、剧本、检索、跑团点骰（pending → 点击）仍打到原 API，无 404/契约破坏。
4. [ ] 视觉统一为 shadcn 主题；无大面积旧 `.btn` 拼盘（允许极短过渡）。
5. [ ] `.cursor/rules` 含 shadcn/间距约定；AGENT/README 已写明新前端栈。

---

## 5. 环境

- 前端：`cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
- 后端：既有 `127.0.0.1:8000`（本批不强制改）
- LLM/UI 与出目无关；不要把本地 Ollama 当本批验收条件

做完后简短汇报：初始化方式、新增组件列表、改动页面、build 结果、已知视觉债。
