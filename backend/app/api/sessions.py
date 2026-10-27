"""会话 HTTP。删除缺失 id 返回 404。不在这里结算规则。"""
from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, Field

from app.api.auth import user_from_authorization
from app.sessions.store import (
    SessionDenied,
    SessionNotFound,
    clone_session,
    create_session,
    delete_session,
    get_session,
    list_sessions,
    require_owner,
    update_session,
)

router = APIRouter()


class SessionIn(BaseModel):
    name: str = ""
    notes: str = ""
    scenario_id: str | None = None
    investigator: dict = Field(default_factory=dict)
    encounter: dict | None = None


class SessionUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None
    scenario_id: str | None = None
    pending_roll: dict | None = None
    clear_pending: bool = False
    investigator: dict | None = None
    underlying_insanity: bool | None = None
    magazine: int | None = None
    encounter: dict | None = None


class CloneIn(BaseModel):
    scope: str = "full"


@router.post("/sessions")
def create(body: SessionIn, authorization: str | None = Header(default=None)) -> dict:
    user = user_from_authorization(authorization)
    try:
        return create_session(body.model_dump(), user["id"] if user else None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/sessions")
def index(authorization: str | None = Header(default=None)) -> dict:
    user = user_from_authorization(authorization)
    return {"sessions": list_sessions(user["id"] if user else None)}


@router.get("/sessions/{session_id}")
def read(session_id: str, authorization: str | None = Header(default=None)) -> dict:
    return _owned(get_session, session_id, authorization)


@router.put("/sessions/{session_id}")
def update(session_id: str, body: SessionUpdate, authorization: str | None = Header(default=None)) -> dict:
    return _owned(update_session, session_id, authorization, body.model_dump(exclude_unset=True))


@router.post("/sessions/{session_id}/clone")
def clone(session_id: str, body: CloneIn, authorization: str | None = Header(default=None)) -> dict:
    return _owned(clone_session, session_id, authorization, body.scope)


@router.delete("/sessions/{session_id}", status_code=204)
def remove(session_id: str, authorization: str | None = Header(default=None)) -> Response:
    _owned(_delete, session_id, authorization)
    return Response(status_code=204)


def _delete(session_id: str) -> None:
    delete_session(session_id)


def _owned(func, session_id: str, authorization: str | None, *args):
    user = user_from_authorization(authorization)
    try:
        document = get_session(session_id)
        require_owner(document, user["id"] if user else None)
        return func(session_id, *args)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail="会话不存在") from exc
    except SessionDenied as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
