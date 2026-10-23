"""恐惧与躁狂的副作用惩罚。不掷骰。

顺序锁死：先把最多 1 枚加进本次 penalty_dice，再交给现有的净骰、体格惩罚和连射封顶。
恐惧与躁狂同时触发也不叠成 2 枚。理智、智力、交谈、跳过、治疗都不加。
"""

_AFFECTED = {"skill", "melee", "shot", "maneuver", "autofire", "semiauto"}


def symptom_penalty_dice(
    *,
    phobias: list | None = None,
    manias: list | None = None,
    underlying_insanity: bool = False,
    bout_rounds: int | None = None,
    symptom: str | None = None,
    facing_phobia_trigger: bool = False,
    phobia_fight_or_flee: bool = False,
    facing_mania_trigger: bool = False,
    mania_immersed: bool = False,
    kind: str | None = None,
) -> dict:
    """返回 extra_penalty 0 或 1，以及原因。无触发时是 0。"""
    if kind not in _AFFECTED:
        return {"extra_penalty": 0, "symptom_penalty": 0, "reasons": []}
    reasons: list[str] = []
    if _phobia_applies(
        phobias,
        underlying_insanity,
        bout_rounds,
        symptom,
        facing_phobia_trigger,
        phobia_fight_or_flee,
    ):
        reasons.append("面对恐惧源，且不是战斗或逃跑")
    if _mania_applies(
        manias,
        underlying_insanity,
        bout_rounds,
        symptom,
        facing_mania_trigger,
        mania_immersed,
    ):
        reasons.append("面对躁狂诱因，且尚未沉浸")
    extra = 1 if reasons else 0
    if len(reasons) > 1:
        reasons.append("恐惧与躁狂同时触发，只加 1 枚惩罚骰")
    return {"extra_penalty": extra, "symptom_penalty": extra, "reasons": reasons}


def _phobia_applies(phobias, underlying: bool, rounds, symptom, facing: bool, fight_or_flee: bool) -> bool:
    if fight_or_flee or not facing or not _has_entry(phobias):
        return False
    return bool(underlying) or _bout_window(rounds, symptom, "恐惧")


def _mania_applies(manias, underlying: bool, rounds, symptom, facing: bool, immersed: bool) -> bool:
    if immersed or not facing or not _has_entry(manias):
        return False
    return bool(underlying) or _bout_window(rounds, symptom, "躁狂")


def _bout_window(rounds, symptom, name: str) -> bool:
    if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds <= 0:
        return False
    return isinstance(symptom, str) and name in symptom


def _has_entry(items) -> bool:
    if not isinstance(items, list):
        return False
    for item in items:
        if isinstance(item, str) and item.strip():
            return True
        if isinstance(item, dict) and any(isinstance(item.get(key), str) and item.get(key).strip() for key in ("id", "name", "summary")):
            return True
    return False
