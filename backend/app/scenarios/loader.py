"""读取 backend/scenarios 下的原创短篇。不掷骰，也不改生命或理智。"""
from __future__ import annotations

import re
from pathlib import Path

from app.config import BACKEND_DIR

_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_HEADING = re.compile(r"(?m)^##\s+(.+?)\s*$")


class ScenarioNotFound(LookupError):
    pass


def scenarios_dir() -> Path:
    return BACKEND_DIR / "scenarios"


def list_scenarios() -> list[dict]:
    folder = scenarios_dir()
    if not folder.is_dir():
        return []
    rows = []
    for path in sorted(folder.glob("*.md")):
        if not _ID.fullmatch(path.stem):
            continue
        try:
            document = _read(path)
        except (OSError, UnicodeError, ValueError):
            continue
        rows.append(_summary(document))
    return rows


def get_scenario(scenario_id: str) -> dict:
    path = _path(scenario_id)
    if path is None or not path.is_file():
        raise ScenarioNotFound(str(scenario_id))
    try:
        document = _read(path)
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError("剧本无法读取") from exc
    if document["id"] != path.stem:
        raise ScenarioNotFound(scenario_id)
    return document


def require_scenario(scenario_id: str | None) -> None:
    """空剧本号可以。写了一个目录里没有的 id，就拒绝。"""
    if scenario_id is None:
        return
    try:
        get_scenario(scenario_id)
    except ScenarioNotFound as exc:
        raise ValueError("剧本不存在") from exc


def opening_text(scenario_id: str) -> str:
    """开场摘录。这是剧本正文，不是检定结果。"""
    document = get_scenario(scenario_id)
    opening = _section(document["body"], "开场") or document["blurb"]
    opening = opening.strip()
    if len(opening) > 700:
        opening = opening[:700].rstrip() + "…"
    return f"《{document['title']}》\n{opening}"


def _summary(document: dict) -> dict:
    return {
        "id": document["id"],
        "title": document["title"],
        "era": document["era"],
        "blurb": document["blurb"],
        "tags": list(document["tags"]),
    }


def _path(scenario_id: str) -> Path | None:
    if not isinstance(scenario_id, str) or not _ID.fullmatch(scenario_id):
        return None
    return scenarios_dir() / f"{scenario_id}.md"


def _read(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta, body = _front_matter(text)
    scenario_id = str(meta.get("id") or "").strip()
    title = str(meta.get("title") or "").strip()
    if not _ID.fullmatch(scenario_id) or not title:
        raise ValueError("剧本缺少 id 或标题")
    tags = meta.get("tags")
    if not isinstance(tags, list) or not all(isinstance(item, str) and item.strip() for item in tags):
        raise ValueError("剧本标签无法读取")
    return {
        "id": scenario_id,
        "title": title,
        "era": str(meta.get("era") or "").strip(),
        "blurb": str(meta.get("blurb") or "").strip(),
        "tags": [item.strip() for item in tags],
        "body": body.strip(),
    }


def _front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise ValueError("剧本缺少开头信息")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("剧本缺少开头信息")
    meta: dict = {}
    listing: str | None = None
    for raw in text[3:end].splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("  - ") and listing:
            meta[listing].append(line[4:].strip().strip('"'))
            continue
        if ":" not in line:
            raise ValueError("剧本开头无法读取")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip('"')
        if value == "":
            meta[key] = []
            listing = key
        else:
            meta[key] = value
            listing = None
    return meta, text[end + 4 :].lstrip()


def _section(body: str, name: str) -> str:
    matches = list(_HEADING.finditer(body))
    for index, match in enumerate(matches):
        if match.group(1).strip() != name:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        return body[start:end].strip()
    return ""
