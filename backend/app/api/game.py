"""KP 回合的流式入口。数值仍只来自规则引擎。"""
import json

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.auth import user_from_authorization
from app.graph.game import run_turn
from app.scenarios.loader import ScenarioNotFound, opening_text
from app.sessions.store import SessionDenied, SessionNotFound, apply_engine_events, get_session, require_owner

router = APIRouter()


class ActIn(BaseModel):
    kind: str
    click: bool = False
    seed: int | None = None
    queue: list[int] = Field(default_factory=list)
    roll: int | None = None
    value: int | None = None
    difficulty: str = "常规"
    attacker: dict | None = None
    defender: dict | None = None
    target: dict | None = None
    actor: dict | None = None
    response: str = "反击"
    attacker_roll: int | None = None
    defender_roll: int | None = None
    current: int | None = None
    maximum: int | None = None
    success: str | None = None
    failure: str | None = None
    auto: bool = False
    day_start: int | None = None
    lost_today: int = 0
    intelligence: int | None = None
    text: str = ""
    llm: bool = False
    session_id: str | None = None
    opening: bool = False
    bonus_dice: int = 0
    penalty_dice: int = 0
    effect: str = ""
    defender_effect: str = ""
    disadvantage_mode: str = "penalty_on_target"
    fall_feet: int | None = None
    fall_surface: str | None = None
    drain_characteristic: str | None = None
    drain_formula: str | None = None
    drain_permanent: bool = True
    opposed_pow: bool = False
    attacker_pow_roll: int | None = None
    defender_pow_roll: int | None = None


@router.post("/game/act")
def act(body: ActIn, authorization: str | None = Header(default=None)) -> StreamingResponse:
    payload = body.model_dump()
    session_id = payload.pop("session_id", None)
    opening = payload.pop("opening", False)
    user = user_from_authorization(authorization)
    document = None
    if session_id:
        try:
            document = get_session(session_id)
            require_owner(document, user["id"] if user else None)
        except SessionNotFound as exc:
            raise HTTPException(status_code=404, detail="会话不存在") from exc
        except SessionDenied as exc:
            raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    opener = ""
    if opening:
        if document is None:
            raise HTTPException(status_code=400, detail="读开场需要已保存的会话")
        scenario_id = document.get("scenario_id")
        if not scenario_id:
            raise HTTPException(status_code=400, detail="当前会话没有剧本")
        try:
            opener = opening_text(scenario_id)
        except ScenarioNotFound as exc:
            raise HTTPException(status_code=404, detail="剧本不存在") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        payload["llm"] = False
    try:
        result = run_turn(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if opener:
        _use_opening(result, opener)
    if session_id:
        apply_engine_events(session_id, result["events"])
    return StreamingResponse(_sse(result["events"]), media_type="text/event-stream")


def _use_opening(result: dict, text: str) -> None:
    """用剧本开场替换交谈的固定句子。不改检定，也不调用模型。"""
    result["narration"] = text
    for item in result.get("events") or []:
        if item.get("event") == "narration" and isinstance(item.get("data"), dict):
            item["data"]["text"] = text
        elif item.get("event") == "done" and isinstance(item.get("data"), dict):
            item["data"]["narration"] = text


def _sse(events: list[dict]):
    for item in events:
        payload = json.dumps(item["data"], ensure_ascii=False)
        yield f"event: {item['event']}\ndata: {payload}\n\n"
