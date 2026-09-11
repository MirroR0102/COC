"""导入预置剧本：解析 scenarios/*.md → MySQL 元数据 + Chroma 分块。

    .venv\\Scripts\\python.exe scripts\\import_scenarios.py

剧本格式（Markdown）：
    --- front-matter：id / title / author / era / players / duration / difficulty / tags
    # 玩家简介        → 详情页展示（无剧透）
    ## 开场引子       → 新建存档时作为 KP 的第一段话
    # KP 专属资料     → 只切块进 Chroma，不下发前端

幂等：重复执行会覆盖同 id 的剧本与其 Chroma 分块。
"""
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import yaml  # noqa: E402
from sqlalchemy import select  # noqa: E402

import app.models  # noqa: E402,F401  确保模型注册
from app.db.session import get_session  # noqa: E402
from app.models import Scenario  # noqa: E402
from app.vectorstore.store import delete_by_metadata, replace_documents  # noqa: E402

SCENARIO_DIR = BASE_DIR / "scenarios"
FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
HEADING = re.compile(r"^#{1,2}\s+(.+?)\s*$")  # 一级、二级标题都算分节
KEEPER_MARK = "# KP 专属资料"
CHUNK_LIMIT = 500


def split_sections(text: str) -> dict[str, str]:
    """按一/二级标题切分，返回 {标题: 内容}。"""
    sections: dict[str, str] = {}
    current = ""
    buf: list[str] = []
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            if current:
                sections[current] = "\n".join(buf).strip()
            current = match.group(1).strip()
            buf = []
        else:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return {k: v for k, v in sections.items() if v}


def chunk_text(text: str, limit: int = CHUNK_LIMIT) -> list[str]:
    """按段落聚合成不超过 limit 字的分块。"""
    chunks: list[str] = []
    buf: list[str] = []
    size = 0
    for para in (p.strip() for p in text.split("\n\n")):
        if not para:
            continue
        if size + len(para) > limit and buf:
            chunks.append("\n\n".join(buf))
            buf, size = [], 0
        buf.append(para)
        size += len(para)
    if buf:
        chunks.append("\n\n".join(buf))
    return chunks


def import_file(db, path: Path) -> tuple[str, str, int]:
    raw = path.read_text(encoding="utf-8")
    match = FRONT_MATTER.match(raw)
    meta: dict = {}
    body = raw
    if match:
        meta = yaml.safe_load(match.group(1)) or {}
        body = raw[match.end() :]

    player_part, _, keeper_part = body.partition(KEEPER_MARK)

    summary = ""
    intro = ""
    for title, content in split_sections(player_part).items():
        if "简介" in title:
            summary = content
        elif "引子" in title or "开场" in title:
            intro = content

    sid = str(meta.get("id") or path.stem)

    # 1) Chroma：先清掉该剧本的旧分块，再写新分块
    delete_by_metadata("scenario", {"scenario_id": sid})
    chunks: list[str] = []
    for title, content in split_sections(keeper_part).items():
        for piece in chunk_text(content):
            chunks.append(f"【{title}】\n{piece}")
    if chunks:
        replace_documents(
            "scenario",
            ids=[f"{sid}#{i}" for i in range(len(chunks))],
            documents=chunks,
            metadatas=[
                {"scenario_id": sid, "title": str(meta.get("title", sid)), "index": i}
                for i in range(len(chunks))
            ],
        )

    # 2) MySQL：upsert 元数据
    row = db.scalar(select(Scenario).where(Scenario.id == sid))
    if row is None:
        row = Scenario(id=sid)
        db.add(row)
    row.title = str(meta.get("title", sid))
    row.author = str(meta.get("author", ""))
    row.era = str(meta.get("era", ""))
    row.summary = summary or str(meta.get("summary", ""))
    row.intro = intro or str(meta.get("intro", ""))
    row.players = str(meta.get("players", "1 人"))
    row.duration = str(meta.get("duration", ""))
    row.difficulty = str(meta.get("difficulty", ""))
    row.tags = list(meta.get("tags") or [])
    row.chunks = len(chunks)
    row.source_file = path.name
    db.commit()

    return sid, row.title, len(chunks)


def main() -> None:
    files = sorted(SCENARIO_DIR.glob("*.md"))
    if not files:
        print("no scenario markdown found in", SCENARIO_DIR)
        return

    db = get_session()
    total = 0
    for path in files:
        sid, title, chunks = import_file(db, path)
        total += chunks
        print(f"[OK] {sid:18s} {title:12s} 分块 {chunks}")
    db.close()
    print(f"\n导入完成：{len(files)} 个剧本，共 {total} 个分块写入 Chroma")


if __name__ == "__main__":
    main()
