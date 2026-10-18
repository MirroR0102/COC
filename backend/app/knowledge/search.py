"""从资料/rulebook-kb 的 Markdown 里找条文。

默认按关键词。只有 Chroma 开关打开并且集合可用时才走向量，失败则退回关键词。
不产生出目、伤害或理智损失。目录缺失时返回空结果，不抛给进程。
"""
from __future__ import annotations

import re
from pathlib import Path

from app.config import RULEBOOK_KB

_HEADING = re.compile(r"(?m)^(#{1,3}[ \t]+\S.*|\d+\.\d+[ \t　]+\S.*)$")
_TOKEN = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]+")
_PAGE = re.compile(r"=====\s*PAGE\s*\d+\s*=====")
_SPACE = re.compile(r"\s+")
_WINDOW = 720
_STEP = 640

_cache_key: tuple | None = None
_cache_chunks: list[dict] = []
_cache_info: dict = {"ready": False, "files": 0, "error": "尚未索引"}


def index_status(root: Path | None = None) -> dict:
    base = root or RULEBOOK_KB
    chunks, info = _index(base)
    payload = {
        "ready": info["ready"],
        "files": info["files"],
        "chunks": len(chunks),
        "error": info["error"],
        "backend": "keyword",
    }
    if root is None or base == RULEBOOK_KB:
        from app.knowledge.chroma_index import apply_status

        payload = apply_status(payload, chunks)
    return payload


def search_knowledge(
    query: str,
    *,
    limit: int = 5,
    source: str = "all",
    root: Path | None = None,
) -> dict:
    if source not in {"keeper", "investigator", "all"}:
        raise ValueError("source 只能是 keeper、investigator 或 all")
    limit = max(1, min(int(limit), 20))
    base = root or RULEBOOK_KB
    chunks, info = _index(base)
    text = (query or "").strip()
    payload = {
        "ready": info["ready"],
        "error": info["error"],
        "query": text,
        "files": info["files"],
        "backend": "keyword",
        "results": [],
    }
    if not text or not info["ready"]:
        return payload
    if base == RULEBOOK_KB:
        from app.knowledge.chroma_index import try_search

        found = try_search(text, limit=limit, source=source, root=base)
        if found is not None:
            return found
    ranked: list[tuple[float, dict]] = []
    best: dict[str, tuple[float, dict]] = {}
    for chunk in chunks:
        if source != "all" and chunk["source"] != source:
            continue
        score = _score(text, chunk)
        if score <= 0:
            continue
        previous = best.get(chunk["path"])
        if previous is None or score > previous[0]:
            best[chunk["path"]] = (score, chunk)
    ranked = sorted(best.values(), key=lambda item: (-item[0], item[1]["path"]))
    hits = []
    for score, chunk in ranked[:limit]:
        hits.append(
            {
                "path": chunk["path"],
                "source": chunk["source"],
                "chapter": chunk["chapter"],
                "title": chunk["title"],
                "heading": chunk["heading"],
                "score": round(score, 2),
                "excerpt": _excerpt(chunk["text"], text),
            }
        )
    payload["results"] = hits
    return payload


def template_answer(query: str, hits: list[dict]) -> str:
    if not hits:
        return "没有找到对应条文。检索只提供摘录，不参与骰点或数值结算。"
    names: list[str] = []
    for hit in hits:
        label = hit.get("heading") or hit.get("title") or hit.get("path") or ""
        if label and label not in names:
            names.append(str(label))
        if len(names) == 3:
            break
    joined = "、".join(names)
    return f"按「{query}」检索到 {len(hits)} 条摘录，较接近的是{joined}。未调用模型。请以摘录原文为准，这些文字不改写生命、理智或技能点。"


def _index(root: Path) -> tuple[list[dict], dict]:
    global _cache_key, _cache_chunks, _cache_info
    key = _signature(root)
    if key == _cache_key:
        return _cache_chunks, _cache_info
    chunks, info = _build(root)
    _cache_key = key
    _cache_chunks = chunks
    _cache_info = info
    return chunks, info


def _signature(root: Path) -> tuple:
    if not root.is_dir():
        return ("missing", str(root))
    files = sorted(path for path in root.rglob("*.md") if path.is_file())
    try:
        stamps = tuple((str(path), path.stat().st_mtime_ns) for path in files)
    except OSError:
        stamps = tuple(str(path) for path in files)
    return ("ready", str(root), stamps)


def _build(root: Path) -> tuple[list[dict], dict]:
    if not root.is_dir():
        return [], {"ready": False, "files": 0, "error": "规则库目录不存在或不可读"}
    chunks: list[dict] = []
    files = 0
    try:
        paths = sorted(path for path in root.rglob("*.md") if path.is_file())
    except OSError:
        return [], {"ready": False, "files": 0, "error": "规则库目录不可读"}
    for path in paths:
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        files += 1
        chunks.extend(_chunks_for(root, path, raw))
    if files == 0:
        return [], {"ready": False, "files": 0, "error": "规则库里没有可检索的章节文件"}
    return chunks, {"ready": True, "files": files, "error": ""}


