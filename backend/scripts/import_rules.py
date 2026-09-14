"""导入规则知识库：knowledge/*.md → Chroma `rulebook` collection。

    .venv\\Scripts\\python.exe scripts\\import_rules.py

- 扫 knowledge/ 下的 md（可选 knowledge/private/ 私有目录，不提交 git）
- 按一/二级标题分节，节内再切块（≤ 500 字）
- 幂等：同一文件重新导入会先清掉该文件的旧分块

私有资料（正版电子书摘录等）请放 backend/knowledge/private/，只在本机导库，勿提交。
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from import_scenarios import chunk_text, split_sections  # noqa: E402  复用切块器

from app.vectorstore.store import delete_by_metadata, replace_documents  # noqa: E402

KNOWLEDGE_DIR = BASE_DIR / "knowledge"
PRIVATE_DIR = KNOWLEDGE_DIR / "private"
COLLECTION = "rulebook"


def iter_files() -> list[Path]:
    files = sorted(KNOWLEDGE_DIR.glob("*.md"))
    files += sorted(PRIVATE_DIR.rglob("*.md")) if PRIVATE_DIR.exists() else []
    return [f for f in files if f.is_file()]


def import_file(path: Path) -> int:
    raw = path.read_text(encoding="utf-8")
    source = path.name if path.parent == KNOWLEDGE_DIR else f"private/{path.name}"

    delete_by_metadata(COLLECTION, {"source": source})

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict] = []
    for section, content in split_sections(raw).items():
        for piece in chunk_text(content):
            idx = len(ids)
            ids.append(f"{source}#{idx}")
            docs.append(f"【{section}】\n{piece}")
            metas.append({"source": source, "section": section, "index": idx})

    if ids:
        replace_documents(COLLECTION, ids=ids, documents=docs, metadatas=metas)
    return len(ids)


def main() -> None:
    files = iter_files()
    if not files:
        print("no knowledge markdown found in", KNOWLEDGE_DIR)
        return
    total = 0
    for path in files:
        n = import_file(path)
        total += n
        print(f"[OK] {path.name:24s} 分块 {n}")
    print(f"\n导入完成：{len(files)} 个文件，共 {total} 个分块写入 Chroma「{COLLECTION}」")


if __name__ == "__main__":
    main()
