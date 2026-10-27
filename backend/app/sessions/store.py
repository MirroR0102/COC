"""会话门面。默认是本地 JSON。MySQL 只在开关打开并且连得上时接管同一套字段。不掷骰，也不在这里回复生命。"""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from app.config import BACKEND_DIR
from app.rules.development import add_mark
from app.rules.background import normalize_entries
from app.rules.mythos_tomes import normalize_tomes
from app.rules.habit_fear import normalize_habit_fear
from app.scenarios.loader import require_scenario

_LOCK = threading.Lock()
_ID = re.compile(r"^[a-f0-9]{32}$")


class SessionNotFound(LookupError):
    pass


class SessionDenied(Exception):
    def __init__(self, status: int, detail: str) -> None:
        self.status = status
        self.detail = detail
        super().__init__(detail)


def sessions_dir() -> Path:
    override = os.environ.get("COC_SESSIONS_DIR", "").strip()
    if override:
        return Path(override)
    return BACKEND_DIR / "data" / "sessions"


def create_session(body: dict, owner_id: str | None = None) -> dict:
    investigator = _investigator(body.get("investigator"))
    now = _now()
    document = {
        "id": uuid.uuid4().hex,
        "name": _text(body.get("name") or investigator["name"], 80) or investigator["name"],
        "created_at": now,
        "updated_at": now,
        "scenario_id": _known_scenario(body.get("scenario_id")),
        "notes": _text(body.get("notes") or "", 2000),
        "investigator": investigator,
        "log": [],
        "pending_roll": None,
    }
    owner = _owner_id(owner_id)
    if owner:
        document["owner_id"] = owner
    if body.get("encounter") is not None:
        document["encounter"] = _encounter(body.get("encounter"))
    with _LOCK:
        _write(document)
    return document


def list_sessions(viewer_id: str | None = None) -> list[dict]:
    """已登录只列自己的会话。未登录只列没有 owner_id 的旧会话。"""
    viewer = _owner_id(viewer_id)
    rows = []
    for document in _load_documents():
        if not isinstance(document, dict) or not document.get("id"):
            continue
        owner = _owner_id(document.get("owner_id"))
        if viewer:
            if owner != viewer:
                continue
        elif owner:
            continue
        investigator = document.get("investigator") if isinstance(document.get("investigator"), dict) else {}
        rows.append(
            {
                "id": document["id"],
                "name": document.get("name") or "未名会话",
                "created_at": document.get("created_at"),
                "updated_at": document.get("updated_at"),
                "scenario_id": document.get("scenario_id"),
                "pending": bool(document.get("pending_roll")),
                "hp": investigator.get("hp"),
                "san": investigator.get("san"),
            }
        )
    rows.sort(key=lambda item: str(item.get("updated_at") or ""), reverse=True)
    return rows


def get_session(session_id: str) -> dict:
    _valid_id(session_id)
    if _mysql_on():
        from app.db.mysql import load_session

        try:
            document = load_session(session_id)
        except Exception:
            document = None
        else:
            if document is None:
                raise SessionNotFound(session_id)
            return document
    path = _path(session_id)
    if not path.is_file():
        raise SessionNotFound(session_id)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("会话文件无法读取") from exc
    if not isinstance(document, dict):
        raise ValueError("会话文件无法读取")
    return document


def update_session(session_id: str, patch: dict) -> dict:
    """合并名称、备注、剧本号和待掷状态。生命、魔法、理智、属性和技能不在这里改。"""
    with _LOCK:
        document = get_session(session_id)
        if patch.get("name") is not None:
            document["name"] = _text(patch.get("name"), 80) or document["name"]
        if patch.get("notes") is not None:
            document["notes"] = _text(patch.get("notes"), 2000)
        if "scenario_id" in patch:
            document["scenario_id"] = _known_scenario(patch.get("scenario_id"))
        if patch.get("clear_pending"):
            document["pending_roll"] = None
        elif patch.get("pending_roll") is not None:
            pending = patch["pending_roll"]
            if not isinstance(pending, dict):
                raise ValueError("pending_roll 必须是对象")
            document["pending_roll"] = pending
        if "underlying_insanity" in patch:
            document["investigator"]["underlying_insanity"] = bool(patch.get("underlying_insanity"))
        if "magazine" in patch:
            value = patch.get("magazine")
            if value is None:
                document["investigator"]["magazine"] = None
            else:
                document["investigator"]["magazine"] = _nonneg(value, "magazine")
        if "encounter" in patch:
            existing = document.get("encounter") if isinstance(document.get("encounter"), dict) else {}
            document["encounter"] = _encounter({**existing, **(patch.get("encounter") or {})})
        if patch.get("investigator") is not None:
            _reject_sheet_edits(document["investigator"], patch["investigator"])
            incoming = patch["investigator"]
            if isinstance(incoming, dict) and incoming.get("name"):
                document["investigator"]["name"] = _text(incoming.get("name"), 80) or document["investigator"]["name"]
        document["updated_at"] = _now()
        _write(document)
        return document


