"""调查员创建：属性掷骰与派生值。

数值对照资料/rulebook-kb/keeper/03-creating-investigator.md。
调查员手册第三章写明属性公式在规则书中，不另立一套。
这里不算战斗，也不做理智损失；sanity 只是建卡时等于意志的初始值。
"""
import random

from app.rules.dice import fifth_value, half_value

_CORE = ("STR", "CON", "SIZ", "DEX", "APP", "INT", "POW", "EDU")
_DICE = {
    "STR": (3, 0),
    "CON": (3, 0),
    "DEX": (3, 0),
    "APP": (3, 0),
    "POW": (3, 0),
    "SIZ": (2, 6),
    "INT": (2, 6),
    "EDU": (2, 6),
}
_DAMAGE_BANDS = (
    (64, 0, 0, -2, -2),
    (84, 0, 0, -1, -1),
    (124, 0, 0, 0, 0),
    (164, 1, 4, 0, 1),
    (204, 1, 6, 0, 2),
    (284, 2, 6, 0, 3),
    (364, 3, 6, 0, 4),
    (444, 4, 6, 0, 5),
    (524, 5, 6, 0, 6),
)


def roll_characteristics(rng: random.Random | None = None, *, luck_rolls: int = 1) -> dict:
    roller = rng or random.Random()
    if not isinstance(luck_rolls, int) or isinstance(luck_rolls, bool) or luck_rolls < 1:
        raise ValueError("幸运至少骰 1 次")
    detail = {}
    characteristics = {}
    for key, (count, flat) in _DICE.items():
        info = _roll_pool(roller, count, flat)
        detail[key] = info
        characteristics[key] = info["value"]
    luck = roll_luck(roller, luck_rolls)
    characteristics["LUCK"] = luck["value"]
    return {"characteristics": characteristics, "detail": detail, "luck": luck}


def roll_luck(rng: random.Random, rolls: int) -> dict:
    results = [_roll_pool(rng, 3, 0) for _ in range(rolls)]
    best = max(results, key=lambda item: item["value"])
    return {"rolls": results, "value": best["value"]}


def age_adjustment(age: int) -> dict:
    """年龄调整的数字。不同年龄段不叠加。15 岁以下或 89 岁以上由守秘人裁定。"""
    if isinstance(age, bool) or not isinstance(age, int) or not 15 <= age <= 89:
        raise ValueError("年龄须在 15–89，超出范围由守秘人裁定")
    physical = ("STR", "CON", "DEX")
    if age <= 19:
        return _age(0, 5, 0, 5, ("STR", "SIZ"), 2, 0)
    if age <= 39:
        return _age(1, 0, 0, 0, physical, 1, 0)
    if age <= 49:
        return _age(2, 0, 5, 5, physical, 1, 1)
    if age <= 59:
        return _age(3, 0, 10, 10, physical, 1, 2)
    if age <= 69:
        return _age(4, 0, 15, 20, physical, 1, 3)
    if age <= 79:
        return _age(4, 0, 20, 40, physical, 1, 4)
    return _age(4, 0, 25, 80, physical, 1, 5)


def improve_education(education: int, roll: int, gain: int) -> int:
    """教育增强：百分骰大于当前教育则加 1D10，结果不超过 99。"""
    _require_int("EDU", education)
    if isinstance(roll, bool) or not isinstance(roll, int) or not 1 <= roll <= 100:
        raise ValueError("教育增强检定须为 1–100")
    if isinstance(gain, bool) or not isinstance(gain, int) or not 1 <= gain <= 10:
        raise ValueError("教育增强加值须为 1D10")
    if roll > education:
        return min(99, education + gain)
    return education


