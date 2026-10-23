"""不定性疯狂的每月疗程。

对照 keeper/08「从不定性疯狂恢复」和 keeper/16 摘要表。
疗程百分骰、1D3 回复和 1D6 损失由引擎掷。精神分析替代路径和随后的脱离理智检定缺出目只暂停。
单独的精神分析不缩短疗程月数；这里每次调用就是一个月。
"""
import random

from app.rules.dice import draw, roll_formula, skill_check


def should_mark_underlying(indefinite: bool) -> bool:
    """一日内损失达到五分之一时，会话进入已有的潜在疯狂标记。"""
    return bool(indefinite)


def resolve_indefinite_recovery_check(
    current_san: int,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    auto: bool = False,
) -> dict:
    """成功分支之后的理智检定。成功才脱离不定性疯狂，失败只是这个月没治好。"""
    _san(current_san)
    if not auto and roll is None:
        return {"pending": {"kind": "理智", "value": current_san, "phase": "recovery"}, "recovered": False}
    pool = queue if queue is not None else []
    if roll is None:
        roll = draw(100, rng or random.Random(), pool)
    check = skill_check(current_san, roll)
    return {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "success": check["success"],
        "recovered": bool(check["success"]),
    }


def resolve_indefinite_treatment_month(
    *,
    care: str,
    current_san: int,
    maximum_san: int = 99,
    treatment_roll: int | None = None,
    asylum_threshold: int = 50,
    psychoanalysis: int | None = None,
    psychoanalysis_roll: int | None = None,
    blocked_this_month: bool = False,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """结算一个月的私人护理或收容机构。被挡的月份不掷骰，并消耗这次阻挡。"""
    kind = _care(care)
    san = _san(current_san)
    cap = _san(maximum_san, "最大理智")
    threshold = _threshold(asylum_threshold) if kind == "asylum" else None
    pool = queue if queue is not None else []
    roller = rng or random.Random()
    base = {
        "care": kind,
        "asylum_threshold": threshold,
        "treatment_roll": None,
        "psychoanalysis_roll": None,
        "psychoanalysis_level": None,
        "psychoanalysis_success": None,
        "branch": "none",
        "san_gain": 0,
        "san_loss": 0,
        "san": san,
        "needs_recovery_san_check": False,
        "blocked_next_month": False,
        "recovered": False,
        "skipped": False,
        "pending": None,
        "kp_may_clear_at_downtime": True,
    }
    if blocked_this_month:
        return {**base, "skipped": True, "kp_may_clear_at_downtime": True}
    if psychoanalysis is not None:
        skill = _san(psychoanalysis, "精神分析")
        if psychoanalysis_roll is None:
            return {
                **base,
                "pending": {"kind": "精神分析", "value": skill, "phase": "psychoanalysis", "care": kind},
            }
        check = skill_check(skill, psychoanalysis_roll)
        base["psychoanalysis_roll"] = psychoanalysis_roll
        base["psychoanalysis_level"] = check["level"]
        base["psychoanalysis_success"] = check["success"]
        if check["level"] == "大失败":
            return _harm(base, san, cap, roller, pool)
        if check["success"]:
            return _success(base, san, cap, roller, pool)
        return base
    rolled = treatment_roll if treatment_roll is not None else draw(100, roller, pool)
    if isinstance(rolled, bool) or not isinstance(rolled, int) or not 1 <= rolled <= 100:
        raise ValueError("疗程出目须为 1–100")
    base["treatment_roll"] = rolled
    if _is_harm(rolled):
        return _harm(base, san, cap, roller, pool)
    if _is_success(kind, rolled, threshold):
        return _success(base, san, cap, roller, pool)
    return base


def _success(base: dict, san: int, cap: int, rng: random.Random, pool: list[int]) -> dict:
    gain = roll_formula("1D3", rng, pool)
    updated = min(cap, san + gain)
    return {
        **base,
        "branch": "success",
        "san_gain": updated - san,
        "san": updated,
        "needs_recovery_san_check": True,
    }


def _harm(base: dict, san: int, cap: int, rng: random.Random, pool: list[int]) -> dict:
    del cap
    loss = roll_formula("1D6", rng, pool)
    updated = max(0, san - loss)
    return {
        **base,
        "branch": "harm",
        "san_loss": san - updated,
        "san": updated,
        "blocked_next_month": True,
        "needs_recovery_san_check": False,
    }


def _is_harm(roll: int) -> bool:
    return roll >= 96


def _is_success(care: str, roll: int, threshold: int | None) -> bool:
    if care == "private":
        return roll <= 95
    return threshold is not None and roll <= threshold


def _care(care: str) -> str:
    if care not in {"private", "asylum"}:
        raise ValueError("护理须为私人或收容")
    return care


def _san(value: object, label: str = "当前理智") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value


def _threshold(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("收容阈值须为整数")
    return min(95, max(5, value))
