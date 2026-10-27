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
    "reload",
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
    "luck_recover",
    "habit_fear",
    "training",
    "economy",
    "background",
    "tome_skim",
    "tome_study",
    "learn_spell",
    "phobia",
    "mania",
    "encounter_start",
    "encounter_next",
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
    weapon_id: str | None = None
    capacity: int | None = None
    load: str = "full"
    luck: int | None = None
    skill_value: int | None = None
    months: int = 4
    habit_fear: list[dict] = Field(default_factory=list)
    creature: str = ""
    habit_cap: int | None = None
    credit: int | None = None
    outcome: str = "unchanged"
    era: str = "1920s"
    cash: float | None = None
    assets: float | None = None
    social_security: bool = False
    target_band: str = ""
    op: str = ""
    entry_id: str = ""
    category: str = ""
    key_connection_entry_id: str = ""
    tome_id: str = ""
    title: str = ""
    language: str = ""
    san_loss: str = ""
    cmi: int | None = None
    cmf: int | None = None
    mythos_rating: int | None = None
    study_weeks: int | None = None
    spell_hints: list[str] = Field(default_factory=list)
    tomes: list[dict] = Field(default_factory=list)
    tome_study_active: str | None = None
    spells: list[str] = Field(default_factory=list)
    believer: bool = True
    read_difficulty: str = "hard"
    skip_read_check: bool = False
    language_value: int | None = None
    abandon: bool = False
    spell_name: str = ""
    weeks: int | None = None
    study_pass: int | None = None
    extra_skill_marks: list[str] = Field(default_factory=list)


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
        if payload.get("kind") == "luck_recover":
            luck = _sheet_luck(investigator)
            if luck is None:
                raise HTTPException(status_code=400, detail="会话里没有幸运")
            payload["luck"] = luck
        if payload.get("kind") == "training":
            total = _skill_total(investigator, payload.get("skill_label") or "")
            if total is None:
                raise HTTPException(status_code=400, detail="会话里没有这项技能")
            payload["skill_value"] = total
        if payload.get("kind") in {"habit_fear", "sanity"}:
            payload["habit_fear"] = list(investigator.get("habit_fear") or [])
        if payload.get("kind") in {"tome_skim", "tome_study", "learn_spell"}:
            payload["tomes"] = list(investigator.get("tomes") or [])
            active = investigator.get("tome_study_active")
            payload["tome_study_active"] = active.strip() if isinstance(active, str) and active.strip() else None
            payload["spells"] = list(investigator.get("spells") or [])
            payload["skill_marks"] = list(investigator.get("skill_marks") or [])
            payload["mythos"] = _mythos_total(investigator) or 0
            stored_san = investigator.get("san")
            payload["san"] = stored_san if isinstance(stored_san, int) and not isinstance(stored_san, bool) else 0
            stored_max = investigator.get("san_max")
            payload["san_max"] = stored_max if isinstance(stored_max, int) and not isinstance(stored_max, bool) else 99
            stats = investigator.get("stats") if isinstance(investigator.get("stats"), dict) else {}
            intel = stats.get("INT")
            if isinstance(intel, int) and not isinstance(intel, bool) and intel >= 0:
                payload["intelligence"] = intel
            language = payload.get("language") if isinstance(payload.get("language"), str) else ""
            if not language.strip():
                language = _tome_language(payload.get("tome_id"))
            spoken = _skill_total(investigator, language)
            if spoken is not None:
                payload["language_value"] = spoken
            payload["study_pass"] = None
        if payload.get("kind") == "background":
            payload["entries"] = list(investigator.get("background_entries") or [])
            stored_key = investigator.get("key_connection")
            payload["key_connection"] = stored_key.strip() if isinstance(stored_key, str) and stored_key.strip() else ""
            stored_entry = investigator.get("key_connection_entry_id")
            payload["key_connection_entry_id"] = stored_entry.strip() if isinstance(stored_entry, str) and stored_entry.strip() else ""
        if payload.get("kind") == "economy":
            credit = _skill_total(investigator, "信用评级")
            if credit is None:
                raise HTTPException(status_code=400, detail="会话里没有信用评级")
            payload["credit"] = credit
            payload["cash"] = investigator["cash"] if "cash" in investigator else None
            payload["assets"] = investigator["assets"] if "assets" in investigator else None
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
        if payload.get("kind") in {"encounter_start", "encounter_next"}:
            payload["encounter"] = document.get("encounter") if isinstance(document.get("encounter"), dict) else {}
            payload["combatants"] = _build_encounter_combatants(document)
    try:
        result = run_turn(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if opener:
        _use_opening(result, opener)
    if session_id:
        apply_engine_events(session_id, result["events"])
    return StreamingResponse(_sse(result["events"]), media_type="text/event-stream")


def _sheet_luck(investigator: dict) -> int | None:
    stats = investigator.get("stats") if isinstance(investigator.get("stats"), dict) else {}
    luck = stats.get("LUCK")
    if isinstance(luck, int) and not isinstance(luck, bool) and 0 <= luck <= 99:
        return luck
    return None


def _skill_total(investigator: dict, label: str) -> int | None:
    name = label.strip() if isinstance(label, str) else ""
    if not name:
        return None
    for skill in investigator.get("skills") or []:
        if not isinstance(skill, dict):
            continue
        raw = skill.get("label") if isinstance(skill.get("label"), str) else skill.get("name")
        if raw != name:
            continue
        total = skill.get("total")
        if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
            return total
    return None


def _tome_language(tome_id: object) -> str:
    if tome_id in {"ibon_en_incomplete", "azathoth_and_others"}:
        return "英语"
    return ""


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


def _build_encounter_combatants(document: dict) -> list[dict]:
    """用会话调查员与 encounter.foes 拼出排序所需快照。"""
    investigator = document.get("investigator") if isinstance(document.get("investigator"), dict) else {}
    stats = investigator.get("stats") if isinstance(investigator.get("stats"), dict) else {}
    dex = stats.get("DEX")
    dex = dex if isinstance(dex, int) and not isinstance(dex, bool) else 0
    fight = _skill_total(investigator, "格斗") or 0
    inv_id = str(investigator.get("id") or investigator.get("name") or "调查员").strip() or "调查员"
    inv_hp = investigator.get("hp")
    inv_hp = inv_hp if isinstance(inv_hp, int) and not isinstance(inv_hp, bool) else 0
    inv_max_hp = investigator.get("max_hp")
    inv_max_hp = inv_max_hp if isinstance(inv_max_hp, int) and not isinstance(inv_max_hp, bool) else inv_hp
    combatants: list[dict] = [
        {
            "id": inv_id,
            "dex": dex,
            "fight": fight,
            "hp": inv_hp,
            "max_hp": inv_max_hp,
            "firearm_ready": False,
            "dead": inv_hp <= 0,
        }
    ]
    encounter = document.get("encounter") if isinstance(document.get("encounter"), dict) else {}
    for foe in encounter.get("foes") or []:
        if not isinstance(foe, dict):
            continue
        foe_id = str(foe.get("id") or foe.get("template") or "敌人").strip() or "敌人"
        foe_dex = foe.get("dex")
        foe_dex = foe_dex if isinstance(foe_dex, int) and not isinstance(foe_dex, bool) else 0
        foe_fight = foe.get("fight")
        foe_fight = foe_fight if isinstance(foe_fight, int) and not isinstance(foe_fight, bool) else 0
        foe_hp = foe.get("hp")
        foe_hp = foe_hp if isinstance(foe_hp, int) and not isinstance(foe_hp, bool) else 0
        foe_max_hp = foe.get("max_hp")
        foe_max_hp = foe_max_hp if isinstance(foe_max_hp, int) and not isinstance(foe_max_hp, bool) else foe_hp
        combatants.append(
            {
                "id": foe_id,
                "dex": foe_dex,
                "fight": foe_fight,
                "hp": foe_hp,
                "max_hp": foe_max_hp,
                "firearm_ready": False,
                "dead": foe_hp <= 0,
            }
        )
    stored = encounter.get("combatants") if isinstance(encounter.get("combatants"), list) else []
    smap = {row.get("id"): row for row in stored if isinstance(row, dict)}
    for row in combatants:
        incoming = smap.get(row["id"])
        if not isinstance(incoming, dict):
            continue
        if "hp" in incoming:
            row["hp"] = incoming["hp"]
        if "dead" in incoming:
            row["dead"] = incoming["dead"]
    return combatants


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
