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


class RollRequest(BaseModel):
    session_id: str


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


def _graph_input(
    ctx: dict[str, Any],
    action: str,
    *,
    commit_roll: bool = False,
) -> dict[str, Any]:
    """组织 LangGraph 输入（含战斗/状态等持久化字段）。"""
    state_blob = ctx["state"] or {}
    pending = (state_blob.get("pending_roll") or {}) if commit_roll else None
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
        "pending_roll": pending,
        "commit_roll": commit_roll,
    }


def _awaiting_player_roll(state: dict[str, Any]) -> bool:
    """本轮停在「请玩家掷骰」，尚未完成该次检定之后的叙事/战斗轮。"""
    if state.get("phase") == "await_roll":
        return True
    pending = state.get("pending_roll") or {}
    return bool(pending.get("kind") or pending.get("skill") or pending.get("action") or pending.get("spec"))


def _persist_turn(
    db: Session,
    ctx: dict[str, Any],
    state: dict[str, Any],
    *,
    awaiting: bool = False,
) -> dict[str, Any]:
    """图跑完后：战斗/状态回库、角色数值回写、事件消息落库；返回给前端的更新包。"""
    combat = state.get("combat") or {}
    status = state.get("status") or {}
    pending = state.get("pending_roll") if awaiting else None
    crud.update_state(
        db,
        ctx["sid"],
        {
            "combat": combat,
            "status": status,
            "daily_san_loss": int(state.get("daily_san_loss") or 0),
            "pending_roll": pending,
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

    combat_event = None if awaiting else state.get("combat_event")
    san_event = None if awaiting else state.get("san_event")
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
        "pending_roll": pending,
        "awaiting_roll": awaiting,
    }


def _pending_conflict(ctx: dict[str, Any]) -> dict[str, Any] | None:
    """已有未完成检定时，禁止再开新行动。"""
    pending = (ctx.get("state") or {}).get("pending_roll") or {}
    if pending.get("kind") or pending.get("skill") or pending.get("action") or pending.get("spec"):
        return pending
    return None


def _turn_payload(
    sid: str,
    state: dict[str, Any],
    updates: dict[str, Any],
    *,
    roll: dict[str, Any] | None,
    kp_reply: str,
    awaiting: bool,
) -> dict[str, Any]:
    return {
        "session_id": sid,
        "kp_reply": kp_reply,
        "needs_roll": bool(state.get("needs_roll") or awaiting or roll),
        "awaiting_roll": awaiting,
        "pending_roll": updates.get("pending_roll") if awaiting else None,
        "roll": roll,
        "combat": updates.get("combat"),
        "combat_event": updates.get("combat_event"),
        "san_event": updates.get("san_event"),
        "vitals": updates.get("vitals"),
        "status": updates.get("status"),
    }


def _sse(event: str, data: dict[str, Any]) -> str:
    """SSE 事件编码。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/game/turn")
async def game_turn(req: TurnRequest, db: Session = Depends(get_db)) -> dict:
    """跑一轮（非流式）：玩家行动 → LangGraph → KP 回复，全程落库。

    若本轮需要技能检定，会在出目前暂停：返回 `awaiting_roll=true` 与 `pending_roll`，
    等玩家调用 `/game/roll` 后再由规则引擎出目并叙事。
    """
    ctx = _prepare_turn(db, req)
    sid = ctx["sid"]
    blocked = _pending_conflict(ctx)
    if blocked:
        raise HTTPException(
            status_code=409,
            detail=f"请先完成「{blocked.get('skill') or '技能'}」检定掷骰",
        )
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)

    state = await build_game_graph().ainvoke(_graph_input(ctx, action))
    awaiting = _awaiting_player_roll(state)
    updates = _persist_turn(db, ctx, state, awaiting=awaiting)

    roll = state.get("roll")
    if roll:
        crud.add_message(db, sid, "roll", "", roll)
    kp_reply = state.get("kp_reply", "")
    if kp_reply:
        crud.add_message(db, sid, "kp", kp_reply)
    crud.touch_session(db, sid)

    return _turn_payload(sid, state, updates, roll=roll, kp_reply=kp_reply, awaiting=awaiting)


@router.post("/game/roll")
async def game_roll(req: RollRequest, db: Session = Depends(get_db)) -> dict:
    """玩家点击掷骰：规则引擎出目 → KP 依据结果叙事。"""
    ctx = _prepare_turn(db, TurnRequest(session_id=req.session_id, action=""))
    sid = ctx["sid"]
    pending = _pending_conflict(ctx)
    if not pending:
        raise HTTPException(status_code=409, detail="当前没有待进行的检定")

    state = await build_game_graph().ainvoke(
        _graph_input(ctx, pending.get("action") or "", commit_roll=True)
    )
    awaiting = _awaiting_player_roll(state)
    updates = _persist_turn(db, ctx, state, awaiting=awaiting)
    roll = state.get("roll")
    if roll:
        crud.add_message(db, sid, "roll", "", roll)
    kp_reply = state.get("kp_reply", "")
    if kp_reply:
        crud.add_message(db, sid, "kp", kp_reply)
    crud.touch_session(db, sid)
    return _turn_payload(sid, state, updates, roll=roll, kp_reply=kp_reply, awaiting=awaiting)


@router.post("/game/turn/stream")
async def game_turn_stream(req: TurnRequest, db: Session = Depends(get_db)):
    """跑一轮（SSE 流式）：逐字推送 KP 旁白；需要检定时先 `pending_roll`，不出目。

    事件：
    - `start` {session_id}
    - `pending_roll` {pending_roll}   请玩家掷骰（尚无出目）
    - `roll`  {roll}                  检定结果（玩家点击掷骰后）
    - `combat` / `san` / `vitals` / `status`
    - `delta` {text}                  KP 文本增量
    - `done`  {session_id, kp_reply, awaiting_roll?}
    - `error` {message}
    """
    ctx = _prepare_turn(db, req)
    blocked = _pending_conflict(ctx)
    if blocked:
        raise HTTPException(
            status_code=409,
            detail=f"请先完成「{blocked.get('skill') or '技能'}」检定掷骰",
        )
    sid = ctx["sid"]
    action = (req.action or "").strip()
    if action:
        crud.add_message(db, sid, "player", action)
    return _sse_response(db, ctx, _graph_input(ctx, action))


@router.post("/game/roll/stream")
async def game_roll_stream(req: RollRequest, db: Session = Depends(get_db)):
    """玩家点击掷骰（SSE）：出目事件 + KP 依据结果逐字叙事。"""
    ctx = _prepare_turn(db, TurnRequest(session_id=req.session_id, action=""))
    pending = _pending_conflict(ctx)
    if not pending:
        raise HTTPException(status_code=409, detail="当前没有待进行的检定")
    return _sse_response(
        db,
        ctx,
        _graph_input(ctx, pending.get("action") or "", commit_roll=True),
    )


def _sse_response(
    db: Session,
    ctx: dict[str, Any],
    graph_input: dict[str, Any],
) -> StreamingResponse:
    sid = ctx["sid"]

    async def event_gen() -> AsyncIterator[str]:
        yield _sse("start", {"session_id": sid})
        collected: list[str] = []
        roll: dict[str, Any] | None = None
        snapshot: dict[str, Any] = {}
        try:
            graph = build_game_graph()
            async for mode, data in graph.astream(
                graph_input,
                stream_mode=["updates", "messages"],
            ):
                if mode == "messages":
                    chunk, _meta = data
                    text = getattr(chunk, "content", "")
                    if isinstance(text, str) and text:
                        collected.append(text)
                        yield _sse("delta", {"text": text})
                else:
                    for node, payload in (data or {}).items():
                        if not isinstance(payload, dict):
                            continue
                        snapshot.update(payload)
                        node_roll = payload.get("roll")
                        if node == "roll" and node_roll:
                            roll = node_roll
                            yield _sse("roll", {"roll": node_roll})
                        if payload.get("pending_roll") and node in ("await_roll", "combat", "resolve"):
                            yield _sse("pending_roll", {"pending_roll": payload["pending_roll"]})
                        node_combat = payload.get("combat_event")
                        if node == "combat" and node_combat:
                            yield _sse("combat", {"combat": node_combat})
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
        except Exception as exc:
            yield _sse("error", {"message": f"{type(exc).__name__}: {exc}"})
            return

        reply = parse_markers("".join(collected))[0].strip()
        if not reply:
            reply = parse_markers(str(snapshot.get("kp_reply") or ""))[0].strip()
        awaiting = _awaiting_player_roll(snapshot)
        updates = _persist_turn(db, ctx, snapshot, awaiting=awaiting)
        if roll:
            crud.add_message(db, sid, "roll", "", roll)
        if reply:
            crud.add_message(db, sid, "kp", reply)
        crud.touch_session(db, sid)

        if awaiting and snapshot.get("pending_roll"):
            yield _sse("pending_roll", {"pending_roll": snapshot["pending_roll"]})
        if updates.get("san_event"):
            yield _sse("san", {"san": updates["san_event"]})
        if updates.get("vitals"):
            yield _sse("vitals", {"vitals": updates["vitals"]})
        if updates.get("status") is not None:
            yield _sse("status", {"status": updates["status"]})
        done: dict[str, Any] = {"session_id": sid, "kp_reply": reply, "awaiting_roll": awaiting}
        if awaiting:
            done["pending_roll"] = snapshot.get("pending_roll")
        yield _sse("done", done)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