def apply_age(
    stats: dict,
    age: int,
    physical: dict[str, int],
    edu_checks: list[tuple[int, int]],
) -> dict:
    """先做教育增强，再扣年龄惩罚。体能池由调用方决定扣在哪些属性上。"""
    adjustment = age_adjustment(age)
    if len(edu_checks) != adjustment["edu_checks"]:
        raise ValueError("教育增强检定次数与年龄不符")
    result = _copy_stats(stats)
    for roll, gain in edu_checks:
        result["EDU"] = improve_education(result["EDU"], roll, gain)
    result["EDU"] -= adjustment["edu_penalty"]
    result["APP"] -= adjustment["app_penalty"]
    allowed = adjustment["physical_stats"]
    if any(key not in allowed for key in physical):
        raise ValueError("体能扣点落在本年龄不允许的属性上")
    if any(isinstance(amount, bool) or not isinstance(amount, int) or amount < 0 for amount in physical.values()):
        raise ValueError("体能扣点须为非负整数")
    if sum(physical.values()) != adjustment["physical_pool"]:
        raise ValueError("体能扣点合计须等于该年龄的池")
    for key, amount in physical.items():
        result[key] -= amount
    return result


def derive(stats: dict, age: int | None = None) -> dict:
    """由已经确定的属性计算半值、五分之一、生命、魔法、初始理智、伤害加值、体格、移动和兴趣点。

    age 只影响移动速度。属性本身的年龄扣点要先用 apply_age。
    """
    values = _copy_stats(stats)
    if age is not None:
        age_adjustment(age)
    halves = {key: half_value(values[key]) for key in _CORE}
    fifths = {key: fifth_value(values[key]) for key in _CORE}
    if "LUCK" in stats and stats["LUCK"] is not None:
        luck = _require_int("LUCK", stats["LUCK"])
        halves["LUCK"] = half_value(luck)
        fifths["LUCK"] = fifth_value(luck)
    bonus = damage_bonus(values["STR"] + values["SIZ"])
    return {
        "half": halves,
        "fifth": fifths,
        "hp": (values["CON"] + values["SIZ"]) // 10,
        "mp": fifth_value(values["POW"]),
        "sanity": values["POW"],
        "damage_bonus": bonus,
        "build": bonus["build"],
        "mov": movement(values["STR"], values["DEX"], values["SIZ"], age),
        "interest_points": values["INT"] * 2,
        "own_language": values["EDU"],
    }


def damage_bonus(total: int) -> dict:
    """力量加体型对照伤害加值与体格表。超过 524 后，每 80 点（不足按 80）再加 1D6 与 1 点体格。"""
    _require_int("STR+SIZ", total)
    if total < 2:
        raise ValueError("力量加体型至少为 2")
    for upper, dice, sides, flat, build in _DAMAGE_BANDS:
        if total <= upper:
            return _bonus(dice, sides, flat, build)
    extra = (total - 524 + 79) // 80
    return _bonus(5 + extra, 6, 0, 6 + extra)


def movement(strength: int, dexterity: int, size: int, age: int | None = None) -> int:
    if strength < size and dexterity < size:
        mov = 7
    elif strength > size and dexterity > size:
        mov = 9
    else:
        mov = 8
    if age is not None:
        mov -= age_adjustment(age)["mov_penalty"]
    return mov


def _roll_pool(rng: random.Random, count: int, flat: int) -> dict:
    dice = [rng.randint(1, 6) for _ in range(count)]
    return {"dice": dice, "flat": flat, "value": (sum(dice) + flat) * 5}


def _age(
    edu_checks: int,
    edu_penalty: int,
    app_penalty: int,
    physical_pool: int,
    physical_stats: tuple[str, ...],
    luck_rolls: int,
    mov_penalty: int,
) -> dict:
    return {
        "edu_checks": edu_checks,
        "edu_penalty": edu_penalty,
        "app_penalty": app_penalty,
        "physical_pool": physical_pool,
        "physical_stats": physical_stats,
        "luck_rolls": luck_rolls,
        "mov_penalty": mov_penalty,
    }


def _bonus(dice: int, sides: int, flat: int, build: int) -> dict:
    if dice:
        text = f"+{dice}D{sides}"
    elif flat == 0:
        text = "0"
    else:
        text = str(flat)
    return {"dice": dice, "sides": sides, "flat": flat, "build": build, "text": text}


def _copy_stats(stats: dict) -> dict:
    result = {key: _require_int(key, stats[key]) for key in _CORE}
    if "LUCK" in stats and stats["LUCK"] is not None:
        result["LUCK"] = _require_int("LUCK", stats["LUCK"])
    return result


def _require_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 须为整数")
    return value
