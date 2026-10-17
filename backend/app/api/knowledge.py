"""条文检索 HTTP。只返回摘录；模型若被点名，也只能复述这些摘录。"""
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import get_settings
from app.knowledge.search import search_knowledge, template_answer

router = APIRouter()


class AskIn(BaseModel):
    q: str = ""
    limit: int = 5
    source: str = "all"
    llm: bool = False


@router.get("/knowledge/search")
def search(q: str = "", limit: int = 5, source: str = "all") -> dict:
    try:
        return search_knowledge(q, limit=limit, source=source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError:
        return _unavailable(q)


@router.post("/knowledge/ask")
def ask(body: AskIn) -> dict:
    try:
        found = search_knowledge(body.q, limit=body.limit, source=body.source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError:
        found = _unavailable(body.q)
    answer = template_answer(body.q.strip(), found["results"])
    used = False
    note = ""
    if body.llm:
        rewritten, used, note = _restate(body.q.strip(), found["results"])
        if used and rewritten:
            answer = rewritten
        elif not note:
            note = "模型没有返回可用文字，仍使用摘录摘要。"
    return {**found, "answer": answer, "llm_used": used, "llm_note": note}


def _unavailable(query: str) -> dict:
    return {
        "ready": False,
        "error": "规则库目录不可读",
        "query": query,
        "files": 0,
        "results": [],
    }


def _restate(query: str, hits: list[dict]) -> tuple[str, bool, str]:
    settings = get_settings()
    key = settings.openai_api_key.strip()
    if not key:
        return "", False, "未配置密钥，未调用模型。"
    if not hits:
        return "", False, "没有摘录，未调用模型。"
    packed = [
        {
            "path": hit["path"],
            "heading": hit["heading"],
            "excerpt": hit["excerpt"],
        }
        for hit in hits
    ]
    payload = {
        "model": settings.openai_model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你只能根据用户给出的规则摘录，用简短中文复述或归纳。"
                    "摘录里没有的规则不要补充，不要编造与摘录冲突的句子。"
                    "不要掷骰，不要新写伤害、理智损失或技能点。"
                    "若摘录不够，就说明资料里没有写清。"
                ),
            },
            {"role": "user", "content": str({"question": query, "excerpts": packed})},
        ],
    }
    try:
        response = httpx.post(
            settings.openai_base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return "", False, "模型请求失败，未采用模型文字。"
    if not text:
        return "", False, "模型没有返回可用文字。"
    return text, True, ""
