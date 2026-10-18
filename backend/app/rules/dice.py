"""百分骰与技能检定。

出目只在本模块产生。检定函数接收已经掷出的点数，不在判定时再掷一次。
对照：资料/rulebook-kb/keeper/05-game-system.md
"""
import random
import re

_LEVEL_RANK = {
    "大失败": 0,
    "失败": 1,
    "常规成功": 2,
    "困难成功": 3,
    "极难成功": 4,
    "大成功": 5,
}
_DIFFICULTY_LADDER = ("常规", "困难", "极难", "大成功", "不可能")
_DIFFICULTY_LEVEL = {
    "常规": "常规成功",
    "困难": "困难成功",
    "极难": "极难成功",
    "大成功": "大成功",
    "不可能": "大成功",
}


def percentile(tens: int, ones: int) -> int:
    """一对百分骰：十位与个位都是 0–9，00 读作 100。"""
    if tens not in range(10) or ones not in range(10):
        raise ValueError("十位与个位须为 0–9")
    total = tens * 10 + ones
    return 100 if total == 0 else total


def roll_d100(rng: random.Random | None = None) -> dict:
    roller = rng or random.Random()
    tens = roller.randint(0, 9)
    ones = roller.randint(0, 9)
    return {"tens": tens, "ones": ones, "roll": percentile(tens, ones)}


def half_value(value: int) -> int:
    """困难难度：属性或技能除以 2，向下取整。"""
    return value // 2


def fifth_value(value: int) -> int:
    """极难难度：属性或技能除以 5，向下取整。"""
    return value // 5


def required_value(value: int, difficulty: str = "常规") -> int:
    """大成功难度的门槛是 1。不可能难度的门槛是 0，检定恒失败。"""
    if difficulty == "常规":
        return value
    if difficulty == "困难":
        return half_value(value)
    if difficulty == "极难":
        return fifth_value(value)
    if difficulty == "大成功":
        return 1
    if difficulty == "不可能":
        return 0
    raise ValueError("难度须为常规、困难、极难、大成功或不可能")


def cap_penalty_escalate_difficulty(difficulty: str = "常规", bonus_dice: int = 0, penalty_dice: int = 0) -> dict:
    """净惩罚超过 2 枚时停在 2，每多出 1 枚就把难度升一级。

    阶梯是常规、困难、极难、大成功、不可能。已经到不可能时不再升级，惩罚仍是 2。
    奖励与惩罚先按 net_dice 抵消。返回的奖罚是抵消并封顶之后的枚数，可以直接再交给 net_dice。
    escalations 是实际升了几级，到顶之后多出来的惩罚不再计入。
    """
    if difficulty not in _DIFFICULTY_LADDER:
        raise ValueError("难度须为常规、困难、极难、大成功或不可能")
    info = net_dice(bonus_dice, penalty_dice)
    if info["net"] >= 0:
        kept = net_dice(info["net"], 0)
        return {**kept, "difficulty": difficulty, "escalations": 0}
    raw_penalty = -info["net"]
    overflow = max(0, raw_penalty - 2)
    index = _DIFFICULTY_LADDER.index(difficulty)
    climbed = min(overflow, len(_DIFFICULTY_LADDER) - 1 - index)
    kept = net_dice(0, min(raw_penalty, 2))
    return {**kept, "difficulty": _DIFFICULTY_LADDER[index + climbed], "escalations": climbed}


def net_dice(bonus_dice: int = 0, penalty_dice: int = 0) -> dict:
    """一枚奖励与一枚惩罚互相抵消。净奖励取较低结果，净惩罚取较高结果。"""
    bonus = _nonneg(bonus_dice, "奖励骰")
    penalty = _nonneg(penalty_dice, "惩罚骰")
    net = bonus - penalty
    if net > 0:
        kind = "bonus"
    elif net < 0:
        kind = "penalty"
    else:
        kind = "none"
    return {
        "bonus_dice": bonus,
        "penalty_dice": penalty,
        "net": net,
        "net_kind": kind,
        "tens_count": 1 + abs(net),
    }


