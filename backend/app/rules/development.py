"""幕间成长：成长标记与技能成长检定。

对照 keeper/05 §5.11 与附录「调查员幕间成长」。
玩家的百分骰由调用方给出。1D10 和跨过 90 的 2D6 由本模块掷。
克苏鲁神话和信用评级不标记、也不成长。建卡上限仍是 99，这里允许超过 100。
"""
from __future__ import annotations

import random

from app.rules.dice import draw
from app.rules.skills import CREDIT, MYTHOS

KP_NOTE = "条文还有其他幕间活动，未实现。"
_BLOCKED = {MYTHOS, CREDIT}


def eligible_for_mark(
    skill_label: str,
    *,
    success: bool,
    net_bonus: int,
    opposed_won: bool,
    used_luck: bool = False,
) -> bool:
    """成功、没有净奖励、对抗时必须是胜者，才可以勾一个标记。"""
    if not _label(skill_label) or _blocked(skill_label):
        return False
    if not success or used_luck or not opposed_won:
        return False
    if isinstance(net_bonus, bool) or not isinstance(net_bonus, int):
        raise ValueError("净奖励须为整数")
    return net_bonus <= 0


def add_mark(marks: list[str], skill_label: str) -> list[str]:
    """同一技能只留一个标记。神话和信用原样返回，不加。"""
    current = []
    for item in marks:
        name = _label(item)
        if name and name not in current and not _blocked(name):
            current.append(name)
    name = _label(skill_label)
    if not name or _blocked(name) or name in current:
        return current
    return [*current, name]


def resolve_improvement_check(skill_value: int, roll: int) -> dict:
    """出目高于技能，或出目大于 95，才改善。这里不掷 1D10。"""
    value = _skill_value(skill_value)
    face = _percentile(roll)
    return {"skill_value": value, "roll": face, "improved": face > value or face > 95}


def apply_skill_gain(skill_value: int, gain_1d10: int) -> dict:
    """把已经掷出的 1D10 加到技能上。从 90 以下跨到 90 及以上时记下自信奖励。"""
    value = _skill_value(skill_value)
    if isinstance(gain_1d10, bool) or not isinstance(gain_1d10, int) or not 1 <= gain_1d10 <= 10:
        raise ValueError("技能成长须为 1D10")
    total = value + gain_1d10
    return {"total": total, "gain": gain_1d10, "crossed_ninety": value < 90 <= total}


def marked_entries(entries: list | None) -> list[dict]:
    """按原顺序取出可以成长的已标记技能。"""
    return [row for row in _rows(entries) if row["marked"] and row["developable"]]


def resolve_development_phase(
    entries: list | None,
    rolls: list | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    san: int = 0,
    san_max: int = 99,
) -> dict:
    """每个标记一次玩家百分骰。缺出目只暂停，不消耗 1D10。结束后标记为空。"""
    rows = _rows(entries)
    eligible = [row for row in rows if row["marked"] and row["developable"]]
    current = _nonneg(san, "理智")
    cap = _nonneg(san_max, "理智上限")
    if eligible:
        provided = _align_rolls(rolls, len(eligible))
        if provided is None:
            return {
                "pending": {
                    "kind": "幕间成长",
                    "skills": [{"label": row["label"], "value": row["value"]} for row in eligible],
                },
                "marks": [row["label"] for row in eligible],
                "items": [],
                "san": current,
                "san_delta": 0,
            }
    else:
        provided = []
    items = []
    index = 0
    running = current
    delta = 0
    for row in rows:
        if not row["marked"]:
            continue
        if not row["developable"]:
            items.append(_skipped(row))
            continue
        face = provided[index]
        index += 1
        check = resolve_improvement_check(row["value"], face)
        if not check["improved"]:
            items.append(_checked(row, face, row["value"], 0, False, 0))
            continue
        gained = apply_skill_gain(row["value"], draw(10, rng, queue))
        san_gain = 0
        if gained["crossed_ninety"]:
            raw = draw(6, rng, queue) + draw(6, rng, queue)
            san_gain = min(raw, max(0, cap - running))
            running += san_gain
            delta += san_gain
        items.append(_checked(row, face, gained["total"], gained["gain"], True, san_gain))
    return {
        "pending": None,
        "items": items,
        "marks": [],
        "san": running,
        "san_delta": delta,
        "san_max": cap,
        "kp_note": KP_NOTE,
    }


def _rows(entries: list | None) -> list[dict]:
    if entries is None:
        return []
    if not isinstance(entries, list):
        raise ValueError("技能列表必须是数组")
    rows = []
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("技能条目必须是对象")
        label = _label(item.get("label") or item.get("name"))
        if not label:
            continue
        rows.append(
            {
                "label": label,
                "value": _skill_value(item.get("value", 0)),
                "marked": bool(item.get("marked")),
                "developable": not _blocked(label),
            }
        )
    return rows


def _align_rolls(rolls: list | None, needed: int) -> list[int] | None:
    if not isinstance(rolls, list) or len(rolls) < needed:
        return None
    provided = []
    for item in rolls[:needed]:
        provided.append(_percentile(item))
    return provided


def _checked(row: dict, roll: int, total: int, gain: int, improved: bool, san_gain: int) -> dict:
    return {
        "label": row["label"],
        "value": row["value"],
        "roll": roll,
        "improved": improved,
        "gain": gain,
        "total": total,
        "san_gain": san_gain,
        "checked": True,
        "skipped": False,
    }


def _skipped(row: dict) -> dict:
    return {
        "label": row["label"],
        "value": row["value"],
        "improved": False,
        "gain": 0,
        "total": row["value"],
        "san_gain": 0,
        "checked": False,
        "skipped": True,
    }


def _blocked(skill_label: object) -> bool:
    return _label(skill_label) in _BLOCKED


def _label(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _skill_value(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("技能值必须是非负整数")
    return value


def _percentile(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise ValueError("成长检定出目须为 1–100")
    return value


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}必须是非负整数")
    return value