def clone_session(session_id: str, scope: str = "full") -> dict:
    if scope not in {"full", "investigator"}:
        raise ValueError("scope 只能是 full 或 investigator")
    source = get_session(session_id)
    now = _now()
    document = deepcopy(source)
    document["id"] = uuid.uuid4().hex
    document["created_at"] = now
    document["updated_at"] = now
    document["name"] = _text(f"{source.get('name') or '会话'} 副本", 80)
    if scope == "investigator":
        document["log"] = []
        document["pending_roll"] = None
        document["notes"] = ""
    with _LOCK:
        _write(document)
    return document


def delete_session(session_id: str) -> None:
    _valid_id(session_id)
    if _mysql_on():
        from app.db.mysql import delete_session_row

        try:
            removed = delete_session_row(session_id)
        except Exception:
            removed = False
        else:
            if not removed:
                raise SessionNotFound(session_id)
            return
    path = _path(session_id)
    if not path.is_file():
        raise SessionNotFound(session_id)
    path.unlink()


def apply_engine_events(session_id: str, events: list[dict]) -> dict:
    """把规则引擎已经给出的 pending、体征和叙事记进会话。不在这里重算。"""
    with _LOCK:
        document = get_session(session_id)
        lines: list[dict] = []
        saw_pending = False
        finished = False
        for item in events:
            if not isinstance(item, dict):
                continue
            name = item.get("event")
            data = item.get("data") if isinstance(item.get("data"), dict) else {}
            if name == "pending_roll":
                saw_pending = True
                document["pending_roll"] = data
                lines.append({"event": "pending_roll", "summary": "等待掷骰"})
            elif name == "roll":
                kind = data.get("kind") or "检定"
                roll = data.get("roll")
                level = data.get("level") or ""
                lines.append({"event": "roll", "summary": f"{kind} {roll} {level}".strip()})
            elif name == "vitals":
                _apply_vitals(document, data)
                lines.append({"event": "vitals", "summary": _vital_summary(data)})
            elif name == "narration":
                text = str(data.get("text") or "").strip()
                if text:
                    lines.append({"event": "narration", "summary": text[:240]})
            elif name == "done":
                finished = True
        if finished and not saw_pending:
            document["pending_roll"] = None
        now = _now()
        document["log"] = (list(document.get("log") or []) + [{"at": now, **line} for line in lines])[-40:]
        document["updated_at"] = now
        _write(document)
        return document


