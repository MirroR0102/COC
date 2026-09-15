"""COC7 战斗系统（v1）：先攻、近战对抗、射击难度、伤害、重伤与濒死。

已核对口径：
- 先攻 = DEX（持枪待发 +50，与官方授权实现一致）；
- 近战：攻击方检定 vs 防守方（闪避 / 格斗反击），比较成功等级；
  同级时防守方胜（7e 基础口径，平局细节可在实测后微调）；
- 射击：基础射程 = 常规难度；长射程 = 困难；超出射程不可攻击；
- 伤害 = 武器骰 + 伤害加值（近战默认加 DB）；大成功（01）= 最大伤害；
  贯通武器极难成功 = 最大伤害 + 再掷一次武器伤害（简化口径，便于后续对照细校）；
- 重伤：单次伤害 ≥ 最大 HP 的一半；重伤后体质检定失败则当场昏迷；
- HP = 0：濒死（每轮体质检定，失败死亡；急救成功可稳定伤情）。

武器表为常用辑录（数值可在对照规则书武器表时增补/修正）。
"""
from __future__ import annotations

import random
from typing import Any

from app.rules.dice import max_expr, roll_expr

# 「贯穿」= impale：极难成功时额外伤害
WEAPONS: dict[str, dict[str, Any]] = {
    # ── 近战（默认叠加伤害加值 DB）──
    "徒手": {"skill": "格斗(斗殴)", "damage": "1D3", "add_db": True, "melee": True},
    "小刀": {"skill": "格斗(斗殴)", "damage": "1D4", "add_db": True, "melee": True, "impale": True},
    "棍棒": {"skill": "格斗(斗殴)", "damage": "1D6", "add_db": True, "melee": True},
    "砍刀": {"skill": "格斗(斗殴)", "damage": "1D8", "add_db": True, "melee": True},
    "手斧": {"skill": "格斗(斗殴)", "damage": "1D6+1", "add_db": True, "melee": True},
    # ── 射击（range 单位：米，[基础射程, 长射程]）──
    ".22 手枪": {"skill": "射击(手枪)", "damage": "1D6", "ranges": [10, 30], "shots": 6, "impale": True},
    ".38 左轮": {"skill": "射击(手枪)", "damage": "1D10", "ranges": [15, 45], "shots": 6, "impale": True},
    "9mm 手枪": {"skill": "射击(手枪)", "damage": "1D10", "ranges": [15, 45], "shots": 7, "impale": True},
    ".45 手枪": {"skill": "射击(手枪)", "damage": "1D10+2", "ranges": [15, 45], "shots": 7, "impale": True},
    "霰弹枪": {
        "skill": "射击(步枪/霰弹枪)",
        "damage": {"基础": "4D6", "长射程": "2D6"},
        "ranges": [10, 20],
        "shots": 1,
    },
}

MELEE_DEFAULT = "徒手"
FIREARM_DEFAULT = ".38 左轮"


