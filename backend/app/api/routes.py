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
from app.graph.game import build_game_graph, parse_markers
from app.llm.providers import llm_available
from app.rules import rulebook
from app.vectorstore.store import get_client

router = APIRouter()


class CharacterPayload(BaseModel):
    """角色卡（缺省字段走后端默认值）。"""

    id: int | None = None  # 若带 id，开局时按建卡库克隆（等价于 character_id）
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
    origin: str | None = None


class CreateSessionRequest(BaseModel):
    title: str = "未命名剧本"
    scenario: str = ""
    chapter: str = ""
    scenario_id: str | None = None  # 选用预置剧本时传入
    character_id: int | None = None  # 选用建卡库调查员时传入（会克隆局内副本）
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
    rb = rulebook.status()
    return {
        "status": "ok",
        "version": "0.3.0",
        "llm_provider": get_settings().llm_provider,
        "llm_ready": llm_available(),
        "mysql_ready": ping_mysql(),
        "chroma_ready": chroma_ok,
        "rulebook_ready": bool(rb.get("ready")),
        "rulebook": rb,
    }


@router.get("/rulebook/status")
def rulebook_status() -> dict:
    """规则书知识库状态（导入官方 PDF/Markdown 后 chunk_count 会上升）。"""
    return rulebook.status()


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

    character_id = req.character_id
    character = req.character.model_dump(exclude_none=True) if req.character else None
    # 兼容前端把整张卡（含 id）塞进 character 字段的旧写法
    if character_id is None and character and character.get("id") is not None:
        try:
            character_id = int(character["id"])
        except (TypeError, ValueError):
            character_id = None
        character = None

    try:
        gs = crud.create_session(
            db,
            user_id=user.id,
            session_id=sid,
            title=title,
            scenario=scenario_name,
            chapter=chapter,
            character=character,
            character_id=character_id,
            scenario_id=scenario_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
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
    data["game_status"] = crud.get_state(db, session_id)
    return data


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, db: Session = Depends(get_db)) -> dict:
    if not crud.delete_session(db, session_id):
        raise HTTPException(status_code=404, detail="存档不存在")
    return {"ok": True}


# ═══════════ 跑团单轮 ═══════════
def _prepare_turn(db: Session, req: TurnRequest) -> dict[str, Any]:
    """确定存档 id、读取上下文历史、角色卡、所属剧本与持久化状态。

    显式传入 session_id 但存档已删 → 404（避免删档后回合请求「复活」空档）。
    未传 session_id 时才自动新建。
    """
    user = crud.ensure_demo_user(db)
    if req.session_id:
        gs = crud.get_session(db, req.session_id)
        if gs is None:
            raise HTTPException(status_code=404, detail="存档不存在或已被销毁")
        sid = gs.id
    else:
        sid = str(uuid.uuid4())
        gs = crud.create_session(db, user.id, sid, title="未命名剧本")

    # 上下文优先取库里的历史（前端不传 history 也能保持连贯）；
    # 理智/战斗结果会以「系统简报」形式回嗂给 KP，保证叙事连贯。
    stored = crud.recent_messages(db, sid, limit=16)
    notes: list[str] = []
    if stored:
        history: list[dict[str, str]] = []
        for m in stored:
            if m.role == "player" and m.content:
                history.append({"role": "user", "content": m.content})
            elif m.role == "kp" and m.content:
                history.append({"role": "assistant", "content": m.content})
            elif m.role == "roll" and m.roll_data:
                r = m.roll_data or {}
                notes.append(
                    f"检定：{r.get('skill_name', '技能')} 出目 {r.get('roll')}/{r.get('target')} → {r.get('degree')}"
                )
            elif m.role == "san" and m.roll_data:
                notes.append("理智事件：" + ("；".join((m.roll_data or {}).get("logs") or []) or "理智检定"))
            elif m.role == "combat" and m.roll_data:
                notes.append("战斗结算：" + ("；".join((m.roll_data or {}).get("log") or []) or "战斗轮"))
    else:
        history = req.history

    character = gs.character.to_dict() if gs.character else None
    state_blob = crud.get_state(db, sid)
    return {
        "sid": sid,
        "history": history,
        "character": character,
        "scenario_id": gs.scenario_id,
        "state": state_blob,
        "character_id": gs.character_id,
        "notes": notes[-8:],
    }


