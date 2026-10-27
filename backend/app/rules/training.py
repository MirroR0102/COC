"""四月训练。对照 keeper/05 §5.14。

一次技能成长检定。改善时引擎加 1D10，可以超过 100。
不因跨过 90 加理智，也不写入幕间成长标记。
"""
from __future__ import annotations

import random

from app.rules.development import apply_skill_gain, resolve_improvement_check
from app.rules.dice import draw
from app.rules.skills import CREDIT, MYTHOS

KP_NOTE = "训练不因跨过 90 回复理智。多项课程、名师加速和学期作废本包不做。"


def resolve_training(
    skill_label: str,
    skill_value: int,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    months: int = 4,
) -> dict:
    """缺出目只暂停。神话和信用评级拒绝。"""
    if isinstance(months, bool) or not isinstance(months, int) or months < 4:
        raise ValueError("训练需要大约四个月")
    label = skill_label.strip() if isinstance(skill_label, str) else ""
    if not label:
        raise ValueError("训练需要技能名")
    if label in {MYTHOS, CREDIT}:
        raise ValueError("克苏鲁神话和信用评级不能训练")
    if isinstance(skill_value, bool) or not isinstance(skill_value, int) or skill_value < 0:
        raise ValueError("技能值必须是非负整数")
    if roll is None:
        return {
            "pending": {"kind": "训练", "skill": label, "value": skill_value},
            "label": label,
            "total": skill_value,
            "gain": 0,
            "san_delta": 0,
            "san_gain": 0,
            "roll": None,
            "kp_note": KP_NOTE,
        }
    check = resolve_improvement_check(skill_value, roll)
    if not check["improved"]:
        return _done(label, check["roll"], skill_value, 0, False, False)
    gained = apply_skill_gain(skill_value, draw(10, rng, queue if queue is not None else []))
    return _done(label, check["roll"], gained["total"], gained["gain"], True, bool(gained["crossed_ninety"]))


def _done(label: str, roll: int, total: int, gain: int, improved: bool, crossed: bool) -> dict:
    return {
        "pending": None,
        "label": label,
        "roll": roll,
        "improved": improved,
        "gain": gain,
        "total": total,
        "crossed_ninety": crossed,
        "san_delta": 0,
        "san_gain": 0,
        "kp_note": KP_NOTE,
    }
