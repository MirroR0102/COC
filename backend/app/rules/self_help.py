"""幕间自救。技能成长不在这里结算。

支柱不能是恐惧、躁狂、创伤或克苏鲁神话。玩家先做理智检定。
失败失去 1 点理智；成功由引擎加 1D6，不超过上限。
动用关键连接时，这枚理智检定有 1 枚奖励骰。
"""
from __future__ import annotations

import random

from app.rules.dice import draw, roll_bonus_penalty, roll_d100, skill_check

_FORBIDDEN = ("恐惧", "躁狂", "创伤", "克苏鲁", "神话")


def anchor_forbidden(anchor: str, *, forbidden: bool = False) -> bool:
    if forbidden:
        return True
    text = anchor.strip()
    return any(mark in text for mark in _FORBIDDEN)


def resolve_self_help(
    *,
    anchor: str,
    current_san: int,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    san_max: int = 99,
    mythos: int | None = None,
    use_key_connection: bool = False,
    key_connection: str | None = None,
    underlying: bool = False,
    new_key_connection: str | None = None,
    promote_to_key_connection: bool = False,
    forbidden: bool = False,
    auto: bool = False,
) -> dict:
    text = anchor.strip() if isinstance(anchor, str) else ""
    if not text:
        raise ValueError("自救需要一条背景支柱")
    if anchor_forbidden(text, forbidden=forbidden):
        raise ValueError("恐惧、躁狂、创伤和克苏鲁神话不能当作自救支柱")
    san = _nonneg(current_san, "当前理智")
    cap = _cap(san_max, mythos)
    connection = key_connection.strip() if isinstance(key_connection, str) and key_connection.strip() else None
    if use_key_connection and connection is None:
        raise ValueError("没有关键连接可以用")
    bonus = 1 if use_key_connection else 0
    if roll is None and not auto:
        return {
            "pending": {"kind": "自救", "value": san, "bonus_dice": bonus, "penalty_dice": 0},
            "san": san,
            "success": False,
            "key_connection": connection,
            "underlying_insanity": bool(underlying),
        }
    roller = rng or random.Random()
    pool = queue if queue is not None else []
    if roll is None:
        if bonus:
            picked = roll_bonus_penalty(bonus, 0, roller, pool)
            roll = picked["roll"]
        else:
            roll = roll_d100(roller)["roll"]
    check = skill_check(san, roll)
    if not check["success"]:
        lowered = max(0, san - 1)
        return {
            "pending": None,
            "roll": roll,
            "level": check["level"],
            "success": False,
            "san": lowered,
            "san_delta": lowered - san,
            "key_connection": None if use_key_connection else connection,
            "key_connection_lost": bool(use_key_connection),
            "cleared_underlying": False,
            "underlying_insanity": bool(underlying),
            "background_anchor": text,
            "background_note": "这次自救失败了，请修改这条背景。",
            "kp_note": "这次自救失败了，请修改这条背景。",
        }
    rolled = draw(6, roller, pool)
    room = max(0, cap - san)
    gained = min(rolled, room)
    next_connection = connection
    if promote_to_key_connection:
        next_connection = text
    fresh = new_key_connection.strip() if isinstance(new_key_connection, str) else ""
    if roll == 1 and fresh:
        next_connection = fresh
    cleared = bool(use_key_connection and underlying)
    note = "大成功，可以指定新的关键连接。" if roll == 1 and not fresh else ""
    return {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "success": True,
        "san": san + gained,
        "san_delta": gained,
        "recovery_roll": rolled,
        "key_connection": next_connection,
        "key_connection_lost": False,
        "cleared_underlying": cleared,
        "underlying_insanity": False if cleared else bool(underlying),
        "background_anchor": text,
        "background_note": note,
        "kp_note": note,
    }


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value


def _cap(san_max: int, mythos: int | None) -> int:
    cap = _nonneg(san_max, "理智上限")
    if mythos is None:
        return cap
    myth = _nonneg(mythos, "克苏鲁神话")
    return min(cap, max(0, 99 - myth))
