"""理智检定、损失与临时疯狂门槛。

玩家的理智检定和随后的智力检定在没有出目时暂停。损失骰由引擎掷。
对照：资料/rulebook-kb/keeper/08-sanity.md
"""
import random

from app.rules.dice import draw, fifth_value, formula_max, roll_formula, skill_check


def resolve_sanity(
    *,
    current: int,
    maximum: int = 99,
    success: str,
    failure: str,
    roll: int | None = None,
    auto: bool = False,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    day_start: int | None = None,
    lost_today: int = 0,
) -> dict:
    """斜线左边是成功损失，右边是失败损失。大失败失去失败项的最大值。

    一次损失达到 5 点且理智仍大于 0 时，需要另做智力检定决定是否临时疯狂。
    理智降到 0 是永久性疯狂。一日内损失达到起始理智的五分之一则是不定性疯狂。
    """
    if isinstance(current, bool) or not isinstance(current, int) or current < 0:
        raise ValueError("当前理智须为非负整数")
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 0:
        raise ValueError("最大理智须为非负整数")
    pool = queue if queue is not None else []
    if not auto and roll is None:
        return {"pending": {"kind": "理智", "value": current}, "san": current, "loss": 0}
    if roll is None:
        roll = draw(100, rng or random.Random(), pool)
    check = skill_check(current, roll)
    if check["level"] == "大失败":
        loss = formula_max(failure)
    elif check["success"]:
        loss = roll_formula(success, rng or random.Random(), pool)
    else:
        loss = roll_formula(failure, rng or random.Random(), pool)
    loss = max(0, loss)
    san = min(maximum, max(0, current - loss))
    lost = lost_today + loss
    indefinite = bool(day_start) and day_start > 0 and lost >= fifth_value(day_start) and san > 0
    return {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "success": check["success"],
        "loss": loss,
        "san": san,
        "temporary_gate": loss >= 5 and san > 0,
        "permanent": san == 0,
        "indefinite": indefinite,
        "lost_today": lost,
    }


def resolve_insanity_insight(
    intelligence: int,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    auto: bool = False,
) -> dict:
    """与通常检定相反：智力检定成功才进入临时疯狂，失败则压抑记忆。持续时间 1D10 小时由引擎掷。"""
    pool = queue if queue is not None else []
    if not auto and roll is None:
        return {"pending": {"kind": "智力", "value": intelligence}, "temporary_insanity": False, "suppressed": False}
    if roll is None:
        roll = draw(100, rng or random.Random(), pool)
    check = skill_check(intelligence, roll)
    hours = draw(10, rng or random.Random(), pool) if check["success"] else None
    return {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "temporary_insanity": check["success"],
        "suppressed": not check["success"],
        "hours": hours,
    }