def _apply_vitals(document: dict, data: dict) -> None:
    investigator = document["investigator"]
    identity = {str(investigator.get("id") or ""), str(investigator.get("name") or "")}
    identity.discard("")
    people = data.get("people") if isinstance(data.get("people"), list) else []
    for person in people:
        if not isinstance(person, dict):
            continue
        if str(person.get("id") or "") not in identity:
            continue
        hp = person.get("hp")
        if isinstance(hp, int) and not isinstance(hp, bool):
            if hp < 0:
                hp = 0
            max_hp = investigator.get("max_hp")
            if isinstance(max_hp, int) and not isinstance(max_hp, bool) and max_hp > 0 and hp > max_hp:
                hp = max_hp
            investigator["hp"] = hp
    san = data.get("san")
    if isinstance(san, int) and not isinstance(san, bool) and san >= 0:
        investigator["san"] = san
    if "underlying_insanity" in data:
        investigator["underlying_insanity"] = bool(data.get("underlying_insanity"))
    if "key_connection" in data:
        raw_key = data.get("key_connection")
        investigator["key_connection"] = raw_key.strip() if isinstance(raw_key, str) and raw_key.strip() else None
    if "key_connection_entry_id" in data:
        raw_id = data.get("key_connection_entry_id")
        investigator["key_connection_entry_id"] = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else None
    if isinstance(data.get("background_entries"), list):
        investigator["background_entries"] = normalize_entries(data["background_entries"])
    if isinstance(data.get("san_max"), int) and not isinstance(data.get("san_max"), bool) and data["san_max"] >= 0:
        investigator["san_max"] = data["san_max"]
    if isinstance(data.get("mythos"), int) and not isinstance(data.get("mythos"), bool) and data["mythos"] >= 0:
        _ensure_skill(investigator, "克苏鲁神话", data["mythos"])
    if isinstance(data.get("tomes"), list):
        investigator["tomes"] = normalize_tomes(data["tomes"])
    if "tome_study_active" in data:
        active = data.get("tome_study_active")
        investigator["tome_study_active"] = active.strip() if isinstance(active, str) and active.strip() else None
    if isinstance(data.get("spells"), list):
        investigator["spells"] = _spell_names(data["spells"])
    added = data.get("skill_marks_added")
    if isinstance(added, list):
        held = investigator.get("skill_marks") if isinstance(investigator.get("skill_marks"), list) else []
        for item in added:
            if isinstance(item, str):
                held = add_mark(held, item)
        investigator["skill_marks"] = held
    if isinstance(data.get("background_anchor"), str) and data["background_anchor"].strip():
        investigator["background_anchor"] = data["background_anchor"].strip()
    lost = data.get("san_lost_today")
    if isinstance(lost, int) and not isinstance(lost, bool) and lost >= 0:
        investigator["san_lost_today"] = lost
    day_start = data.get("san_day_start")
    if isinstance(day_start, int) and not isinstance(day_start, bool) and day_start >= 0:
        investigator["san_day_start"] = day_start
    if "treatment_blocked_next" in data:
        investigator["treatment_blocked_next"] = bool(data.get("treatment_blocked_next"))
    if "treatment_care" in data:
        care = data.get("treatment_care")
        investigator["treatment_care"] = care.strip() if isinstance(care, str) and care.strip() else None
    mark = data.get("skill_mark")
    if isinstance(mark, str) and mark.strip():
        held = investigator.get("skill_marks")
        investigator["skill_marks"] = add_mark(held if isinstance(held, list) else [], mark.strip())
    patch = data.get("skills_patch")
    if isinstance(patch, list):
        _apply_skill_patch(investigator, patch)
    if data.get("clear_skill_marks") is True:
        investigator["skill_marks"] = []
    if isinstance(data.get("luck"), int) and not isinstance(data.get("luck"), bool):
        stats = investigator.get("stats")
        if not isinstance(stats, dict):
            stats = {}
            investigator["stats"] = stats
        stats["LUCK"] = data["luck"]
    if isinstance(data.get("habit_fear"), list):
        investigator["habit_fear"] = normalize_habit_fear(data["habit_fear"])
    for key in ("cash", "assets", "spending_level"):
        if key in data:
            investigator[key] = _money(data.get(key), key)
    if isinstance(data.get("living_standard"), str) and data["living_standard"].strip():
        investigator["living_standard"] = data["living_standard"].strip()
    if data.get("economy_hard_times") is True:
        investigator["economy_hard_times"] = True
    left = data.get("magazine_left")
    if isinstance(left, int) and not isinstance(left, bool) and left >= 0:
        investigator["magazine"] = left
    rounds = data.get("bout_rounds")
    if isinstance(rounds, int) and not isinstance(rounds, bool) and rounds >= 0:
        investigator["bout_rounds"] = rounds
    _apply_symptoms(investigator, data)
    _apply_combat_status(document, data)
    _apply_encounter_vitals(document, data)
    if isinstance(data.get("encounter"), dict):
        document["encounter"] = _encounter(data["encounter"])


def set_underlying_insanity(session_id: str, value: bool) -> None:
    """只改潜在疯狂标记。不改生命、属性和症状列表。"""
    with _LOCK:
        document = get_session(session_id)
        document["investigator"]["underlying_insanity"] = bool(value)
        document["updated_at"] = _now()
        _write(document)


