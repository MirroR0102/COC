"""COC 第七版检定引擎（骨架版，纯 Python 可独立测试）。

已实现：
- 基础骰子（d6 / d100 / 伤害骰字符串）
- 技能/属性 d100 检定：大成功、大失败、奖励骰、惩罚骰

待实现（后续迭代）：
- 对抗检定表、技能成长标记、枪械连射 / 弹药规则
- 伤害骰取最大（攻击者出大成功等特例）
"""
import random
import re
from typing import Any

RollResult = dict[str, Any]


def roll_d(n_dice: int = 1, sides: int = 6) -> int:
    """掷 n 颗 s 面骰，返回总和。"""
    return sum(random.randint(1, sides) for _ in range(max(1, n_dice)))


def roll_d100() -> int:
    """1D100。"""
    return random.randint(1, 100)


def skill_check(
    skill_value: int,
    modifier: int = 0,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    *,
    target: int | None = None,
    forced_roll: int | None = None,
) -> RollResult:
    """COC7 技能/属性检定。

    - 目标值 = clamp(技能值 + 修正, 0, 99)；可显式传入 target（如射击长射程）
    - 大成功：出目 1，或技能 ≥ 50 时出目 ≤ 5（简化规则）
    - 大失败：出目 ≥ 96 且未成功
    - 奖励骰：多掷一颗十位骰取最小十位；惩罚骰取最大十位
    - forced_roll：玩家点击掷骰后注入的出目，禁止再随机
    """
    skill_value = max(0, min(skill_value, 100))
    if target is None:
        target = max(0, min(skill_value + modifier, 99))
    else:
        target = max(0, min(int(target), 99))

    if forced_roll is not None:
        roll = max(1, min(int(forced_roll), 100))
    elif bonus_dice or penalty_dice:
        unit = random.randint(0, 9)
        n = (bonus_dice or penalty_dice) + 1
        tens = [random.randint(0, 9) for _ in range(n)]
        ten = min(tens) if bonus_dice else max(tens)
        roll = ten * 10 + unit
        if roll == 0:
            roll = 100
    else:
        roll = roll_d100()

    success = roll <= target
    if success and (roll == 1 or (roll <= 5 and skill_value >= 50)):
        degree = "大成功"
    elif not success and roll >= 96:
        degree = "大失败"
    elif success:
        degree = "成功"
    else:
        degree = "失败"

    return {
        "roll": roll,
        "target": target,
        "degree": degree,
        "success": success,
        "skill": skill_value,
    }


def damage_roll(spec: str) -> RollResult:
    """解析伤害骰描述（如 "1d8"、"2d6+1"），返回 {spec, rolls, total}。"""
    m = re.fullmatch(r"(\d*)d(\d+)([+-]\d+)?", spec.strip().lower())
    if not m:
        raise ValueError(f"无法解析的伤害骰描述: {spec!r}")
    n = int(m.group(1) or 1)
    sides = int(m.group(2))
    mod = int(m.group(3) or 0)
    rolls = [random.randint(1, sides) for _ in range(n)]
    return {"spec": spec, "rolls": rolls, "total": max(0, sum(rolls) + mod)}


# ── 通用骰表达式（供 SAN 损失 / 伤害 / 伤害加值共用）──
_EXPR = re.compile(r"^\s*(\d*)\s*[dD](\d+)\s*([+-]\s*\d+)?\s*$")


def roll_expr(expr: str) -> int:
    """掷骰表达式：支持 "1D4"、"2D6+1"、"1D10"、以及纯数字（含负数 "−1"/-1）。"""
    text = str(expr).strip().replace("−", "-")
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    m = _EXPR.match(text)
    if not m:
        raise ValueError(f"无法解析的骰表达式: {expr!r}")
    n = int(m.group(1) or 1)
    sides = int(m.group(2))
    mod = int((m.group(3) or "0").replace(" ", ""))
    return sum(random.randint(1, sides) for _ in range(n)) + mod


def max_expr(expr: str) -> int:
    """骰表达式的最大值（用于大成功/贯通等的"最大伤害"）。"""
    text = str(expr).strip().replace("−", "-")
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    m = _EXPR.match(text)
    if not m:
        raise ValueError(f"无法解析的骰表达式: {expr!r}")
    n = int(m.group(1) or 1)
    sides = int(m.group(2))
    mod = int((m.group(3) or "0").replace(" ", ""))
    return n * sides + mod
