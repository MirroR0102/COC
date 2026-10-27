"""神话典籍的泛读、精读和学法术。对照 keeper/09「阅读魔法书」和 keeper/11 凡例。

只内置两本样例，用来钉死哈维例和短测。其它书由请求带上同等字段。
不抄第十一章全书，也不做施法。
同一时段只研究一本。已泛读的书不能再拿一次泛读点数。
相信者自动失去书上的理智，不再另做理智检定。不信者仍加神话、仍降最大理智，但不掷这次理智损失。
"""
from __future__ import annotations

import random

from app.rules.development import add_mark
from app.rules.dice import roll_formula, skill_check
from app.rules.skills import CREDIT, MYTHOS

_DIFFICULTY = {
    "regular": "常规",
    "hard": "困难",
    "extreme": "极难",
    "常规": "常规",
    "困难": "困难",
    "极难": "极难",
}
_IBON = "ibon_en_incomplete"
_AZATHOTH = "azathoth_and_others"


def builtin_tome(tome_id: str | None) -> dict | None:
    if tome_id == _IBON:
        return {
            "tome_id": _IBON,
            "title": "伊波恩之书（英文残本）",
            "language": "英语",
            "san_loss": "2D4",
            "cmi": 3,
            "cmf": 8,
            "mythos_rating": 33,
            "study_weeks": 32,
            "spell_hints": ["时空门创建术", "刀具附魔术"],
        }
    if tome_id == _AZATHOTH:
        return {
            "tome_id": _AZATHOTH,
            "title": "阿撒托斯及其他",
            "language": "英语",
            "san_loss": "1D4",
            "cmi": 1,
            "cmf": 3,
            "mythos_rating": 12,
            "study_weeks": 1,
            "spell_hints": [],
        }
    return None