def _chunks_for(root: Path, path: Path, raw: str) -> list[dict]:
    meta, body = _front_matter(raw)
    source = _source_name(path)
    chapter = str(meta.get("chapter") or "")
    title = str(meta.get("title") or path.stem)
    relative = _relative(root, path)
    weight = 0.25 if source == "meta" else 1.0
    made: list[dict] = []
    for heading, text in _sections(body):
        clean = text.strip()
        if len(clean) < 20:
            continue
        for piece in _windows(clean):
            made.append(
                {
                    "path": relative,
                    "source": source,
                    "chapter": chapter,
                    "title": title,
                    "heading": heading,
                    "text": piece,
                    "weight": weight,
                }
            )
    return made


def _front_matter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw
    end = raw.find("\n---", 3)
    if end < 0:
        return {}, raw
    meta: dict[str, str] = {}
    for line in raw[3:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta, raw[end + 4 :].lstrip("\n")


def _source_name(path: Path) -> str:
    parts = {part.lower() for part in path.parts}
    if "keeper" in parts:
        return "keeper"
    if "investigator" in parts:
        return "investigator"
    return "meta"


def _relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve().parent.parent).as_posix()
    except ValueError:
        return path.name


def _sections(body: str) -> list[tuple[str, str]]:
    matches = list(_HEADING.finditer(body))
    if not matches:
        return [("正文", body)]
    sections: list[tuple[str, str]] = []
    if matches[0].start() > 40:
        sections.append(("章首", body[: matches[0].start()]))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        heading = _SPACE.sub(" ", match.group().strip())
        sections.append((heading[:80], body[match.start() : end]))
    return sections


def _windows(text: str) -> list[str]:
    if len(text) <= _WINDOW:
        return [text]
    pieces = []
    for start in range(0, len(text), _STEP):
        piece = text[start : start + _WINDOW].strip()
        if len(piece) >= 40:
            pieces.append(piece)
        if start + _WINDOW >= len(text):
            break
    return pieces or [text[:_WINDOW]]


def _terms(query: str) -> list[str]:
    found = _TOKEN.findall(query)
    terms: list[str] = []

    def add(item: str) -> None:
        if item and item not in terms:
            terms.append(item)

    add(query.strip())
    for piece in found:
        add(piece)
        if len(piece) < 4:
            continue
        cuts = {2, len(piece) // 2, len(piece) - 2}
        for cut in cuts:
            if 2 <= cut <= len(piece) - 2:
                add(piece[:cut])
                add(piece[cut:])
    return terms


def _score(query: str, chunk: dict) -> float:
    text = chunk["text"]
    title = f"{chunk['title']} {chunk['heading']}"
    compact = "".join(_TOKEN.findall(query))
    score = 0.0
    if compact and compact in title:
        score += 24
    phrase_hits = text.count(compact) if compact else 0
    if phrase_hits:
        score += 16 + min(phrase_hits, 3) * 3
    pieces = [piece for piece in _TOKEN.findall(query) if len(piece) >= 4]
    longest = max(pieces, key=len) if pieces else ""
    if longest:
        best = 0.0
        for cut in range(2, len(longest) - 1):
            left, right = longest[:cut], longest[cut:]
            if len(left) < 2 or len(right) < 2:
                continue
            near = len(re.findall(re.escape(left) + r".{0,2}" + re.escape(right), text))
            if not near:
                continue
            balance = 1.0 if abs(len(left) - len(right)) <= 1 else 0.65
            best = max(best, balance * (12 + min(near, 3) * 4))
        score += best
    parts = [term for term in _terms(query) if term not in {query.strip(), compact} and len(term) >= 2]
    covered = 0
    for term in parts:
        weight = 1.2 if len(term) <= 2 else 2.4
        if term in title:
            score += weight * 2
        count = text.count(term)
        if count:
            covered += 1
            score += weight * min(count, 3)
    if parts and compact not in text:
        if covered == 0:
            return 0.0
        score *= covered / len(parts)
    if score <= 0:
        return 0.0
    score *= 800 / (800 + max(0, len(text) - 500))
    score *= float(chunk["weight"])
    return _chapter_adjust(chunk["path"], score)


def _chapter_adjust(path: str, score: float) -> float:
    """规则章优先。目录、附录、怪物表和模组会反复出现同一词，不宜压过定义。"""
    name = path.rsplit("/", 1)[-1]
    factor = 1.0
    if name.startswith("00-overview"):
        factor = 0.4
    elif "appendices" in name or name.startswith(("14-monsters", "15-scenarios")):
        factor = 0.62
    bonus = 0.0
    if name.startswith(("03-creating", "04-skills", "04-occupations", "05-game-system", "06-combat", "08-sanity")):
        bonus = 10.0
    return score * factor + bonus


def _excerpt(text: str, query: str, limit: int = 180) -> str:
    clean = _SPACE.sub(" ", _PAGE.sub(" ", text)).strip()
    index = clean.find(query.strip()) if query.strip() else -1
    if index < 0:
        for piece in _TOKEN.findall(query):
            if len(piece) < 4:
                continue
            for cut in range(2, len(piece) - 1):
                found = re.search(re.escape(piece[:cut]) + r".{0,2}" + re.escape(piece[cut:]), clean)
                if found:
                    index = found.start()
                    break
            if index >= 0:
                break
    if index < 0:
        for term in sorted(_terms(query), key=len, reverse=True):
            index = clean.find(term)
            if index >= 0:
                break
    if index < 0:
        index = 0
    start = max(0, index - 36)
    end = min(len(clean), start + limit)
    snippet = clean[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(clean):
        snippet += "…"
    return snippet
