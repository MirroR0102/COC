"""把私有 PDF（正版电子书 / 官方免费材料）提取成 Markdown，供 import_rules.py 入库。

    .venv\\Scripts\\python.exe scripts\\extract_pdf.py knowledge/private/quickstart.pdf

- 依赖 PyMuPDF（pip install pymupdf）；
- 输出 knowledge/private/<同名>.md（该目录已 gitignore，仅本地使用）；
- 扫描版 PDF（无文本层）需要 OCR，本脚本会提示。
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: extract_pdf.py <pdf路径> [输出.md]")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.is_absolute():
        src = BASE_DIR / src
    if not src.is_file():
        print(f"[FAIL] 找不到文件：{src}")
        sys.exit(1)

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".md")
    if not out.is_absolute():
        out = BASE_DIR / out

    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("[FAIL] 未安装 PyMuPDF：.venv\\Scripts\\python.exe -m pip install pymupdf")
        sys.exit(1)

    doc = fitz.open(src)
    pages: list[str] = []
    empty_pages = 0
    for index, page in enumerate(doc, start=1):
        text = (page.get_text("text") or "").strip()
        if text:
            pages.append(f"## Page {index}\n\n{text}")
        else:
            empty_pages += 1

    if not pages:
        print("[FAIL] 没有提取到任何文本——这可能是扫描版 PDF，需要 OCR（可以告诉我，我来补）")
        sys.exit(1)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n\n".join(pages), encoding="utf-8")
    print(f"[OK] {src.name} → {out.relative_to(BASE_DIR)}（{len(pages)} 页有文本，{empty_pages} 页为空）")
    print("下一步：.venv\\Scripts\\python.exe scripts\\import_rules.py")


if __name__ == "__main__":
    main()
