"""规则知识库检索（轻量词法检索）。

为什么不用向量检索：
- Chroma 默认嵌入模型是英文的（all-MiniLM），对中文小语料召回质量差；
- 规则摘要体量很小（几十个分块），『中文二元字组 + 标题加权』的本地词法检索
  又快又准，且零依赖、离线可用。

数据来自 Chroma `rulebook` collection（由 scripts/import_rules.py 导入），
模块内缓存全部分块，collection 计数变化时自动刷新。
"""
from __future__ import annotations

import re
from typing import Any

from app.vectorstore.store import get_collection

COLLECTION = "rulebook"

_cache: dict[str, Any] = {"count": -1, "rows": []}


def _cjk_runs(text: str) -> list[str]:
    return re.findall(r"[\u4e00-\u9fff]+", text)


def _tokens(text: str) -> list[str]:
    """中文二元字组 + 英文/数字词（小写）。"""
    out: list[str] = []
    for run in _cjk_runs(text):
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i : i + 2] for i in range(len(run) - 1))
    out.extend(w.lower() for w in re.findall(r"[A-Za-z0-9]+", text))
    return out


def _load_rows() -> list[dict[str, Any]]:
    """加载全部分块（带缓存，计数变化时刷新）。"""
    try:
        collection = get_collection(COLLECTION)
        count = collection.count()
    except Exception:
        return []
    if count != _cache["count"]:
        try:
            data = collection.get(include=["documents", "metadatas"])
        except Exception:
            return []
        docs = data.get("documents") or []
        metas = data.get("metadatas") or []
        _cache["rows"] = [
            {
                "text": doc or "",
                "source": (meta or {}).get("source", ""),
                "section": (meta or {}).get("section", ""),
            }
            for doc, meta in zip(docs, metas)
        ]
        _cache["count"] = count
    return _cache["rows"]


def search_rules(query: str, top_k: int = 4) -> list[dict[str, Any]]:
    """检索规则分块，返回 [{source, section, text, score}]（按得分降序）。"""
    query = (query or "").strip()
    if not query:
        return []
    tokens = _tokens(query)
    if not tokens:
        return []
    # 单次查询内的去重（同一 token 只算一次，出现次数放大靠 log）
    unique = set(tokens)

    scored: list[tuple[float, dict[str, Any]]] = []
    for row in _load_rows():
        title = row["section"]
        body = row["text"]
        score = 0.0
        for tok in unique:
            if tok in title:
                score += 6.0  # 标题命中权重高
            c = body.count(tok)
            if c:
                score += 2.0 + min(c, 5) * 0.5
        if query in body:
            score += 10.0  # 完整短语命中
        if score > 0:
            scored.append((score, row))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"source": r["source"], "section": r["section"], "text": r["text"], "score": round(s, 1)}
        for s, r in scored[:top_k]
    ]
