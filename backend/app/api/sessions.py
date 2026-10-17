"""会话 HTTP。删除缺失 id 返回 404。不在这里结算规则。"""
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.sessions.store import (
    SessionNotFound,
    clone_session,
    create_session,
    delete_session,
    get_session,
    list_sessions,
    update_session,
)

router = APIRouter()


class SessionIn(BaseModel):
    name: str = ""
    notes: str = ""
    scenario_id: str | None = None
    investigator: dict = Field(default_factory=dict)


class SessionUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None
    scenario_id: str | None = None
    pending_roll: dict | None = None
    clear_pending: bool = False
    investigator: dict | None = None


class CloneIn(BaseModel):
    scope: str = "full"


@router.post("/sessions")
def create(body: SessionIn) -> dict:
    try:
        return create_session(body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/sessions")
def index() -> dict:
    return {"sessions": list_sessions()}


@router.get("/sessions/{session_id}")
def read(session_id: str) -> dict:
    return _call(get_session, session_id)


@router.put("/sessions/{session_id}")
def update(session_id: str, body: SessionUpdate) -> dict:
    return _call(update_session, session_id, body.model_dump(exclude_unset=True))


@router.post("/sessions/{session_id}/clone")
def clone(session_id: str, body: CloneIn) -> dict:
    return _call(clone_session, session_id, body.scope)


@router.delete("/sessions/{session_id}", status_code=204)
def remove(session_id: str) -> Response:
    try:
        delete_session(session_id)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="会话不存在") from exc
    return Response(status_code=204)


def _call(func, *args):
    try:
        return func(*args)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="会话不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
