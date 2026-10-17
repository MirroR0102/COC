"""本职技能点与兴趣技能点。

对照 keeper/03 的 3.3，以及 investigator/04 的职业表、keeper/04 的技能底值。
点数加在底值上。没花掉的点数不保留。信用评级必须落在职业给出的范围内。
创建时不能把点数投入克苏鲁神话。这里不掷骰。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.rules.occupations_data import OCCUPATIONS
from app.rules.skills import (
    CREDIT,
    DODGE,
    GROUPS,
    MYTHOS,
    OWN_LANGUAGE,
    SKILL_CAP,
    SOCIAL,
    SkillRef,
    base_value,
    canon_name,
    canon_specialty,
    parse_skill_ref,
    sheet_values,
)

_STATS = ("STR", "CON", "SIZ", "DEX", "APP", "INT", "POW", "EDU")


@dataclass
class _Slot:
    kind: str
    name: str | None = None
    specialty: str | None = None
    count: int = 1
    options: tuple["_Slot", ...] = ()


@dataclass
class _Bound:
    slot: _Slot
    skills: list[SkillRef] = field(default_factory=list)
    chosen: _Slot | None = None


def list_occupations(source: str | None = None) -> list[dict]:
    rows = OCCUPATIONS
    if source is not None:
        rows = tuple(row for row in rows if row["source"] == source)
    return [_public(row) for row in rows]


def allocate_skills(
    occupation: str,
    stats: dict,
    occupation_points: dict | None = None,
    interest_points: dict | None = None,
    choice: str | None = None,
) -> dict:
    """分配本职技能点与兴趣点。非法点数抛出 ValueError，未花完的点数记入 unspent。"""
    sheet = _stats(stats)
    job = _find(occupation)
    occ_pool = _pool(job["formula"], sheet, choice)
    interest_pool = sheet["INT"] * 2
    occ_spend = _points(occupation_points or {}, "本职")
    interest_spend = _points(interest_points or {}, "兴趣")
    _reject_mythos(occ_spend)
    _reject_mythos(interest_spend)
    occ_total = sum(occ_spend.values())
    interest_total = sum(interest_spend.values())
    if occ_total > occ_pool:
        raise ValueError(f"本职技能点花了 {occ_total}，上限是 {occ_pool}")
    if interest_total > interest_pool:
        raise ValueError(f"兴趣技能点花了 {interest_total}，上限是 {interest_pool}")

    bounds = [_Bound(_decode(token)) for token in job["slots"]]
    for skill in occ_spend:
        if skill.name == CREDIT:
            continue
        _bind(bounds, skill)

    combined: dict[tuple, dict] = {}
    for skill, points in occ_spend.items():
        row = combined.setdefault((skill.name, skill.specialty), {"skill": skill, "occupation": 0, "interest": 0})
        row["occupation"] += points
    for skill, points in interest_spend.items():
        row = combined.setdefault((skill.name, skill.specialty), {"skill": skill, "occupation": 0, "interest": 0})
        row["interest"] += points

    for anchor in (
        SkillRef(OWN_LANGUAGE),
        SkillRef(DODGE),
        SkillRef(CREDIT),
    ):
        combined.setdefault((anchor.name, None), {"skill": anchor, "occupation": 0, "interest": 0})

    skills = []
    credit_total = 0
    for row in combined.values():
        skill = row["skill"]
        base = base_value(skill, sheet)
        total = base + row["occupation"] + row["interest"]
        if total > SKILL_CAP:
            raise ValueError(f"{skill.label} 合计 {total}，建卡不能超过 {SKILL_CAP}")
        graded = sheet_values(total)
        if skill.name == CREDIT:
            credit_total = total
        skills.append(
            {
                "name": skill.name,
                "specialty": skill.specialty,
                "label": skill.label,
                "base": base,
                "occupation": row["occupation"],
                "interest": row["interest"],
                **graded,
            }
        )
    low, high = job["credit"]
    if credit_total < low or credit_total > high:
        raise ValueError(f"信用评级 {credit_total} 不在本职业范围 {low}–{high}")
    skills.sort(key=lambda item: item["label"])
    return {
        "id": job["id"],
        "name": job["name"],
        "source": job["source"],
        "formula": job["formula"],
        "choice": choice,
        "occupation_pool": occ_pool,
        "interest_pool": interest_pool,
        "occupation_spent": occ_total,
        "interest_spent": interest_total,
        "occupation_unspent": occ_pool - occ_total,
        "interest_unspent": interest_pool - interest_total,
        "credit": credit_total,
        "credit_range": [low, high],
        "skills": skills,
    }


def _public(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "source": row["source"],
        "formula": row["formula"],
        "credit": list(row["credit"]),
        "slots": list(row["slots"]),
    }


def _find(occupation: str) -> dict:
    text = occupation.strip()
    for row in OCCUPATIONS:
        if row["id"] == text:
            return row
    named = [row for row in OCCUPATIONS if row["name"] == text]
    if len(named) == 1:
        return named[0]
    if len(named) > 1:
        ids = "、".join(row["id"] for row in named)
        raise ValueError(f"职业「{text}」有多条，请用 id：{ids}")
    raise ValueError(f"没有这个职业：{occupation}")


def _stats(stats: dict) -> dict:
    if not isinstance(stats, dict):
        raise ValueError("属性须是 STR 到 EDU 的整数")
    sheet = {}
    for key in _STATS:
        value = stats.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"属性 {key} 须为整数")
        sheet[key] = value
    return sheet


def _pool(formula: str, stats: dict, choice: str | None) -> int:
    total = 0
    for term in formula.split("+"):
        stat, multiplier = term.split("*")
        factor = int(multiplier)
        if "|" in stat:
            options = stat.split("|")
            if choice not in options:
                names = "、".join(options)
                raise ValueError(f"这个职业的本职技能点要在 {names} 里选一项")
            total += stats[choice] * factor
        else:
            total += stats[stat] * factor
    return total


def _points(raw: dict, label: str) -> dict[SkillRef, int]:
    if not isinstance(raw, dict):
        raise ValueError(f"{label}技能点须是技能到点数的映射")
    spent: dict[SkillRef, int] = {}
    for name, points in raw.items():
        if isinstance(points, bool) or not isinstance(points, int):
            raise ValueError(f"{name} 的点数须为整数")
        if points < 0:
            raise ValueError(f"{name} 的点数不能为负")
        if points == 0:
            continue
        skill = parse_skill_ref(str(name))
        spent[skill] = spent.get(skill, 0) + points
    return spent


def _reject_mythos(spent: dict[SkillRef, int]) -> None:
    for skill in spent:
        if skill.name == MYTHOS:
            raise ValueError("创建调查员时不能把点数投入克苏鲁神话")


def _bind(bounds: list[_Bound], skill: SkillRef) -> None:
    ranked: list[tuple[int, int, _Bound]] = []
    for index, bound in enumerate(bounds):
        rank = _rank(bound, skill)
        if rank is not None:
            ranked.append((rank, index, bound))
    if not ranked:
        raise ValueError(f"本职技能点不能投入{skill.label}")
    ranked.sort()
    winner = ranked[0][2]
    if not any(_same(existing, skill) for existing in winner.skills):
        if winner.slot.kind == "one" and winner.chosen is None:
            winner.chosen = next(option for option in winner.slot.options if _option_accepts(option, skill, []))
        winner.skills.append(skill)


def _rank(bound: _Bound, skill: SkillRef) -> int | None:
    if not _accepts(bound, skill):
        return None
    if any(_same(existing, skill) for existing in bound.skills):
        return 0
    slot = bound.slot
    if slot.kind == "skill":
        return 1
    if slot.kind == "group" and slot.specialty:
        return 2
    if slot.kind == "one" and not bound.skills:
        return 3
    if slot.kind == "pick":
        return 4
    if slot.kind == "group":
        return 5
    if slot.kind == "social":
        return 6
    if slot.kind == "free":
        return 8
    return 7


def _accepts(bound: _Bound, skill: SkillRef) -> bool:
    slot = bound.slot
    if slot.kind == "one":
        option = bound.chosen
        if option is None:
            return any(_option_accepts(item, skill, []) for item in slot.options)
        return _option_accepts(option, skill, bound.skills)
    if slot.kind == "pick":
        if not any(_option_accepts(item, skill, []) for item in slot.options):
            return False
        return _within_count(bound.skills, skill, slot.count)
    if slot.kind == "skill":
        return skill.specialty is None and skill.name == slot.name and _within_count(bound.skills, skill, 1)
    if slot.kind == "group":
        return _group_accepts(slot, skill, bound.skills)
    if slot.kind == "social":
        if skill.specialty is not None or skill.name not in SOCIAL:
            return False
        return _within_count(bound.skills, skill, slot.count)
    if slot.kind == "free":
        if skill.name == MYTHOS:
            return False
        return _within_count(bound.skills, skill, slot.count)
    return False


def _option_accepts(option: _Slot, skill: SkillRef, already: list[SkillRef]) -> bool:
    if option.kind == "skill":
        return skill.specialty is None and skill.name == option.name
    if option.kind == "group":
        return _group_accepts(option, skill, already)
    return False


def _group_accepts(slot: _Slot, skill: SkillRef, already: list[SkillRef]) -> bool:
    if skill.name != slot.name or not skill.specialty:
        return False
    if slot.specialty is not None:
        return skill.specialty == slot.specialty and _within_count(already, skill, 1)
    return _within_count(already, skill, slot.count)


def _within_count(already: list[SkillRef], skill: SkillRef, count: int) -> bool:
    if any(_same(existing, skill) for existing in already):
        return True
    distinct = {(item.name, item.specialty) for item in already}
    return len(distinct) < count


def _same(left: SkillRef, right: SkillRef) -> bool:
    return left.name == right.name and left.specialty == right.specialty


def _decode(token: str) -> _Slot:
    if token.startswith("social*"):
        return _Slot("social", count=int(token.split("*", 1)[1]))
    if token.startswith("free*"):
        return _Slot("free", count=int(token.split("*", 1)[1]))
    if token.startswith("one:"):
        return _Slot("one", options=tuple(_decode(part) for part in token[4:].split("|")))
    if token.startswith("pick"):
        count_text, rest = token.split(":", 1)
        return _Slot("pick", count=int(count_text[4:]), options=tuple(_decode(part) for part in rest.split("|")))
    if "~" in token:
        name, specialty = token.split("~", 1)
        group = canon_name(name)
        return _Slot("group", name=group, specialty=canon_specialty(group, specialty))
    if "*" in token:
        name, count = token.split("*", 1)
        return _Slot("group", name=canon_name(name), count=int(count))
    name = canon_name(token)
    if name in GROUPS:
        count = 8 if name in {"格斗", "射击"} else 1
        return _Slot("group", name=name, count=count)
    return _Slot("skill", name=name)