def _apply_skill_patch(investigator: dict, patch: list) -> None:
    """按名称改已有技能总值。没有对应行时不新建，避免凭空长出技能。"""
    skills = investigator.get("skills")
    if not isinstance(skills, list):
        return
    for change in patch:
        if not isinstance(change, dict):
            continue
        label = change.get("label")
        total = change.get("total")
        if not isinstance(label, str) or not label.strip():
            continue
        if isinstance(total, bool) or not isinstance(total, int) or total < 0:
            continue
        name = label.strip()
        for skill in skills:
            if isinstance(skill, dict) and (skill.get("label") == name or skill.get("name") == name):
                skill["total"] = total
                break


def _apply_symptoms(investigator: dict, data: dict) -> None:
    """恐惧和躁狂按 id 追加。同 id 不重复。旧档没有这两张表时从空表开始。"""
    if isinstance(data.get("symptom_id"), str) and data["symptom_id"].strip():
        investigator["symptom_id"] = data["symptom_id"].strip()
        summary = data.get("symptom_summary")
        if isinstance(summary, str) and summary.strip():
            investigator["symptom_summary"] = summary.strip()
    _append_symptom(investigator, "phobias", data.get("phobia_id"), data.get("phobia_summary"), data.get("phobia_latin"))
    _append_symptom(investigator, "manias", data.get("mania_id"), data.get("mania_summary"), data.get("mania_latin"))
    _drop_symptom(investigator, "phobias", data.get("remove_phobia_id"))
    _drop_symptom(investigator, "manias", data.get("remove_mania_id"))
    if data.get("psycho_relation_broken") is True:
        investigator["psycho_relation_broken"] = True


def _drop_symptom(investigator: dict, key: str, entry_id) -> None:
    if not isinstance(entry_id, str) or not entry_id.strip():
        return
    items = investigator.get(key)
    if not isinstance(items, list):
        return
    name = entry_id.strip()
    investigator[key] = [item for item in items if not (isinstance(item, dict) and item.get("id") == name)]


def _append_symptom(investigator: dict, key: str, entry_id, summary, latin) -> None:
    if not isinstance(entry_id, str) or not entry_id.strip():
        return
    items = investigator.get(key)
    if not isinstance(items, list):
        items = []
        investigator[key] = items
    name = entry_id.strip()
    for item in items:
        if isinstance(item, dict) and item.get("id") == name:
            return
    entry = {"id": name, "summary": summary.strip() if isinstance(summary, str) and summary.strip() else name}
    if isinstance(latin, str) and latin.strip():
        entry["latin"] = latin.strip()
    items.append(entry)


_STATUS_FLAGS = ("disarmed", "prone", "restrained", "moved", "disadvantaged", "knocked_off", "through_window")


def _apply_combat_status(document: dict, data: dict) -> None:
    """只在战技已经 applied 时记下状态。未带这些字段的旧档保持原样。"""
    maneuver = data.get("maneuver") if isinstance(data.get("maneuver"), dict) else None
    if not maneuver:
        return
    if maneuver.get("applied") is not True and maneuver.get("bite_cleared") is not True:
        return
    people = data.get("people") if isinstance(data.get("people"), list) else []
    board = document.get("combat_status")
    if not isinstance(board, dict):
        board = {}
    investigator = document.get("investigator") if isinstance(document.get("investigator"), dict) else {}
    identity = {str(investigator.get("id") or ""), str(investigator.get("name") or "")}
    identity.discard("")
    characteristic = maneuver.get("characteristic")
    remaining = maneuver.get("remaining")
    if maneuver.get("bite_cleared"):
        for row in board.values():
            if isinstance(row, dict):
                for key in ("bite_held", "bite_holding", "bite_holder_id", "bite_target_id", "bite_kind", "bite_damage"):
                    row.pop(key, None)
        for key in ("bite_held", "bite_holding", "bite_holder_id", "bite_target_id", "bite_kind", "bite_damage"):
            investigator.pop(key, None)
    for person in people:
        if not isinstance(person, dict):
            continue
        pid = person.get("id")
        if not isinstance(pid, str) or not pid.strip():
            continue
        current = dict(board.get(pid)) if isinstance(board.get(pid), dict) else {}
        for key in _STATUS_FLAGS:
            if person.get(key) is True:
                current[key] = True
        if person.get("bite_held") is True:
            current["bite_held"] = True
        if person.get("bite_holding") is True:
            current["bite_holding"] = True
        if person.get("bite_holder_id"):
            current["bite_holder_id"] = person["bite_holder_id"]
        if person.get("bite_kind"):
            current["bite_kind"] = person["bite_kind"]
        mode = person.get("disadvantage_mode")
        if isinstance(mode, str) and mode:
            current["disadvantage_mode"] = mode
        if (
            isinstance(characteristic, str)
            and isinstance(remaining, int)
            and not isinstance(remaining, bool)
            and person.get(characteristic) == remaining
        ):
            current[characteristic] = remaining
        if not current:
            continue
        board[pid] = current
        if pid not in identity:
            continue
        for key in _STATUS_FLAGS:
            if current.get(key) is True:
                investigator[key] = True
        if current.get("bite_held") is True:
            investigator["bite_held"] = True
            if current.get("bite_holder_id"):
                investigator["bite_holder_id"] = current["bite_holder_id"]
            if current.get("bite_kind"):
                investigator["bite_kind"] = current["bite_kind"]
        if current.get("bite_holding") is True:
            investigator["bite_holding"] = True
        if isinstance(current.get("disadvantage_mode"), str):
            investigator["disadvantage_mode"] = current["disadvantage_mode"]
        if isinstance(characteristic, str) and characteristic in current:
            stats = investigator.get("stats")
            if not isinstance(stats, dict):
                stats = {}
                investigator["stats"] = stats
            stats[characteristic.upper()] = current[characteristic]
    document["combat_status"] = board


