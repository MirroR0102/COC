# 规则知识库

本目录的 Markdown（以及 `private/` 下的私有摘录）经 `scripts/import_rules.py`
写入 Chroma `rulebook` collection，供：

- 建卡智能体（`app.agents.creation`）
- KP 叙事（`app.graph.game` → `app.rules.rulebook`）
- 规则问答

## 接入官方规则书（推荐流程）

1. 将正版 PDF 放到 `knowledge/private/`（该目录已 gitignore，勿提交）
2. 抽取文本：

```powershell
.venv\Scripts\python.exe scripts\extract_pdf.py path\to\coc7.pdf
```

3. 导入向量库：

```powershell
.venv\Scripts\python.exe scripts\import_rules.py
```

4. 自检：

```powershell
curl http://127.0.0.1:8000/api/rulebook/status
# 或大厅状态点「规则书」变绿
```

导入后**无需改代码**：建卡与跑团会自动检索条文并注入 prompt。
数值判定仍由 `app.rules.*` 引擎负责，LLM 不得编造骰点。
