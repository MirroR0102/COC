"""Chroma 向量库（骨架）：剧本 / 规则书 / 世界观三套 collection 的惰性访问。

数据导入脚本（把 md/txt 剧本切块入库）在后续迭代补充，
届时存放在 backend/scripts/ 下。
"""
from __future__ import annotations

from chromadb import PersistentClient

from app.config import get_settings

_client: PersistentClient | None = None

COLLECTION_NAMES = ("scenario", "rulebook", "world")  # 剧本 / 规则书 / 世界观


def get_client() -> PersistentClient:
    global _client
    if _client is None:
        _client = PersistentClient(path=str(get_settings().chroma_path))
    return _client


def get_collection(name: str = "scenario"):
    """按名称取 collection，不存在则创建（余弦距离）。"""
    return get_client().get_or_create_collection(
        name=name, metadata={"hnsw:space": "cosine"}
    )


def search(
    name: str, query: str, top_k: int = 3, where: dict | None = None
) -> list[str]:
    """文本检索，返回匹配的文档片段（供 KP 叙事节点注入剧本背景）。

    where 传 Chroma 元数据过滤条件，例如 {"scenario_id": "the-lighthouse"}。
    """
    try:
        kwargs: dict = {"query_texts": [query], "n_results": top_k}
        if where:
            kwargs["where"] = where
        res = get_collection(name).query(**kwargs)
        docs = res.get("documents") or [[]]
        return [d for d in docs[0] if d]
    except Exception:
        return []


def replace_documents(
    name: str,
    ids: list[str],
    documents: list[str],
    metadatas: list[dict],
) -> int:
    """覆盖式写入（导入剧本时先清空该剧本的旧分块，再写入新分块）。"""
    if not ids:
        return 0
    collection = get_collection(name)
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(ids)


def delete_by_metadata(name: str, where: dict) -> None:
    """按元数据删除分块（重新导入某个剧本前调用）。"""
    try:
        get_collection(name).delete(where=where)
    except Exception:
        pass