def normalize_tomes(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    cleaned = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            book = describe_tome(item)
        except ValueError:
            continue
        if book["tome_id"] in seen:
            continue
        seen.add(book["tome_id"])
        book["skimmed"] = item.get("skimmed") is True
        study_count = item.get("study_count")
        book["study_count"] = study_count if isinstance(study_count, int) and not isinstance(study_count, bool) and study_count >= 0 else 0
        cleaned.append(book)
    return cleaned


def describe_tome(spec: dict | None, tome_id: str | None = None) -> dict:
    raw = dict(spec or {})
    chosen = tome_id or raw.get("tome_id")
    if not isinstance(chosen, str) or not chosen.strip():
        raise ValueError("要指定一本神话书")
    chosen = chosen.strip()
    sample = builtin_tome(chosen)
    if sample:
        return {**sample, "skimmed": False, "study_count": 0}
    title = _text(raw.get("title"), "书名")
    language = raw.get("language").strip() if isinstance(raw.get("language"), str) else ""
    san_loss = raw.get("san_loss")
    if not isinstance(san_loss, str) or not san_loss.strip():
        raise ValueError("神话书需要理智损失骰式")
    roll_formula(san_loss, maximize=True)
    cmi = _nonneg(raw.get("cmi"), "泛读点数")
    cmf = _nonneg(raw.get("cmf"), "精读点数")
    rating = _nonneg(raw.get("mythos_rating"), "神话等级")
    if rating > 100:
        raise ValueError("神话等级不能超过 100")
    weeks = _nonneg(raw.get("study_weeks"), "精读周数")
    if weeks < 1:
        raise ValueError("精读周数至少为一周")
    hints = raw.get("spell_hints") or []
    return {
        "tome_id": chosen,
        "title": title,
        "language": language,
        "san_loss": san_loss.strip().upper().replace(" ", ""),
        "cmi": cmi,
        "cmf": cmf,
        "mythos_rating": rating,
        "study_weeks": weeks,
        "spell_hints": _hints(hints),
        "skimmed": False,
        "study_count": 0,
    }


def apply_mythos_gain(
    mythos: int,
    san: int,
    san_max: int | None,
    gain: int,
    san_loss_roll: int,
    believer: bool,
) -> dict:
    """加上神话点数，并按 99 减新神话值收紧最大理智。"""
    before = _nonneg(mythos, "克苏鲁神话")
    current = _nonneg(san, "当前理智")
    cap = 99 if san_max is None else _nonneg(san_max, "最大理智")
    added = _nonneg(gain, "神话增长")
    loss = _nonneg(san_loss_roll, "理智损失")
    updated = min(99, before + added)
    maximum = min(cap, max(0, 99 - updated))
    if believer:
        current = max(0, current - loss)
    if current > maximum:
        current = maximum
    return {
        "mythos_before": before,
        "mythos": updated,
        "mythos_delta": updated - before,
        "san": current,
        "san_loss": loss if believer else 0,
        "san_max": maximum,
        "believer": bool(believer),
    }


def resolve_tome_skim(
    *,
    tome: dict | None = None,
    tome_id: str | None = None,
    tomes: object = None,
    tome_study_active: str | None = None,
    mythos: int = 0,
    san: int = 0,
    san_max: int | None = None,
    language_value: int | None = None,
    roll: int | None = None,
    read_difficulty: str = "hard",
    skip_read_check: bool = False,
    believer: bool = True,
    abandon: bool = False,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    book, rows, active = _open(tome, tome_id, tomes, tome_study_active, abandon)
    if book["skimmed"]:
        raise ValueError("这本书已经泛读过，不能再拿泛读点数。")
    difficulty = _difficulty(read_difficulty)
    level = None
    if not skip_read_check and book["language"]:
        if language_value is None:
            raise ValueError("泛读需要语言技能值")
        if roll is None:
            return _pending("阅读", language_value, difficulty, book, rows, active)
        check = skill_check(language_value, roll, difficulty)
        level = check["level"]
        if not check["success"]:
            book = {**book, "skimmed": False}
            rows = _save(rows, book)
            return _done(
                "skim",
                book,
                rows,
                book["tome_id"],
                mythos=mythos,
                san=san,
                san_max=99 if san_max is None else san_max,
                roll=roll,
                level=check["level"],
                success=False,
                reason="没有读懂。不加神话，也不失去理智。",
            )
    loss = 0 if not believer else roll_formula(book["san_loss"], rng, queue)
    gained = apply_mythos_gain(mythos, san, san_max, book["cmi"], loss, believer)
    book = {**book, "skimmed": True}
    rows = _save(rows, book)
    return _done("skim", book, rows, book["tome_id"], roll=roll, level=level, success=True, gained=gained, spell_hints=book["spell_hints"])


def resolve_tome_study(
    *,
    tome: dict | None = None,
    tome_id: str | None = None,
    tomes: object = None,
    tome_study_active: str | None = None,
    mythos: int = 0,
    san: int = 0,
    san_max: int | None = None,
    believer: bool = True,
    abandon: bool = False,
    study_pass: int | None = None,
    extra_skill_marks: list[str] | None = None,
    skill_marks: list[str] | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    book, rows, _active = _open(tome, tome_id, tomes, tome_study_active, abandon)
    if not book["skimmed"]:
        raise ValueError("要先泛读，才能精读。")
    coming = book["study_count"] + 1
    if study_pass is not None:
        if isinstance(study_pass, bool) or not isinstance(study_pass, int) or study_pass < 1:
            raise ValueError("精读轮次从 1 开始")
        if study_pass != coming:
            raise ValueError("精读轮次与这本书已经读过的次数不符")
    weeks = book["study_weeks"] * (2 ** (coming - 1))
    loss = 0 if not believer else roll_formula(book["san_loss"], rng, queue)
    gain = book["cmf"] if mythos < book["mythos_rating"] else book["cmi"]
    gained = apply_mythos_gain(mythos, san, san_max, gain, loss, believer)
    book = {**book, "study_count": book["study_count"] + 1}
    rows = _save(rows, book)
    marks = list(skill_marks or [])
    added: list[str] = []
    if book["language"]:
        marks = add_mark(marks, book["language"])
        if book["language"] in marks:
            added.append(book["language"])
    for label in extra_skill_marks or []:
        if not isinstance(label, str) or label.strip() in {MYTHOS, CREDIT}:
            continue
        before = list(marks)
        marks = add_mark(marks, label)
        if marks != before:
            added.append(label.strip())
    result = _done(
        "study",
        book,
        rows,
        book["tome_id"],
        success=True,
        gained=gained,
        weeks=weeks,
        study_pass=coming,
        skill_marks=marks,
        marks_added=added,
    )
    if not book["language"]:
        result["kp_note"] = "这本书没有写语言名，成长标记要由守秘人手动勾。精读不会自动做幕间成长。"
    return result


def resolve_learn_spell(
    *,
    tome: dict | None = None,
    tome_id: str | None = None,
    tomes: object = None,
    tome_study_active: str | None = None,
    spell_name: str = "",
    spells: object = None,
    intelligence: int | None = None,
    roll: int | None = None,
    weeks: int | None = None,
    allow_any_spell: bool = False,
    san: int = 0,
    san_max: int | None = None,
    mythos: int = 0,
    abandon: bool = False,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    book, rows, active = _open(tome, tome_id, tomes, tome_study_active, abandon)
    if not book["skimmed"]:
        raise ValueError("要先泛读，才能从这本书学法术。")
    name = spell_name.strip() if isinstance(spell_name, str) else ""
    if not name:
        raise ValueError("要指定想学的法术")
    if not allow_any_spell and name not in book["spell_hints"]:
        raise ValueError("泛读没有提示这本书里有这个法术。")
    if intelligence is None:
        raise ValueError("学法术需要智力")
    if roll is None:
        return _pending("学法术", intelligence, "困难", book, rows, active, spell_name=name)
    check = skill_check(intelligence, roll, "困难")
    spent = weeks if isinstance(weeks, int) and not isinstance(weeks, bool) and weeks > 0 else roll_formula("2D6", rng, queue)
    known = _spells(spells)
    learned = False
    if check["success"] and name not in known:
        known.append(name)
        learned = True
    held_max = 99 if san_max is None else san_max
    return _done(
        "learn",
        book,
        rows,
        book["tome_id"],
        success=bool(check["success"]),
        roll=roll,
        level=check["level"],
        spell_name=name,
        spells=known,
        learned=learned,
        weeks=spent,
        mythos=mythos,
        san=san,
        san_max=held_max,
        reason="" if check["success"] else "没有学会。学习法术不失去理智。",
    )


def resolve_tome_reference(
    *,
    tome: dict | None = None,
    tome_id: str | None = None,
    tomes: object = None,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """已精读后拿书检索。不改神话和理智。"""
    book, rows = _stored(tome, tome_id, tomes)
    if book["study_count"] < 1:
        raise ValueError("要先精读一次，才能拿这本书检索。")
    if roll is None:
        return {"pending": {"kind": "神话检索", "value": book["mythos_rating"], "tome_id": book["tome_id"]}, "tomes": rows}
    hours = roll_formula("1D4", rng, queue)
    found = 1 <= roll <= book["mythos_rating"]
    return {
        "pending": None,
        "op": "reference",
        "tome_id": book["tome_id"],
        "title": book["title"],
        "roll": roll,
        "found": found,
        "hours": hours,
        "mythos_rating": book["mythos_rating"],
        "tomes": rows,
    }


def _open(tome, tome_id, tomes, active, abandon: bool):
    book, rows = _stored(tome, tome_id, tomes)
    current = active.strip() if isinstance(active, str) and active.strip() else None
    if current and current != book["tome_id"] and not abandon:
        raise ValueError("同一时段只能研究一本。")
    if abandon:
        current = None
    return book, rows, current


def _stored(tome, tome_id, tomes) -> tuple[dict, list[dict]]:
    rows = normalize_tomes(tomes)
    spec = tome if isinstance(tome, dict) else {}
    if tome_id and "tome_id" not in spec:
        spec = {**spec, "tome_id": tome_id}
    incoming = describe_tome(spec)
    for row in rows:
        if row["tome_id"] == incoming["tome_id"]:
            return row, rows
    return incoming, rows


def _save(rows: list[dict], book: dict) -> list[dict]:
    kept = [item for item in rows if item["tome_id"] != book["tome_id"]]
    kept.append(book)
    return kept


def _pending(kind: str, value: int, difficulty: str, book: dict, rows: list[dict], active: str | None, spell_name: str = "") -> dict:
    pending = {"kind": kind, "value": value, "difficulty": difficulty, "tome_id": book["tome_id"], "title": book["title"]}
    if spell_name:
        pending["spell_name"] = spell_name
    return {
        "pending": pending,
        "tomes": rows,
        "tome_study_active": active,
        "tome_id": book["tome_id"],
    }


def _done(op: str, book: dict, rows: list[dict], active: str, **extra) -> dict:
    gained = extra.pop("gained", None)
    body = {
        "pending": None,
        "op": op,
        "tome_id": book["tome_id"],
        "title": book["title"],
        "tomes": rows,
        "tome_study_active": active,
        "skimmed": book["skimmed"],
        "study_count": book["study_count"],
        "spell_hints": list(book["spell_hints"]),
        "success": extra.pop("success", True),
        "roll": extra.pop("roll", None),
        "level": extra.pop("level", None),
        "reason": extra.pop("reason", ""),
        "skill_mark": None,
    }
    if gained:
        body.update(gained)
    else:
        body["mythos"] = extra.pop("mythos", None)
        body["san"] = extra.pop("san", None)
        body["san_max"] = extra.pop("san_max", None)
        body["mythos_delta"] = 0
        body["san_loss"] = 0
    body.update(extra)
    if "kp_note" not in body:
        body["kp_note"] = "这里不施法，也不把整章书目写进规则。"
    return body


def _difficulty(name: str) -> str:
    if name not in _DIFFICULTY:
        raise ValueError("阅读难度只能是常规、困难或极难")
    return _DIFFICULTY[name]


def _hints(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    hints = []
    for item in raw:
        if isinstance(item, str) and item.strip() and item.strip() not in hints:
            hints.append(item.strip()[:40])
        if len(hints) >= 20:
            break
    return hints


def _spells(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    found = []
    for item in raw:
        if isinstance(item, str) and item.strip() and item.strip() not in found:
            found.append(item.strip()[:40])
    return found


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"神话书需要{label}")
    return value.strip()[:80]


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value
