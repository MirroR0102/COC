"""规则书统一接入层。

用途
----
建卡智能体、KP 叙事、战斗/理智旁白，都通过本模块取「条文上下文」。
当前没有完整官方 PDF 时：回落到 knowledge/*.md 摘要；你把官方规则导入后
（见 README「规则书接入」），调用方**无需改代码**即可自动吃到更完整的条文。

导入路径（任选）
---------------
1. Markdown：丢进 ``backend/knowledge/`` 或 ``knowledge/private/``，再跑
   ``scripts/import_rules.py``
2. PDF：先 ``scripts/extract_pdf.py`` 抽成 md，再执行上面的导入

设计约定
--------
- 数值判定永远走 ``app.rules.*`` 引擎，LLM **不得**编造骰点；
- 本模块只提供「条文引用文本」，供 prompt 约束叙事与解释；
- ``status()`` 可给前端/健康检查显示规则库是否就绪。
"""
from __future__ import annotations

from typing import Any

from app.kb import search_rules
from app.vectorstore.store import get_collection

COLLECTION = "rulebook"

# 场景 → 检索关键词（官方 PDF 到位后，靠这些词命中对应章节）
TOPIC_QUERIES: dict[str, str] = {
    "creation": "调查员创建 属性 技能 职业 点数 年龄",
    "sanity": "理智 临时疯狂 不定性疯狂 SAN 检定",
    "combat": "战斗 先攻 近战 射击 伤害 重伤 濒死 闪避",
    "skills": "技能检定 奖励骰 惩罚骰 难度 大成功 大失败",
    "recovery": "治疗 急救 恢复 疯狂治疗",
}


def status() -> dict[str, Any]:
    """规则库就绪状态（chunk 数、来源文件）。"""
    try:
        col = get_collection(COLLECTION)
        count = int(col.count() or 0)
        data = col.get(include=["metadatas"]) if count else {"metadatas": []}
        sources = sorted(
            {
                str((m or {}).get("source") or "")
                for m in (data.get("metadatas") or [])
                if (m or {}).get("source")
            }
        )
        return {
            "ready": count > 0,
            "chunk_count": count,
            "sources": sources,
            "collection": COLLECTION,
        }
    except Exception as exc:
        return {
            "ready": False,
            "chunk_count": 0,
            "sources": [],
            "collection": COLLECTION,
            "error": f"{type(exc).__name__}: {exc}",
        }


def lookup(query: str, *, top_k: int = 4, min_score: float = 4.0) -> list[dict[str, Any]]:
    """底层检索；返回带 score 的分块列表。"""
    try:
        hits = search_rules(query, top_k=top_k)
    except Exception:
        return []
    return [h for h in hits if float(h.get("score") or 0) >= min_score]


def format_hits(hits: list[dict[str, Any]], *, max_chars: int = 900) -> str:
    """把分块格式化成可塞进 prompt 的条文块。"""
    if not hits:
        return ""
    parts: list[str] = []
    used = 0
    for h in hits:
        section = h.get("section") or "规则"
        source = h.get("source") or ""
        body = (h.get("text") or "").strip()
        if not body:
            continue
        header = f"〔{section}〕" + (f"（{source}）" if source else "")
        piece = f"{header}\n{body}"
        if used + len(piece) > max_chars and parts:
            break
        parts.append(piece)
        used += len(piece)
    return "\n\n".join(parts)


def for_topic(topic: str, *, extra: str = "", top_k: int = 3) -> str:
    """按主题取条文（creation / sanity / combat / skills / recovery）。"""
    base = TOPIC_QUERIES.get(topic, topic)
    query = f"{base} {extra}".strip()
    return format_hits(lookup(query, top_k=top_k))


def for_creation(query: str = "") -> str:
    """建卡流程用：属性/职业/技能相关条文。"""
    return for_topic("creation", extra=query, top_k=4)


def for_narration(action: str = "", *, phase: str = "") -> str:
    """KP 叙事用：结合玩家行动 + 当前阶段（combat/san/roll）取条文。"""
    bits = [action or "", TOPIC_QUERIES.get(phase, phase), "规则 判定"]
    query = " ".join(b for b in bits if b).strip() or "守秘人 检定"
    # 叙事场景放宽分数，尽量给到条文；没有库时返回空串
    return format_hits(lookup(query, top_k=3, min_score=3.0), max_chars=700)


def prompt_contract() -> str:
    """写入 System Prompt 的硬性约定（有无规则库都适用）。"""
    return (
        "规则约束：凡涉及检定、损失、战斗数值、疯狂与恢复，必须与「规则参考」条文"
        "以及系统结算记录一致；不得编造与条文冲突的判定口径。规则参考为空时，"
        "严格以系统引擎给出的结算为准，不要自行发明规则。"
    )
