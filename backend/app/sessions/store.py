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
    left = data.get("magazine_left")
    if isinstance(left, int) and not isinstance(left, bool) and left >= 0:
        investigator["magazine"] = left
    rounds = data.get("bout_rounds")
    if isinstance(rounds, int) and not isinstance(rounds, bool) and rounds >= 0:
        investigator["bout_rounds"] = rounds
    _apply_symptoms(investigator, data)
    _apply_combat_status(document, data)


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
    if not maneuver or maneuver.get("applied") is not True:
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
        if isinstance(current.get("disadvantage_mode"), str):
            investigator["disadvantage_mode"] = current["disadvantage_mode"]
        if isinstance(characteristic, str) and characteristic in current:
            stats = investigator.get("stats")
            if not isinstance(stats, dict):
                stats = {}
                investigator["stats"] = stats
            stats[characteristic.upper()] = current[characteristic]
    document["combat_status"] = board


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
    for key in ("hp", "max_hp", "mp", "san", "stats", "skills", "derived"):
        if key not in incoming:
            continue
        if incoming[key] != current.get(key):
            raise ValueError("存档不能直接改生命、魔法、理智、属性或技能。这些数字只在建卡时记入，或由规则回合写回。")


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
    if isinstance(raw.get("background_anchor"), str) and raw["background_anchor"].strip():
        data["background_anchor"] = raw["background_anchor"].strip()
    if "treatment_blocked_next" in raw:
        data["treatment_blocked_next"] = bool(raw.get("treatment_blocked_next"))
    if isinstance(raw.get("treatment_care"), str) and raw["treatment_care"].strip():
        data["treatment_care"] = raw["treatment_care"].strip()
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