def _apply_encounter_vitals(document: dict, data: dict) -> None:
    """把体征事件里的参战者生命同步到 encounter.combatants。"""
    encounter = document.get("encounter")
    if not isinstance(encounter, dict):
        return
    combatants = encounter.get("combatants")
    if not isinstance(combatants, list):
        return
    people = data.get("people") if isinstance(data.get("people"), list) else []
    for person in people:
        if not isinstance(person, dict):
            continue
        pid = person.get("id")
        if not isinstance(pid, str) or not pid.strip():
            continue
        for combatant in combatants:
            if not isinstance(combatant, dict) or combatant.get("id") != pid:
                continue
            hp = person.get("hp")
            if isinstance(hp, int) and not isinstance(hp, bool):
                combatant["hp"] = max(0, hp)
                if combatant["hp"] <= 0:
                    combatant["dead"] = True
            break


def _vital_summary(data: dict) -> str:
    parts = []
    if isinstance(data.get("san"), int) and not isinstance(data.get("san"), bool):
        parts.append(f"理智 {data['san']}")
    if isinstance(data.get("damage"), int) and not isinstance(data.get("damage"), bool):
        parts.append(f"伤害 {data['damage']}")
    return "，".join(parts) or "体征已更新"


def _reject_sheet_edits(current: dict, incoming: object) -> None:
    if not isinstance(incoming, dict):
        raise ValueError("investigator 必须是对象")
    for key in ("hp", "max_hp", "mp", "san", "san_max", "stats", "skills", "derived", "habit_fear", "cash", "assets", "spending_level", "living_standard", "economy_hard_times"):
        if key not in incoming:
            continue
        if incoming[key] != current.get(key):
            raise ValueError("存档不能直接改生命、魔法、理智、属性或技能。这些数字只在建卡时记入，或由规则回合写回。")
    _reject_background_edits(current, incoming)


def _reject_background_edits(current: dict, incoming: dict) -> None:
    if "key_connection" in incoming and _blank_text(incoming.get("key_connection")) != _blank_text(current.get("key_connection")):
        raise ValueError("关键连接只能在幕间背景编辑或自救里改。")
    if "key_connection_entry_id" in incoming and _blank_text(incoming.get("key_connection_entry_id")) != _blank_text(current.get("key_connection_entry_id")):
        raise ValueError("关键连接只能在幕间背景编辑或自救里改。")
    if "background_entries" in incoming:
        _reject_locked_entry_change(current.get("background_entries"), incoming.get("background_entries"))
    if "tomes" in incoming and normalize_tomes(incoming.get("tomes")) != normalize_tomes(current.get("tomes")):
        raise ValueError("存档不能改神话书进度。")
    if "spells" in incoming and _spell_names(incoming.get("spells")) != _spell_names(current.get("spells")):
        raise ValueError("存档不能改已学法术。")
    if "tome_study_active" in incoming and _blank_text(incoming.get("tome_study_active")) != _blank_text(current.get("tome_study_active")):
        raise ValueError("存档不能改正在研究的神话书。")
    for key, label in (("phobias", "恐惧"), ("manias", "躁狂")):
        if key not in incoming:
            continue
        current_rows = _clean_symptom_list(current.get(key) if isinstance(current.get(key), list) else [])
        incoming_rows = _clean_symptom_list(incoming.get(key) if isinstance(incoming.get(key), list) else [])
        if incoming_rows != current_rows:
            raise ValueError(f"{label}不能在保存备注时删除。请使用精神分析消除。")