def success_level(roll: int, target: int) -> int:
    """成功等级：0 大失败 | 1 失败 | 2 常规 | 3 困难 | 4 极难 | 5 大成功(01)。"""
    if roll == 1:
        return 5
    target = max(1, min(99, int(target)))
    if roll <= max(1, target // 5):
        return 4
    if roll <= max(1, target // 2):
        return 3
    if roll <= target:
        return 2
    if roll >= 96:
        return 0
    return 1


def _check(target: int) -> tuple[int, int]:
    roll = random.randint(1, 100)
    return roll, success_level(roll, target)


def roll_damage(
    spec: str,
    db: str = "0",
    *,
    critical: bool = False,
    impale: bool = False,
) -> dict[str, Any]:
    """结算伤害：武器骰 + DB；大成功取满；贯通额外再掷一次武器骰。"""
    db_text = str(db or "0").replace("−", "-")
    db_value = 0
    db_max = 0
    if db_text not in ("", "0"):
        db_value = max(0, roll_expr(db_text))
        db_max = max(0, max_expr(db_text))

    weapon_max = max_expr(spec)
    weapon_roll = roll_expr(spec)

    if critical:
        total = weapon_max + db_max
        parts = [f"{spec}(满 {weapon_max})"]
        if db_max:
            parts.append(f"DB(满 {db_max})")
        breakdown = " + ".join(parts)
    else:
        extra = weapon_roll if impale else 0
        total = weapon_roll + extra + db_value
        parts = [f"{spec}={weapon_roll}"]
        if impale:
            parts.append(f"贯通追加={extra}")
        if db_value:
            parts.append(f"DB={db_value}")
        breakdown = " + ".join(parts)

    return {"spec": spec, "db": db_text, "total": max(0, total), "breakdown": breakdown}


def resolve_melee(
    attacker_skill: int,
    defender: dict[str, Any],
    weapon: dict[str, Any],
    attacker_db: str = "0",
    *,
    attacker_roll: int | None = None,
    defender_roll: int | None = None,
) -> dict[str, Any]:
    """近战/格斗反击对抗：攻击方 vs 防守方（取 闪避/格斗 较高者）。

    可注入玩家出目；未注入的一侧仍由引擎掷骰（敌人闪避/攻击）。
    """
    defender_value = max(
        int(defender.get("dodge") or 0),
        int(defender.get("fight") or 0),
        1,
    )
    if attacker_roll is None:
        a_roll, a_lv = _check(int(attacker_skill))
    else:
        a_roll = max(1, min(int(attacker_roll), 100))
        a_lv = success_level(a_roll, int(attacker_skill))
    if defender_roll is None:
        d_roll, d_lv = _check(defender_value)
    else:
        d_roll = max(1, min(int(defender_roll), 100))
        d_lv = success_level(d_roll, defender_value)

    hit = a_lv >= 2 and (a_lv > d_lv or d_lv == 0)
    result: dict[str, Any] = {
        "kind": "melee",
        "attacker_roll": a_roll,
        "attacker_level": a_lv,
        "defender_roll": d_roll,
        "defender_level": d_lv,
        "defender_value": defender_value,
        "hit": hit,
    }
    if hit:
        db = attacker_db if weapon.get("add_db") else "0"
        result["damage"] = roll_damage(
            weapon["damage"],
            db,
            critical=(a_lv == 5),
            impale=bool(weapon.get("impale")) and a_lv >= 4,
        )
    return result


def resolve_firearm(
    shooter_skill: int,
    band: str,
    weapon: dict[str, Any],
    db: str = "0",
    *,
    player_roll: int | None = None,
) -> dict[str, Any]:
    """射击检定：band ∈ {"基础", "长射程"}；长射程按困难难度（目标值减半）。"""
    if band not in ("基础", "长射程"):
        return {"kind": "firearm", "hit": False, "out_of_range": True, "band": band}

    target = int(shooter_skill) if band == "基础" else max(1, int(shooter_skill) // 2)
    if player_roll is None:
        roll, level = _check(target)
    else:
        roll = max(1, min(int(player_roll), 100))
        level = success_level(roll, target)
    hit = roll <= target

    damage_spec = weapon["damage"]
    if isinstance(damage_spec, dict):
        damage_spec = damage_spec.get(band, next(iter(damage_spec.values())))

    result: dict[str, Any] = {
        "kind": "firearm",
        "band": band,
        "roll": roll,
        "target": target,
        "level": level,
        "hit": hit,
        "weapon": weapon,
    }
    if hit:
        result["damage"] = roll_damage(
            damage_spec,
            db if weapon.get("add_db") else "0",
            critical=(level == 5),
            impale=bool(weapon.get("impale")) and level >= 4,
        )
    return result


def apply_damage(hp: int, damage: int, armor: int = 0) -> dict[str, Any]:
    """扣除护甲后应用伤害。"""
    after_armor = max(0, int(damage) - int(armor))
    hp_after = max(0, int(hp) - after_armor)
    return {"raw": int(damage), "armor": int(armor), "damage": after_armor, "hp_after": hp_after}


def is_major_wound(damage: int, hp_max: int) -> bool:
    """单次伤害 ≥ 最大 HP 的一半即为重伤。"""
    return int(damage) > 0 and int(damage) * 2 >= int(hp_max)


def initiative(dex: int, gun_ready: bool = False) -> int:
    """先攻值 = DEX（持枪待发 +50）。"""
    return int(dex) + (50 if gun_ready else 0)


def initiative_order(actors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按先攻值降序排列；同值时玩家优先，再比名字。

    每个 actor 需含：name, dex, gun_ready?(bool), is_player?(bool)
    返回带 initiative 字段的新列表。
    """
    enriched = []
    for a in actors:
        score = initiative(int(a.get("dex") or 50), bool(a.get("gun_ready")))
        enriched.append({**a, "initiative": score})
    enriched.sort(
        key=lambda x: (x["initiative"], 1 if x.get("is_player") else 0, str(x.get("name") or "")),
        reverse=True,
    )
    return enriched


def con_check(con_value: int, difficulty: str = "regular") -> dict[str, Any]:
    """体质检定（重伤昏迷 / 濒死维持用）。difficulty: regular | hard。"""
    target = int(con_value)
    if difficulty == "hard":
        target = max(1, target // 2)
    roll, level = _check(target)
    return {"roll": roll, "target": target, "success": roll <= target, "level": level}
