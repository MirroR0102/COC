"""HTTP 接口：健康自检、存档（会话）CRUD、单轮跑团（同步 + SSE 流式）。"""
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import crud
from app.db.session import get_db, ping_mysql
from app.graph.game import build_game_graph
from app.llm.providers import llm_available
from app.vectorstore.store import get_client

router = APIRouter()


class CharacterPayload(BaseModel):
    """角色卡（缺省字段走后端默认值）。"""

    name: str = "无名调查员"
    occupation: str = ""
    age: int = 0
    attrs: dict[str, Any] = Field(default_factory=dict)
    skills: dict[str, Any] = Field(default_factory=dict)
    hp: int = 10
    hp_max: int = 10
    san: int = 50
    san_max: int = 50
    mp: int = 10
    mp_max: int = 10


class CreateSessionRequest(BaseModel):
    title: str = "未命名剧本"
    scenario: str = ""
    chapter: str = ""
    scenario_id: str | None = None  # 选用预置剧本时传入
    character: CharacterPayload | None = None


class TurnRequest(BaseModel):
    session_id: str | None = None
    action: str = ""
    history: list[dict[str, str]] = Field(default_factory=list)


@router.get("/health")
def health() -> dict:
    """框架自检：LLM / MySQL / Chroma 三个依赖的可用性。"""
    try:
        get_client()
        chroma_ok = True
    except Exception:
        chroma_ok = False
    return {
        "status": "ok",
        "version": "0.2.0",
        "llm_provider": get_settings().llm_provider,
        "llm_ready": llm_available(),
        "mysql_ready": ping_mysql(),
        "chroma_ready": chroma_ok,
    }


# ═══════════ 剧本库 ═══════════
@router.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db)) -> dict:
    """预置剧本列表（不含任何剧透内容）。"""
    return {"items": [s.to_brief() for s in crud.list_scenarios(db)]}


@router.get("/scenarios/{scenario_id}")
def get_scenario(scenario_id: str, db: Session = Depends(get_db)) -> dict:
    """剧本详情：只返回玩家可见部分（简介、开场引子、时代、难度等）。"""
    sc = crud.get_scenario(db, scenario_id)
    if sc is None:
        raise HTTPException(status_code=404, detail="剧本不存在")
    return sc.to_dict()


# ═══════════ 存档（会话） ═══════════
@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db)) -> dict:
    """调查档案列表（按最近游玩排序）。"""
    user = crud.ensure_demo_user(db)
    items = crud.list_sessions(db, user.id)
    return {"items": [s.to_dict() for s in items]}


@router.post("/sessions", status_code=201)
def create_session(req: CreateSessionRequest, db: Session = Depends(get_db)) -> dict:
    """新建一局：生成 UUID、落库角色卡与会话；选用剧本时写入开场引子。"""
    user = crud.ensure_demo_user(db)
    sid = str(uuid.uuid4())

    title, scenario_name, chapter = req.title, req.scenario, req.chapter
    scenario_id: str | None = None
    intro = ""
    if req.scenario_id:
        sc = crud.get_scenario(db, req.scenario_id)
        if sc is None:
            raise HTTPException(status_code=404, detail="剧本不存在")
        scenario_id = sc.id
        title = sc.title
        scenario_name = sc.title
        chapter = sc.era
        intro = sc.intro

    character = req.character.model_dump() if req.character else None
    gs = crud.create_session(
        db,
        user_id=user.id,
        session_id=sid,
        title=title,
        scenario=scenario_name,
        chapter=chapter,
        character=character,
        scenario_id=scenario_id,
    )
    if intro:
        crud.add_message(db, sid, "kp", intro)  # 开场引子作为 KP 的第一段话
    return {"session": gs.to_dict()}


@router.get("/sessions/{session_id}")
def get_session_detail(session_id: str, db: Session = Depends(get_db)) -> dict:
    """存档详情：会话信息 + 角色卡 + 全部历史消息。"""
    gs = crud.get_session(db, session_id)
    if gs is None:
        raise HTTPException(status_code=404, detail="存档不存在")
    data = gs.to_dict()
    data["messages"] = [
        m.to_dict() for m in crud.recent_messages(db, session_id, limit=500)
    ]
    return data


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, db: Session = Depends(get_db)) -> dict:
    if not crud.delete_session(db, session_id):
        raise HTTPException(status_code=404, detail="存档不存在")
    return {"ok": True}


