"""理智检定、损失与临时疯狂门槛。

玩家的理智检定和随后的智力检定在没有出目时暂停。损失骰由引擎掷。
对照：资料/rulebook-kb/keeper/08-sanity.md
"""
import random

from app.rules.dice import draw, fifth_value, formula_max, roll_formula, skill_check
from app.rules.sanity_tables import MANIAS, PHOBIAS

# 表Ⅶ是当场发作。表Ⅷ是独处或全体同时疯狂时的总结，同编号的短名不能混用。
_SYMPTOMS = {
    1: "失忆",
    2: "假性残疾",
    3: "暴力倾向",
    4: "偏执",
    5: "人际依赖",
    6: "昏厥",
    7: "逃避行为",
    8: "竭嘶底里",
    9: "恐惧",
    10: "躁狂",
}
_SUMMARY = {
    1: ("失忆", "回过神来身处陌生地方，忘记自己是谁。记忆会随时间缓缓恢复。"),
    2: ("被窃", "1D10小时后清醒，身体无损。宝贵之物是否被盗另做幸运检定，其他贵重品自动消失。"),
    3: ("遍体鳞伤", "1D10小时后清醒，生命减到疯狂前的一半，不造成重伤，也没有被窃。"),
    4: ("暴力倾向", "陷入强烈的暴力与破坏欲。对象和是否杀人由守秘人决定。"),
    5: ("极端信念", "按背景中的思想信念，做出极端而疯狂的表现。"),
    6: ("重要之人", "不顾一切接近背景中的重要之人，并按彼此的关系行动。"),
    7: ("被收容", "在精神病院病房或警察局牢房中醒来。"),
    8: ("逃避行为", "清醒时发现自己在很远的地方。"),
    9: ("恐惧", "患上新的恐惧症，须在表Ⅸ上决定症状，并避开恐惧源。"),
    10: ("躁狂", "患上新的躁狂症，须在表Ⅹ上决定症状，发作中沉浸其中。"),
}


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
    symptom_table: str = "vii",
    expand_tables: bool = False,
    phobia_roll: int | None = None,
    mania_roll: int | None = None,
    phobia_entry: int | None = None,
    mania_entry: int | None = None,
) -> dict:
    """与通常检定相反：智力检定成功才进入临时疯狂，失败则压抑记忆。

    表Ⅶ成功时 queue 依次是小时、战斗轮、症状。表Ⅷ没有战斗轮，queue 依次是小时、症状。
    失败不掷这些骰。9 和 10 先标出 needs_phobia_roll / needs_mania_roll。
    expand_tables 为真时才接着掷表Ⅸ或表Ⅹ；默认不展开，以免旧的当场发作多掷一枚。
    表Ⅷ的失窃、减半生命只写在摘要里，不改生命，也不改物品。
    """
    if symptom_table not in {"vii", "viii"}:
        raise ValueError("症状表须为 vii 或 viii")
    pool = queue if queue is not None else []
    empty = {
        "hours": None,
        "bout_rounds": None,
        "symptom_roll": None,
        "symptom_id": None,
        "symptom_summary": None,
        "symptom_table": symptom_table,
        "needs_phobia_roll": False,
        "needs_mania_roll": False,
    }
    if not auto and roll is None:
        return {"pending": {"kind": "智力", "value": intelligence}, "temporary_insanity": False, "suppressed": False, **empty}
    if roll is None:
        roll = draw(100, rng or random.Random(), pool)
    check = skill_check(intelligence, roll)
    if not check["success"]:
        return {
            "pending": None,
            "roll": roll,
            "level": check["level"],
            "temporary_insanity": False,
            "suppressed": True,
            **empty,
        }
    roller = rng or random.Random()
    hours = draw(10, roller, pool)
    bout_rounds = draw(10, roller, pool) if symptom_table == "vii" else None
    symptom_roll = draw(10, roller, pool)
    name, summary = _symptom_row(symptom_table, symptom_roll)
    result = {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "temporary_insanity": True,
        "suppressed": False,
        "hours": hours,
        "bout_rounds": bout_rounds,
        "symptom_roll": symptom_roll,
        "symptom_id": name,
        "symptom_summary": summary,
        "symptom_table": symptom_table,
        "needs_phobia_roll": symptom_roll == 9,
        "needs_mania_roll": symptom_roll == 10,
    }
    if expand_tables and result["needs_phobia_roll"]:
        result.update(resolve_phobia_roll(phobia_roll, phobia_entry, roller, pool))
    if expand_tables and result["needs_mania_roll"]:
        result.update(resolve_mania_roll(mania_roll, mania_entry, roller, pool))
    return result


def lookup_phobia(roll: int) -> dict:
    """表Ⅸ。出目 N 就是第 N 条，100 是双零。"""
    return _lookup_entry(PHOBIAS, roll, "恐惧")


def lookup_mania(roll: int) -> dict:
    """表Ⅹ。出目 N 就是第 N 条，100 是双零。"""
    return _lookup_entry(MANIAS, roll, "躁狂")


def resolve_phobia_roll(
    roll: int | None = None,
    entry: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    auto: bool = False,
) -> dict:
    """表Ⅸ由守秘人掷或指定。没给出目也没指定条目时，引擎 draw(100)，不暂停。"""
    del auto
    info = lookup_phobia(_chosen_entry(roll, entry, rng, queue, "恐惧"))
    return {
        "phobia_roll": info["roll"],
        "phobia_id": info["id"],
        "phobia_summary": info["summary"],
        "phobia_latin": info["latin"],
    }


def resolve_mania_roll(
    roll: int | None = None,
    entry: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    auto: bool = False,
) -> dict:
    """表Ⅹ由守秘人掷或指定。没给出目也没指定条目时，引擎 draw(100)，不暂停。"""
    del auto
    info = lookup_mania(_chosen_entry(roll, entry, rng, queue, "躁狂"))
    return {
        "mania_roll": info["roll"],
        "mania_id": info["id"],
        "mania_summary": info["summary"],
        "mania_latin": info["latin"],
    }


def _symptom_row(table: str, number: int) -> tuple[str, str]:
    if table == "viii":
        name, blurb = _SUMMARY[number]
        return name, f"{name}：{blurb}"
    name = _SYMPTOMS[number]
    return name, name


def _lookup_entry(table: dict, roll: int, label: str) -> dict:
    if isinstance(roll, bool) or not isinstance(roll, int) or not 1 <= roll <= 100:
        raise ValueError(f"{label}条目须为 1–100")
    row = table[roll]
    return {
        "roll": roll,
        "id": row["name"],
        "name": row["name"],
        "latin": row["latin"],
        "summary": f"{row['name']}（{row['latin']}）：{row['text']}",
    }


def _chosen_entry(roll: int | None, entry: int | None, rng, queue, label: str) -> int:
    if entry is not None and roll is not None and entry != roll:
        raise ValueError(f"{label}条目与出目不一致")
    if entry is not None:
        return entry
    if roll is not None:
        return roll
    return draw(100, rng or random.Random(), queue if queue is not None else [])