def _reject_locked_entry_change(current_raw: object, incoming_raw: object) -> None:
    current_rows = normalize_entries(current_raw)
    incoming_rows = normalize_entries(incoming_raw if isinstance(incoming_raw, list) else [])
    incoming_by_id = {item["id"]: item for item in incoming_rows}
    for entry in current_rows:
        if not entry["locked"] and entry["source"] != "keeper":
            continue
        found = incoming_by_id.get(entry["id"])
        if found is None or found["text"] != entry["text"] or found["category"] != entry["category"] or not found["locked"]:
            raise ValueError("存档不能改锁定的背景，也不能删掉守秘人条目。")


def _ensure_skill(investigator: dict, label: str, total: int) -> None:
    skills = investigator.get("skills")
    if not isinstance(skills, list):
        skills = []
        investigator["skills"] = skills
    for skill in skills:
        if isinstance(skill, dict) and (skill.get("label") == label or skill.get("name") == label):
            skill["name"] = label
            skill["label"] = label
            skill["total"] = total
            return
    skills.append({"name": label, "label": label, "total": total})


def _spell_names(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    found = []
    for item in raw:
        if isinstance(item, str) and item.strip() and item.strip() not in found:
            found.append(item.strip()[:40])
    return found


def _blank_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _investigator(raw: object) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("investigator 必须是对象")
    hp = _nonneg(raw.get("hp", 0), "hp")
    max_hp = _nonneg(raw.get("max_hp", hp), "max_hp")
    if hp > max_hp:
        raise ValueError("当前生命不能高于最大生命")
    name = _text(raw.get("name") or "未名调查员", 80) or "未名调查员"
    data = {
        "id": _text(raw.get("id") or name, 80) or name,
        "name": name,
        "age": raw.get("age") if isinstance(raw.get("age"), int) and not isinstance(raw.get("age"), bool) else None,
        "stats": raw.get("stats") if isinstance(raw.get("stats"), dict) else {},
        "derived": raw.get("derived") if isinstance(raw.get("derived"), dict) else {},
        "skills": raw.get("skills") if isinstance(raw.get("skills"), list) else [],
        "hp": hp,
        "max_hp": max_hp,
        "mp": _nonneg(raw.get("mp", 0), "mp"),
        "san": _nonneg(raw.get("san", 0), "san"),
    }
    if "bout_rounds" in raw:
        rounds = raw.get("bout_rounds")
        if rounds is None:
            data["bout_rounds"] = None
        elif isinstance(rounds, int) and not isinstance(rounds, bool) and rounds >= 0:
            data["bout_rounds"] = rounds
        else:
            raise ValueError("bout_rounds 须为非负整数或空")
    if "underlying_insanity" in raw:
        data["underlying_insanity"] = bool(raw.get("underlying_insanity"))
    if "key_connection" in raw:
        raw_key = raw.get("key_connection")
        data["key_connection"] = raw_key.strip() if isinstance(raw_key, str) and raw_key.strip() else None
    if "key_connection_entry_id" in raw:
        raw_id = raw.get("key_connection_entry_id")
        data["key_connection_entry_id"] = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else None
    if isinstance(raw.get("background_entries"), list):
        data["background_entries"] = normalize_entries(raw["background_entries"])
    if isinstance(raw.get("san_max"), int) and not isinstance(raw.get("san_max"), bool) and raw["san_max"] >= 0:
        data["san_max"] = raw["san_max"]
    if isinstance(raw.get("tomes"), list):
        data["tomes"] = normalize_tomes(raw["tomes"])
    if "tome_study_active" in raw:
        active = raw.get("tome_study_active")
        data["tome_study_active"] = active.strip() if isinstance(active, str) and active.strip() else None
    if isinstance(raw.get("spells"), list):
        data["spells"] = _spell_names(raw["spells"])
    if isinstance(raw.get("background_anchor"), str) and raw["background_anchor"].strip():
        data["background_anchor"] = raw["background_anchor"].strip()
    if "treatment_blocked_next" in raw:
        data["treatment_blocked_next"] = bool(raw.get("treatment_blocked_next"))
    if isinstance(raw.get("treatment_care"), str) and raw["treatment_care"].strip():
        data["treatment_care"] = raw["treatment_care"].strip()
    if isinstance(raw.get("habit_fear"), list):
        data["habit_fear"] = normalize_habit_fear(raw["habit_fear"])
    for key in ("cash", "assets", "spending_level"):
        if key in raw:
            data[key] = _money(raw.get(key), key)
    if isinstance(raw.get("living_standard"), str) and raw["living_standard"].strip():
        data["living_standard"] = raw["living_standard"].strip()
    if raw.get("economy_hard_times") is True:
        data["economy_hard_times"] = True
    if isinstance(raw.get("skill_marks"), list):
        marks: list[str] = []
        for item in raw["skill_marks"]:
            if isinstance(item, str):
                marks = add_mark(marks, item)
        data["skill_marks"] = marks
    if "san_day_start" in raw:
        data["san_day_start"] = _nonneg(raw.get("san_day_start"), "san_day_start")
    if "san_lost_today" in raw:
        data["san_lost_today"] = _nonneg(raw.get("san_lost_today"), "san_lost_today")
    if isinstance(raw.get("symptom_id"), str) and raw["symptom_id"].strip():
        data["symptom_id"] = raw["symptom_id"].strip()
    for key in ("phobias", "manias"):
        if isinstance(raw.get(key), list):
            data[key] = _clean_symptom_list(raw[key])
    if "magazine" in raw:
        value = raw.get("magazine")
        data["magazine"] = None if value is None else _nonneg(value, "magazine")
    return data


def _clean_symptom_list(items: list) -> list:
    cleaned = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("id") or item.get("name")
        if not isinstance(name, str) or not name.strip() or name.strip() in seen:
            continue
        name = name.strip()
        seen.add(name)
        entry = {"id": name, "summary": item["summary"].strip() if isinstance(item.get("summary"), str) and item["summary"].strip() else name}
        if isinstance(item.get("latin"), str) and item["latin"].strip():
            entry["latin"] = item["latin"].strip()
        cleaned.append(entry)
    return cleaned


def _encounter(value: object) -> dict:
    """只记遭遇名单快照与日程，不改调查员生命。"""
    if not isinstance(value, dict):
        raise ValueError("encounter 必须是对象")
    foes = value.get("foes") or []
    if not isinstance(foes, list) or len(foes) > 8:
        raise ValueError("遭遇名单最多 8 个")
    cleaned = []
    for row in foes:
        if not isinstance(row, dict):
            raise ValueError("遭遇名单里的敌人必须是对象")
        cleaned.append(_encounter_foe(row))
    result: dict = {"foes": cleaned, "notes": _text(value.get("notes") or "", 500)}
    round_ = value.get("round")
    if isinstance(round_, int) and not isinstance(round_, bool) and round_ >= 1:
        result["round"] = round_
    order = value.get("order")
    if isinstance(order, list):
        result["order"] = [str(item).strip()[:40] for item in order if isinstance(item, str) and item.strip()]
    active_index = value.get("active_index")
    if isinstance(active_index, int) and not isinstance(active_index, bool):
        result["active_index"] = max(0, active_index)
    combatants = value.get("combatants")
    if isinstance(combatants, list):
        result["combatants"] = [_encounter_combatant(row) for row in combatants if isinstance(row, dict)]
    return result


def _encounter_foe(row: dict) -> dict:
    db = row.get("db") if isinstance(row.get("db"), dict) else {"dice": 0, "sides": 0, "flat": 0}
    return {
        "id": _text(row.get("id"), 40),
        "template": _text(row.get("template") or row.get("id"), 40),
        "name": _text(row.get("name") or row.get("id"), 40),
        "hp": _nonneg(int(row.get("hp") or 0), "hp") if not isinstance(row.get("hp"), bool) else _nonneg(0, "hp"),
        "max_hp": _nonneg(int(row.get("max_hp") or row.get("hp") or 0), "max_hp"),
        "dex": _nonneg(int(row.get("dex") or 0), "dex"),
        "con": _nonneg(int(row.get("con") or 0), "con"),
        "str": _nonneg(int(row.get("str") or 0), "str"),
        "pow": _nonneg(int(row.get("pow") or 0), "pow"),
        "fight": _nonneg(int(row.get("fight") or 0), "fight"),
        "dodge": _nonneg(int(row.get("dodge") or 0), "dodge"),
        "shoot": _nonneg(int(row.get("shoot") or 0), "shoot"),
        "damage": _text(row.get("damage") or "1D3", 20),
        "build": int(row.get("build") or 0),
        "armor": _nonneg(int(row.get("armor") or 0), "armor"),
        "firearm_damage_half": bool(row.get("firearm_damage_half")),
        "impaling": bool(row.get("impaling")),
        "auto": True,
        "attacks_per_round": _nonneg(int(row.get("attacks_per_round") or 1), "attacks_per_round"),
        "db": {
            "dice": int(db.get("dice") or 0),
            "sides": int(db.get("sides") or 0),
            "flat": int(db.get("flat") or 0),
        },
        "san_loss": _text(row.get("san_loss") or "", 20),
        "kp_note": _text(row.get("kp_note") or "", 200),
    }


def _encounter_combatant(row: dict) -> dict:
    """只保留排序与生死判断需要的字段。"""
    db = row.get("db") if isinstance(row.get("db"), dict) else {"dice": 0, "sides": 0, "flat": 0}
    hp = row.get("hp")
    max_hp = row.get("max_hp")
    return {
        "id": _text(row.get("id"), 40) or _text(row.get("template"), 40) or "敌人",
        "dex": _nonneg(int(row.get("dex") or 0), "dex"),
        "fight": _nonneg(int(row.get("fight") or 0), "fight"),
        "firearm_ready": bool(row.get("firearm_ready")),
        "dead": bool(row.get("dead")),
        "hp": _nonneg(int(hp) if isinstance(hp, (int, float)) and not isinstance(hp, bool) else 0, "hp"),
        "max_hp": _nonneg(int(max_hp) if isinstance(max_hp, (int, float)) and not isinstance(max_hp, bool) else (int(hp) if isinstance(hp, (int, float)) and not isinstance(hp, bool) else 0), "max_hp"),
        "db": {
            "dice": int(db.get("dice") or 0),
            "sides": int(db.get("sides") or 0),
            "flat": int(db.get("flat") or 0),
        },
    }


def _money(value: object, label: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"{label} 必须是非负数字")
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} 必须是非负整数")
    return value