# ═══════════ 跑团单轮 ═══════════
def _prepare_turn(
    db: Session, req: TurnRequest
) -> tuple[str, list[dict[str, str]], dict[str, Any] | None, str | None]:
    """确定存档 id、读取上下文历史、角色卡与所属剧本（存档不存在时自动新建）。"""
    user = crud.ensure_demo_user(db)
    gs = crud.get_session(db, req.session_id) if req.session_id else None
    if gs is None:
        sid = req.session_id or str(uuid.uuid4())
        gs = crud.create_session(db, user.id, sid, title="未命名剧本")
    else:
        sid = gs.id

    # 上下文优先取库里的历史（前端不传 history 也能保持连贯）
    stored = crud.recent_messages(db, sid, limit=12)
    if stored:
        history = [
            {
                "role": "user" if m.role == "player" else "assistant",
                "content": m.content,
            }
            for m in stored
            if m.role in ("player", "kp") and m.content
        ]
    else:
        history = req.history

    character = gs.character.to_dict() if gs.character else None
    return sid, history, character, gs.scenario_id


def _sse(event: str, data: dict[str, Any]) -> str:
    """SSE 事件编码。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/game/turn")
async def game_turn(req: TurnRequest, db: Session = Depends(get_db)) -> dict:
    """跑一轮（非流式）：玩家行动 → LangGraph → KP 回复，全程落库。"""
    sid, history, character, scenario_id = _prepare_turn(db, req)
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)

    state = await build_game_graph().ainvoke(
        {
            "session_id": sid,
            "history": history,
            "action": action,
            "character": character,
            "scenario_id": scenario_id,
        }
    )

    roll = state.get("roll")
    if roll:
        crud.add_message(db, sid, "roll", "", roll)
    kp_reply = state.get("kp_reply", "")
    if kp_reply:
        crud.add_message(db, sid, "kp", kp_reply)
    crud.touch_session(db, sid)

    return {
        "session_id": sid,
        "kp_reply": kp_reply,
        "needs_roll": state.get("needs_roll", False),
        "roll": roll,
    }


@router.post("/game/turn/stream")
async def game_turn_stream(req: TurnRequest, db: Session = Depends(get_db)):
    """跑一轮（SSE 流式）：逐字推送 KP 旁白，检定结果单独作为事件下发。

    事件：
    - `start` {session_id}            回合开始
    - `roll`  {roll}                  检定结果（本次需要检定时）
    - `delta` {text}                  KP 文本增量
    - `done`  {session_id, kp_reply}  回合结束（消息已落库）
    - `error` {message}               出错
    """
    sid, history, character, scenario_id = _prepare_turn(db, req)
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)

    async def event_gen() -> AsyncIterator[str]:
        yield _sse("start", {"session_id": sid})

        collected: list[str] = []
        roll: dict[str, Any] | None = None
        try:
            graph = build_game_graph()
            async for mode, data in graph.astream(
                {
                    "session_id": sid,
                    "history": history,
                    "action": action,
                    "character": character,
                    "scenario_id": scenario_id,
                },
                stream_mode=["updates", "messages"],
            ):
                if mode == "messages":
                    chunk, _meta = data
                    text = getattr(chunk, "content", "")
                    if isinstance(text, str) and text:
                        collected.append(text)
                        yield _sse("delta", {"text": text})
                else:  # updates：节点级状态更新
                    for node, payload in (data or {}).items():
                        node_roll = (payload or {}).get("roll")
                        if node == "roll" and node_roll:
                            roll = node_roll
                            yield _sse("roll", {"roll": node_roll})
        except Exception as exc:  # 流中异常也走标准事件，前端可提示
            yield _sse("error", {"message": f"{type(exc).__name__}: {exc}"})
            return

        reply = "".join(collected).strip()
        if roll:
            crud.add_message(db, sid, "roll", "", roll)
        if reply:
            crud.add_message(db, sid, "kp", reply)
        crud.touch_session(db, sid)

        yield _sse("done", {"session_id": sid, "kp_reply": reply})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 关闭反向代理缓冲，保证逐字到达
        },
    )
