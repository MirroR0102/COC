"""可选 Chroma 检索。未启用、没安装或查询失败时，调用方退回关键词。

分数是 1/(1+距离)，越大越接近。向量只用来找摘录，不产生出目或伤害。
嵌入是本地字符片段，不下载模型。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from app.config import RULEBOOK_KB, get_settings

_STATE = "unwired"
_SIGNATURE: tuple | None = None


def reset_chroma_state() -> None:
    global _STATE, _SIGNATURE
    _STATE = "unwired"
    _SIGNATURE = None


def chroma_health() -> str:
    if not get_settings().coc_chroma_enabled:
        return "unwired"
    if _STATE == "unwired":
        return "error"
    return _STATE


def apply_status(payload: dict, chunks: list[dict]) -> dict:
    if not get_settings().coc_chroma_enabled:
        return payload
    try:
        count = _ensure(chunks)
    except Exception as exc:
        _fail(exc)
        return payload
    updated = dict(payload)
    updated["backend"] = "chroma"
    updated["chunks"] = count
    if payload.get("ready"):
        updated["error"] = ""
    return updated


def try_search(query: str, *, limit: int, source: str, root: Path) -> dict | None:
    """成功时返回与关键词检索相同形状的结果。失败返回 None，让调用方退回。"""
    if not get_settings().coc_chroma_enabled or root != RULEBOOK_KB:
        return None
    try:
        from app.knowledge.search import _index

        chunks, info = _index(root)
        if not info["ready"]:
            return None
        _ensure(chunks)
        hits = _query(query, limit=limit, source=source)
    except Exception as exc:
        _fail(exc)
        return None
    return {
        "ready": True,
        "error": "",
        "query": query,
        "files": info["files"],
        "backend": "chroma",
        "results": hits,
    }


def _ensure(chunks: list[dict]) -> int:
    global _SIGNATURE
    from app.knowledge.search import _signature

    signature = _signature(RULEBOOK_KB)
    collection = _collection()
    if signature == _SIGNATURE:
        return int(collection.count())
    if not chunks:
        _SIGNATURE = signature
        return 0
    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict] = []
    for index, chunk in enumerate(chunks):
        text = str(chunk.get("text") or "")
        if not text:
            continue
        raw = f"{chunk.get('path')}|{chunk.get('heading')}|{index}"
        ids.append(hashlib.sha1(raw.encode("utf-8")).hexdigest())
        documents.append(text)
        metadatas.append(
            {
                "path": str(chunk.get("path") or ""),
                "source": str(chunk.get("source") or ""),
                "chapter": str(chunk.get("chapter") or ""),
                "title": str(chunk.get("title") or ""),
                "heading": str(chunk.get("heading") or ""),
            }
        )
    for start in range(0, len(ids), 128):
        collection.upsert(
            ids=ids[start : start + 128],
            documents=documents[start : start + 128],
            metadatas=metadatas[start : start + 128],
        )
    _SIGNATURE = signature
    _mark("ok")
    return int(collection.count())


def _query(query: str, *, limit: int, source: str) -> list[dict]:
    from app.knowledge.search import _excerpt

    collection = _collection()
    count = int(collection.count())
    if count <= 0 or not query.strip():
        return []
    where = {"source": source} if source != "all" else None
    found = collection.query(
        query_texts=[query],
        n_results=min(count, max(limit * 4, limit)),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    metadatas = (found.get("metadatas") or [[]])[0]
    documents = (found.get("documents") or [[]])[0]
    distances = (found.get("distances") or [[]])[0]
    best: dict[str, dict] = {}
    for meta, document, distance in zip(metadatas, documents, distances):
        if not isinstance(meta, dict):
            continue
        path = str(meta.get("path") or "")
        try:
            score = 1 / (1 + float(distance))
        except (TypeError, ValueError):
            score = 0.0
        previous = best.get(path)
        if previous and previous["score"] >= score:
            continue
        best[path] = {
            "path": path,
            "source": str(meta.get("source") or ""),
            "chapter": str(meta.get("chapter") or ""),
            "title": str(meta.get("title") or ""),
            "heading": str(meta.get("heading") or ""),
            "score": round(score, 4),
            "excerpt": _excerpt(str(document or ""), query),
        }
    ranked = sorted(best.values(), key=lambda item: (-item["score"], item["path"]))
    _mark("ok")
    return ranked[:limit]


def _collection():
    import chromadb

    settings = get_settings()
    path = settings.chroma_path()
    path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(path))
    return client.get_or_create_collection(
        name="rulebook",
        embedding_function=_embedder(chromadb),
        metadata={"hnsw:space": "cosine"},
    )


def _embedder(chromadb):
    base = getattr(chromadb, "EmbeddingFunction", object)

    class HashEmbedding(base):
        def __call__(self, input):
            return [_vector(text) for text in input]

        @staticmethod
        def name() -> str:
            return "coc-hash"

    return HashEmbedding()


def _bucket(token: str) -> int:
    digest = hashlib.sha1(token.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 64


def _vector(text: str) -> list[float]:
    values = [0.0] * 64
    compact = "".join(ch for ch in str(text) if not ch.isspace())
    if not compact:
        return values
    for index, char in enumerate(compact):
        values[_bucket(char)] += 1.0
        if index + 1 < len(compact):
            values[_bucket(compact[index : index + 2])] += 2.0
    norm = sum(item * item for item in values) ** 0.5 or 1.0
    return [item / norm for item in values]


def _mark(state: str) -> None:
    global _STATE
    _STATE = state


def _fail(exc: Exception) -> None:
    global _STATE
    if _STATE == "ok":
        _STATE = "fallback"
    else:
        _STATE = "error"
    _ = exc