def _text(value: object, limit: int) -> str:
    return str(value or "").strip()[:limit]


def _known_scenario(value: object) -> str | None:
    if value is None or value == "":
        return None
    text = _text(value, 80)
    if not text:
        return None
    require_scenario(text)
    return text


def require_owner(document: dict, user_id: str | None) -> None:
    """无主会话保持原样。有主时，未登录 401，别人 403。不改生命。"""
    owner = _owner_id(document.get("owner_id"))
    if not owner:
        return
    if not user_id:
        raise SessionDenied(401, "这个会话需要登录后才能使用")
    if user_id != owner:
        raise SessionDenied(403, "这不是你的会话")


def _owner_id(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or not _ID.fullmatch(text):
        return None
    return text


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _path(session_id: str) -> Path:
    _valid_id(session_id)
    return sessions_dir() / f"{session_id}.json"


def _valid_id(session_id: str) -> str:
    if not isinstance(session_id, str) or not _ID.fullmatch(session_id):
        raise SessionNotFound(str(session_id))
    return session_id


def _mysql_on() -> bool:
    from app.db.mysql import using_mysql

    return using_mysql()


def _load_documents() -> list[dict]:
    if _mysql_on():
        from app.db.mysql import load_all_sessions

        try:
            return load_all_sessions()
        except Exception:
            pass
    folder = sessions_dir()
    if not folder.is_dir():
        return []
    documents = []
    for path in folder.glob("*.json"):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if isinstance(document, dict):
            documents.append(document)
    return documents


def _write(document: dict) -> None:
    if _mysql_on():
        from app.db.mysql import save_session

        try:
            save_session(document)
            return
        except Exception:
            pass
    folder = sessions_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = _path(document["id"])
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
