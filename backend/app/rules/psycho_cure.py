"""用精神分析消除一条恐惧或躁狂。不回复 1D3 理智，也不清掉全部症状。"""
from __future__ import annotations

import random

from app.rules.dice import draw, skill_check


def resolve_psycho_cure(
    *,
    psychoanalysis: int,
    san: int,
    target_kind: str,
    target_id: str,
    phobias: list | None = None,
    manias: list | None = None,
    psychoanalysis_roll: int | None = None,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    phase: str = "",
) -> dict:
    kind = _target_kind(target_kind)
    entry_id = target_id.strip() if isinstance(target_id, str) else ""
    if not entry_id:
        raise ValueError("要写明消除哪一条恐惧或躁狂")
    catalog = phobias if kind == "phobia" else manias
    if not _contains(catalog, entry_id):
        raise ValueError("会话里没有这一条症状")
    skill = _nonneg(psychoanalysis, "精神分析")
    current = _nonneg(san, "当前理智")
    pool = queue if queue is not None else []
    roller = rng or random.Random()
    if phase != "symptom_san" and psychoanalysis_roll is None:
        return {
            "pending": {
                "kind": "精神分析",
                "phase": "psychoanalysis",
                "value": skill,
                "goal": "remove_symptom",
                "target_kind": kind,
                "target_id": entry_id,
                "san": current,
            },
            "san": current,
            "removed": False,
            "san_gain": 0,
        }
    if phase != "symptom_san":
        checked = skill_check(skill, psychoanalysis_roll)
        if checked["level"] == "大失败":
            return _harm(current, checked, pool, roller, kind, entry_id, broken=True)
        if not checked["success"]:
            return _none(current, checked, kind, entry_id, "精神分析没有生效。")
        return {
            "pending": {
                "kind": "理智",
                "phase": "symptom_san",
                "value": current,
                "san": current,
                "psychoanalysis": skill,
                "psychoanalysis_roll": psychoanalysis_roll,
                "psychoanalysis_level": checked["level"],
                "goal": "remove_symptom",
                "target_kind": kind,
                "target_id": entry_id,
            },
            "san": current,
            "removed": False,
            "san_gain": 0,
            "psychoanalysis_roll": psychoanalysis_roll,
            "psychoanalysis_level": checked["level"],
            "psychoanalysis_success": True,
        }
    if roll is None:
        return {
            "pending": {
                "kind": "理智",
                "phase": "symptom_san",
                "value": current,
                "san": current,
                "psychoanalysis": skill,
                "psychoanalysis_roll": psychoanalysis_roll,
                "goal": "remove_symptom",
                "target_kind": kind,
                "target_id": entry_id,
            },
            "san": current,
            "removed": False,
            "san_gain": 0,
        }
    checked = skill_check(current, roll)
    if checked["level"] == "大失败":
        harmed = _harm(current, checked, pool, roller, kind, entry_id, broken=False)
        harmed["psychoanalysis_roll"] = psychoanalysis_roll
        return harmed
    if not checked["success"]:
        missed = _none(current, checked, kind, entry_id, "理智检定没有通过，症状还在。")
        missed["psychoanalysis_roll"] = psychoanalysis_roll
        return missed
    return {
        "pending": None,
        "roll": roll,
        "level": checked["level"],
        "success": True,
        "san": current,
        "san_delta": 0,
        "san_gain": 0,
        "removed": True,
        "target_kind": kind,
        "target_id": entry_id,
        "psychoanalysis_roll": psychoanalysis_roll,
        "psycho_relation_broken": False,
        "note": "两个检定都通过，这条症状删掉了。没有因此回复理智。",
    }


def _harm(current: int, checked: dict, pool: list[int], roller: random.Random, kind: str, entry_id: str, *, broken: bool) -> dict:
    loss = draw(6, roller, pool)
    left = max(0, current - loss)
    return {
        "pending": None,
        "roll": checked["roll"],
        "level": checked["level"],
        "success": False,
        "san": left,
        "san_delta": left - current,
        "san_gain": 0,
        "san_loss": current - left,
        "removed": False,
        "target_kind": kind,
        "target_id": entry_id,
        "psycho_relation_broken": broken,
        "note": "大失败，失去理智。" + ("治疗关系到此为止。" if broken else ""),
    }


def _none(current: int, checked: dict, kind: str, entry_id: str, note: str) -> dict:
    return {
        "pending": None,
        "roll": checked["roll"],
        "level": checked["level"],
        "success": False,
        "san": current,
        "san_delta": 0,
        "san_gain": 0,
        "removed": False,
        "target_kind": kind,
        "target_id": entry_id,
        "psycho_relation_broken": False,
        "note": note,
    }


def _target_kind(value: str) -> str:
    if value == "phobia":
        return "phobia"
    if value == "mania":
        return "mania"
    raise ValueError("症状种类须为恐惧或躁狂")


def _contains(items: list | None, entry_id: str) -> bool:
    if not isinstance(items, list):
        return False
    for item in items:
        if isinstance(item, dict) and item.get("id") == entry_id:
            return True
    return False


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value
