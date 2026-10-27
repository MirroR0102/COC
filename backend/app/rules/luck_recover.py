"""幕间幸运回复。对照 keeper/05「回复幸运值」。

玩家的 1D100 由调用方给出。只有出目大于当前幸运时，本模块才掷 1D10。
幸运可以高于建卡起始值，但加完不超过 99。这里不实现花费幸运改出目。
"""
from __future__ import annotations

import random

from app.rules.dice import draw


def resolve_luck_recover(
    luck: int,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """缺出目只暂停。出目小于等于当前幸运则不加。"""
    current = _luck(luck)
    if roll is None:
        return {"pending": {"kind": "幸运回复", "value": current}, "luck": current, "luck_delta": 0, "roll": None}
    face = _percentile(roll)
    if face <= current:
        return {"pending": None, "roll": face, "luck": current, "luck_delta": 0, "improved": False}
    drawn = draw(10, rng, queue if queue is not None else [])
    gain = min(drawn, max(0, 99 - current))
    return {
        "pending": None,
        "roll": face,
        "luck": current + gain,
        "luck_delta": gain,
        "improved": True,
        "gain_roll": drawn,
    }


def _luck(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 99:
        raise ValueError("幸运须为 0–99 的整数")
    return value


def _percentile(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise ValueError("幸运回复出目须为 1–100")
    return value