def _graph_input(ctx: dict[str, Any], action: str) -> dict[str, Any]:
    """组织 LangGraph 输入（含战斗/状态等持久化字段）。"""
    state_blob = ctx["state"] or {}
    return {
        "session_id": ctx["sid"],
        "history": ctx["history"],
        "action": action,
        "character": ctx["character"],
        "scenario_id": ctx["scenario_id"],
        "combat": state_blob.get("combat") or {},
        "status": state_blob.get("status") or {},
        "daily_san_loss": int(state_blob.get("daily_san_loss") or 0),
        "sys_notes": ctx.get("notes") or [],
    }


def _persist_turn(db: Session, ctx: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """图跑完后：战斗/状态回库、角色数值回写、事件消息落库；返回给前端的更新包。"""
    combat = state.get("combat") or {}
    status = state.get("status") or {}
    crud.update_state(
        db,
        ctx["sid"],
        {
            "combat": combat,
            "status": status,
            "daily_san_loss": int(state.get("daily_san_loss") or 0),
        },
    )

    character = state.get("character") or {}
    vitals: dict[str, Any] = {}
    if character:
        vitals = {
            "hp": int(character.get("hp") or 0),
            "hp_max": character.get("hp_max"),
            "san": int(character.get("san") or 0),
            "san_max": character.get("san_max"),
            "mp": int(character.get("mp") or 0),
            "mp_max": character.get("mp_max"),
        }
        if ctx.get("character_id"):
            crud.update_character_vitals(
                db, ctx["character_id"], hp=vitals["hp"], san=vitals["san"], mp=vitals["mp"]
            )

    combat_event = state.get("combat_event")
    san_event = state.get("san_event")
    if combat_event:
        crud.add_message(db, ctx["sid"], "combat", "", combat_event)
    if san_event:
        crud.add_message(db, ctx["sid"], "san", "", san_event)

    return {
        "combat": combat,
        "combat_event": combat_event,
        "san_event": san_event,
        "vitals": vitals,
        "status": status,
    }


def _sse(event: str, data: dict[str, Any]) -> str:
    """SSE 事件编码。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/game/turn")
async def game_turn(req: TurnRequest, db: Session = Depends(get_db)) -> dict:
    """跑一轮（非流式）：玩家行动 → LangGraph → KP 回复，全程落库。"""
    ctx = _prepare_turn(db, req)
    sid = ctx["sid"]
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)

    state = await build_game_graph().ainvoke(_graph_input(ctx, action))
    updates = _persist_turn(db, ctx, state)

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
        **updates,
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
    ctx = _prepare_turn(db, req)
    sid = ctx["sid"]
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)

    async def event_gen() -> AsyncIterator[str]:
        yield _sse("start", {"session_id": sid})

        collected: list[str] = []
        roll: dict[str, Any] | None = None
        snapshot: dict[str, Any] = {}
        try:
            graph = build_game_graph()
            async for mode, data in graph.astream(
                _graph_input(ctx, action),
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
                        if not isinstance(payload, dict):
                            continue
                        snapshot.update(payload)
                        node_roll = payload.get("roll")
                        if node == "roll" and node_roll:
                            roll = node_roll
                            yield _sse("roll", {"roll": node_roll})
                        node_combat = payload.get("combat_event")
                        if node == "combat" and node_combat:
                            yield _sse("combat", {"combat": node_combat})
                            # 战斗结算后立刻推数值，避免侧栏等到整轮结束才刷新
                            ch = payload.get("character") or {}
                            if ch:
                                yield _sse(
                                    "vitals",
                                    {
                                        "vitals": {
                                            "hp": int(ch.get("hp") or 0),
                                            "hp_max": ch.get("hp_max"),
                                            "san": int(ch.get("san") or 0),
                                            "san_max": ch.get("san_max"),
                                            "mp": int(ch.get("mp") or 0),
                                            "mp_max": ch.get("mp_max"),
                                        }
                                    },
                                )
                            if payload.get("status") is not None:
                                yield _sse("status", {"status": payload["status"]})
        except Exception as exc:  # 流中异常也走标准事件，前端可提示
            yield _sse("error", {"message": f"{type(exc).__name__}: {exc}"})
            return

        # 流式增量里可能夹带系统标记（[[SAN:..]] 等），入库与下发前统一剥掉
        reply = parse_markers("".join(collected))[0].strip()
        updates = _persist_turn(db, ctx, snapshot)
        if roll:
            crud.add_message(db, sid, "roll", "", roll)
        if reply:
            crud.add_message(db, sid, "kp", reply)
        crud.touch_session(db, sid)

        if updates.get("san_event"):
            yield _sse("san", {"san": updates["san_event"]})
        if updates.get("vitals"):
            yield _sse("vitals", {"vitals": updates["vitals"]})
        if updates.get("status") is not None:
            yield _sse("status", {"status": updates["status"]})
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