def select_bonus_penalty(
    ones: int,
    tens_dice: list[int],
    bonus_dice: int = 0,
    penalty_dice: int = 0,
) -> dict:
    """从已经掷出的个位和十位里按净骰取值。00 先读成 100，再比较大小。"""
    info = net_dice(bonus_dice, penalty_dice)
    if not isinstance(tens_dice, list) or len(tens_dice) != info["tens_count"]:
        raise ValueError(f"需要 1 个个位和 {info['tens_count']} 个十位")
    _face(ones)
    options = [percentile(_face(tens), ones) for tens in tens_dice]
    roll = max(options) if info["net_kind"] == "penalty" else min(options)
    return {
        **info,
        "ones": ones,
        "tens_dice": list(tens_dice),
        "options": options,
        "roll": roll,
        "tens": tens_dice[options.index(roll)],
    }


def roll_bonus_penalty(
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """先取个位，再取每一个十位。queue 里的预设点数是 0–9，供自检锁定骰面。"""
    info = net_dice(bonus_dice, penalty_dice)
    roller = rng or random.Random()
    pool = queue if queue is not None else []
    ones = _next_face(pool, roller)
    tens_dice = [_next_face(pool, roller) for _ in range(info["tens_count"])]
    return select_bonus_penalty(ones, tens_dice, info["bonus_dice"], info["penalty_dice"])


def skill_check(value: int, roll: int, difficulty: str = "常规") -> dict:
    """按全书六级判定一次技能或属性检定。

    大失败看的是这次检定「需要骰出的上限」，不是技能原值。
    困难或极难把上限降到半值或五分之一后，96–100 可能变成大失败。
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("技能或属性值须为非负整数")
    if isinstance(roll, bool) or not isinstance(roll, int) or not 1 <= roll <= 100:
        raise ValueError("出目须为 1–100")
    needed = required_value(value, difficulty)
    if roll == 1:
        level = "大成功"
    elif _is_fumble(roll, needed):
        level = "大失败"
    elif roll <= fifth_value(value):
        level = "极难成功"
    elif roll <= half_value(value):
        level = "困难成功"
    elif roll <= value:
        level = "常规成功"
    else:
        level = "失败"
    if difficulty == "不可能":
        success = False
    else:
        success = _LEVEL_RANK[level] >= _LEVEL_RANK[_DIFFICULTY_LEVEL[difficulty]]
    return {
        "value": value,
        "roll": roll,
        "difficulty": difficulty,
        "required": needed,
        "half": half_value(value),
        "fifth": fifth_value(value),
        "level": level,
        "success": success,
    }


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value


def _face(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in range(10):
        raise ValueError("十位与个位须为 0–9")
    return value


def _next_face(queue: list[int], rng: random.Random) -> int:
    if queue:
        return _face(queue.pop(0))
    return rng.randint(0, 9)


def _is_fumble(roll: int, needed: int) -> bool:
    if needed >= 50:
        return roll == 100
    return roll >= 96


_FORMULA = re.compile(r"^(\d+)D(\d+)([+-]\d+)?$")


def draw(sides: int, rng: random.Random | None = None, queue: list[int] | None = None) -> int:
    """掷一枚 1–sides 的骰。queue 里的预设点数优先，供自检锁定出目。"""
    if isinstance(sides, bool) or not isinstance(sides, int) or sides < 1:
        raise ValueError("骰面至少为 1")
    if queue:
        value = queue.pop(0)
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= sides:
            raise ValueError(f"预设骰点须在 1–{sides}")
        return value
    return (rng or random.Random()).randint(1, sides)


def roll_formula(expr: str, rng: random.Random | None = None, queue: list[int] | None = None, *, maximize: bool = False) -> int:
    """掷 `1D3`、`2D6+1` 或常数。maximize 时每枚骰取满。"""
    text = expr.upper().replace(" ", "")
    if text.lstrip("+-").isdigit():
        return int(text)
    match = _FORMULA.fullmatch(text)
    if not match:
        raise ValueError(f"无法识别的骰式: {expr}")
    count = int(match.group(1))
    sides = int(match.group(2))
    modifier = int(match.group(3) or 0)
    if count < 1:
        raise ValueError("骰数至少为 1")
    if maximize:
        return count * sides + modifier
    total = sum(draw(sides, rng, queue) for _ in range(count))
    return total + modifier


def formula_max(expr: str) -> int:
    return roll_formula(expr, maximize=True)
