"""KP 回合的流式入口。数值仍只来自规则引擎。"""
import json
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.auth import user_from_authorization
from app.graph.game import run_turn
from app.scenarios.loader import ScenarioNotFound, opening_text
from app.sessions.store import SessionDenied, SessionNotFound, apply_engine_events, get_session, require_owner, set_underlying_insanity

router = APIRouter()

ActKind = Literal[
    "skill",
    "melee",
    "maneuver",
    "shot",
    "semiauto",
    "autofire",
    "seek_cover",
    "first_aid",
    "medicine",
    "sanity",
    "insight",
    "talk",
    "wait",
    "treatment",
    "development",
    "self_help",
    "psycho_cure",
    "phobia",
    "mania",
]


class ActIn(BaseModel):
    kind: ActKind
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
    bout_rounds: int | None = None
    phobias: list[dict] = Field(default_factory=list)
    manias: list[dict] = Field(default_factory=list)
    underlying_insanity: bool | None = None
    symptom: str | None = None
    facing_phobia_trigger: bool = False
    phobia_fight_or_flee: bool = False
    facing_mania_trigger: bool = False
    mania_immersed: bool = False
    expand_tables: bool = False
    phobia_roll: int | None = None
    mania_roll: int | None = None
    phobia_entry: int | None = None
    mania_entry: int | None = None
    shots: int | None = None
    rolls: list[int | None] | None = None
    magazine: int | None = None
    half_hidden: bool = False
    attacks_per_round: int = 1
    already_attacked_this_round: bool = False
    anchor: str = ""
    use_key_connection: bool = False
    key_connection: str | None = None
    mythos: int | None = None
    new_key_connection: str | None = None
    promote_to_key_connection: bool = False
    forbidden: bool = False
    target_kind: str = ""
    target_id: str = ""
    care: str | None = None
    asylum_threshold: int | None = None
    psychoanalysis: int | None = None
    psychoanalysis_roll: int | None = None
    blocked_this_month: bool = False
    phase: str | None = None
    treatment_roll: int | None = None
    san_gain: int | None = None
    skill_label: str | None = None
    used_luck: bool = False
    entries: list[dict] | None = None
    san: int | None = None
    san_max: int | None = None
    mode: str | None = None
    burst_size: int | None = None
    targets: list[dict] | None = None
    bullets_per_target: int | None = None
    malfunction: int | None = None
    fault_kind: str | None = None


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
    if document is not None:
        investigator = document.get("investigator") if isinstance(document.get("investigator"), dict) else {}
        # 会话里的发作轮和症状覆盖请求体，避免客户端自行清掉。
        payload["bout_rounds"] = investigator.get("bout_rounds")
        payload["phobias"] = list(investigator.get("phobias") or [])
        payload["manias"] = list(investigator.get("manias") or [])
        payload["symptom"] = investigator.get("symptom_id")
        if payload.get("underlying_insanity") is None:
            payload["underlying_insanity"] = bool(investigator.get("underlying_insanity"))
        else:
            set_underlying_insanity(session_id, bool(payload["underlying_insanity"]))
        if "day_start" not in body.model_fields_set:
            stored_start = investigator.get("san_day_start")
            if isinstance(stored_start, int) and not isinstance(stored_start, bool):
                payload["day_start"] = stored_start
        if "lost_today" not in body.model_fields_set:
            stored_lost = investigator.get("san_lost_today")
            if isinstance(stored_lost, int) and not isinstance(stored_lost, bool):
                payload["lost_today"] = stored_lost
        if payload.get("kind") == "treatment":
            pending_roll = document.get("pending_roll") if isinstance(document.get("pending_roll"), dict) else {}
            phase = payload.get("phase") or ""
            if phase == "recovery" or (payload.get("click") and pending_roll.get("phase") == "recovery"):
                payload["phase"] = "recovery"
                payload["blocked_this_month"] = False
                if isinstance(pending_roll.get("san"), int) and not isinstance(pending_roll.get("san"), bool):
                    payload["current"] = pending_roll["san"]
                payload["care"] = pending_roll.get("care") or payload.get("care") or "private"
                for key in ("treatment_roll", "san_gain", "psychoanalysis_roll", "asylum_threshold"):
                    if pending_roll.get(key) is not None:
                        payload[key] = pending_roll[key]
            else:
                if phase == "psychoanalysis" or (payload.get("click") and pending_roll.get("phase") == "psychoanalysis"):
                    payload["phase"] = "psychoanalysis"
                    if payload.get("psychoanalysis") is None and isinstance(pending_roll.get("value"), int):
                        payload["psychoanalysis"] = pending_roll["value"]
                    payload["care"] = pending_roll.get("care") or payload.get("care") or "private"
                stored_san = investigator.get("san")
                if isinstance(stored_san, int) and not isinstance(stored_san, bool):
                    payload["current"] = stored_san
                payload["blocked_this_month"] = bool(investigator.get("treatment_blocked_next"))
        if payload.get("kind") == "psycho_cure":
            pending_roll = document.get("pending_roll") if isinstance(document.get("pending_roll"), dict) else {}
            phase = payload.get("phase") or ""
            if phase == "symptom_san" or (payload.get("click") and pending_roll.get("phase") == "symptom_san"):
                payload["phase"] = "symptom_san"
                if isinstance(pending_roll.get("psychoanalysis_roll"), int):
                    payload["psychoanalysis_roll"] = pending_roll["psychoanalysis_roll"]
                if isinstance(pending_roll.get("psychoanalysis"), int):
                    payload["psychoanalysis"] = pending_roll["psychoanalysis"]
                if isinstance(pending_roll.get("target_kind"), str):
                    payload["target_kind"] = pending_roll["target_kind"]
                if isinstance(pending_roll.get("target_id"), str):
                    payload["target_id"] = pending_roll["target_id"]
                if isinstance(pending_roll.get("san"), int) and not isinstance(pending_roll.get("san"), bool):
                    payload["current"] = pending_roll["san"]
            else:
                stored_san = investigator.get("san")
                if isinstance(stored_san, int) and not isinstance(stored_san, bool):
                    payload["current"] = stored_san
        if payload.get("kind") == "self_help":
            stored_san = investigator.get("san")
            payload["current"] = stored_san if isinstance(stored_san, int) and not isinstance(stored_san, bool) else 0
            payload["san_max"] = 99
            payload["underlying_insanity"] = bool(investigator.get("underlying_insanity"))
            stored_key = investigator.get("key_connection")
            if isinstance(stored_key, str) and stored_key.strip():
                payload["key_connection"] = stored_key.strip()
            mythos = _mythos_total(investigator)
            if mythos is not None:
                payload["mythos"] = mythos
        if payload.get("kind") == "development":
            payload["entries"] = _sheet_marks(investigator)
            stored_san = investigator.get("san")
            payload["san"] = stored_san if isinstance(stored_san, int) and not isinstance(stored_san, bool) else 0
            payload["san_max"] = 99
        stored = investigator.get("magazine") if "magazine" in investigator else None
        if isinstance(stored, int) and not isinstance(stored, bool) and stored >= 0:
            payload["magazine"] = stored
        else:
            payload["magazine"] = None
    try:
        result = run_turn(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if opener:
        _use_opening(result, opener)
    if session_id:
        apply_engine_events(session_id, result["events"])
    return StreamingResponse(_sse(result["events"]), media_type="text/event-stream")


def _mythos_total(investigator: dict) -> int | None:
    for skill in investigator.get("skills") or []:
        if not isinstance(skill, dict):
            continue
        label = skill.get("label") if isinstance(skill.get("label"), str) else skill.get("name")
        if label != "克苏鲁神话":
            continue
        total = skill.get("total")
        if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
            return total
    return None


def _sheet_marks(investigator: dict) -> list[dict]:
    """幕间只采用会话上已有的技能值和标记。客户端不能另外报一个更高的技能。"""
    marks = investigator.get("skill_marks") if isinstance(investigator.get("skill_marks"), list) else []
    wanted = {item.strip() for item in marks if isinstance(item, str) and item.strip()}
    entries = []
    seen: set[str] = set()
    for skill in investigator.get("skills") or []:
        if not isinstance(skill, dict):
            continue
        raw = skill.get("label") if isinstance(skill.get("label"), str) and skill.get("label").strip() else skill.get("name")
        if not isinstance(raw, str) or not raw.strip():
            continue
        label = raw.strip()
        if label not in wanted or label in seen:
            continue
        seen.add(label)
        total = skill.get("total")
        value = total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else 0
        entries.append({"label": label, "value": value, "marked": True})
    return entries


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
