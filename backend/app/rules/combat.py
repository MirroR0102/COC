"""近战、射击、伤害与濒死。

出目经 app.rules.dice。玩家的攻击、闪避、反击、射击和急救在没有出目时只返回暂停，
不结算伤害。敌人的攻击骰、所有伤害骰、重伤后的体质检定和濒死维持由引擎掷。
对照：资料/rulebook-kb/keeper/06-combat.md
"""
import random

from app.rules.dice import draw, formula_max, net_dice, roll_bonus_penalty, roll_formula, skill_check

_EFFECTS = {"缴械": "disarmed", "击倒": "prone", "抱摔": "restrained", "拖拽": "moved"}
_UNSUPPORTED = ["撞落", "推出窗外", "吸取属性", "寡不敌众", "持续伤害"]
_FAIL = {"失败", "大失败"}
_EXTREME = {"极难成功", "大成功"}
_RANK = {"大失败": 0, "失败": 1, "常规成功": 2, "困难成功": 3, "极难成功": 4, "大成功": 5}
_ZERO_BONUS = {"dice": 0, "sides": 0, "flat": 0}


def turn_order(combatants: list[dict]) -> list[str]:
    """敏捷从高到低。持平则格斗技能高者先。已准备开火的枪械在排序时敏捷 +50。"""
    living = [person for person in combatants if not person.get("dead")]

    def key(person: dict) -> tuple:
        initiative = person["dex"] + (50 if person.get("firearm_ready") else 0)
        return (-initiative, -person.get("fight", 0), str(person.get("id", "")))

    return [person["id"] for person in sorted(living, key=key)]


def resolve_melee(
    attacker: dict,
    defender: dict,
    response: str,
    attacker_roll: int | None = None,
    defender_roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """近战对抗。response 为反击、闪避或无。无表示目标无法闪避或反击。"""
    if response not in ("反击", "闪避", "无"):
        raise ValueError("应对须为反击、闪避或无")
    attacker = _clone(attacker)
    defender = _clone(defender)
    pool = _pool(queue)
    if not attacker.get("auto") and attacker_roll is None:
        return _hold("attacker", "攻击", attacker["fight"], attacker, defender)
    if attacker_roll is None:
        attacker_roll = draw(100, rng, pool)
    attack = skill_check(attacker["fight"], attacker_roll)
    if response != "无" and not defender.get("auto") and defender_roll is None:
        skill_name = "dodge" if response == "闪避" else "fight"
        held = _hold("defender", response, defender[skill_name], attacker, defender)
        held["attacker_roll"] = attacker_roll
        held["attacker_level"] = attack["level"]
        return held
    if response == "无":
        defense = None
        winner = None if attack["level"] == "大失败" else "attacker"
    else:
        if defender_roll is None:
            defender_roll = draw(100, rng, pool)
        skill_name = "dodge" if response == "闪避" else "fight"
        defense = skill_check(defender[skill_name], defender_roll)
        winner = _opposed(attack["level"], defense["level"], response)
    return _finish_melee(attacker, defender, attack["level"], defense["level"] if defense else None, winner, rng, pool)


def maneuver_dice_budget(actor: dict, target: dict, bonus_dice: int = 0, penalty_dice: int = 0) -> dict:
    """体格每低 1 级加 1 枚惩罚骰，低 3 级或更多则无法发动。额外奖罚再互相抵消。"""
    gap = _build(target) - _build(actor)
    possible = gap < 3
    build_penalty = max(0, gap) if possible else 0
    info = net_dice(bonus_dice, penalty_dice + build_penalty)
    return {**info, "possible": possible, "build_gap": gap, "build_penalty": build_penalty}


def resolve_maneuver(
    attacker: dict,
    defender: dict,
    response: str,
    effect: str,
    attacker_roll: int | None = None,
    defender_roll: int | None = None,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    defender_effect: str | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """近战战技。成功只标记效果，不另造伤害。反击成功仍按普通近战伤害结算。"""
    if response not in ("反击", "闪避", "战技", "无"):
        raise ValueError("应对须为反击、闪避、战技或无")
    attacker = _clone(attacker)
    defender = _clone(defender)
    budget = maneuver_dice_budget(attacker, defender, bonus_dice, penalty_dice)
    if not budget["possible"]:
        return _maneuver_body(
            attacker,
            defender,
            None,
            None,
            None,
            False,
            0,
            False,
            effect,
            defender_effect,
            budget,
            "体格差达到 3 级或以上，战技无法实现",
        )
    pool = _pool(queue)
    if not attacker.get("auto") and attacker_roll is None:
        held = _hold("attacker", "战技", attacker["fight"], attacker, defender)
        held["pending"].update(_public_dice(budget), effect=effect)
        return held
    if attacker_roll is None:
        attacker_roll = roll_bonus_penalty(budget["bonus_dice"], budget["penalty_dice"], rng)["roll"]
    attack = skill_check(attacker["fight"], attacker_roll)
    defender_budget = _defender_budget(defender, attacker, response)
    if response != "无" and defender_budget["possible"] and not defender.get("auto") and defender_roll is None:
        skill_name = "dodge" if response == "闪避" else "fight"
        held = _hold("defender", response, defender[skill_name], attacker, defender)
        held["attacker_roll"] = attacker_roll
        held["attacker_level"] = attack["level"]
        held["pending"].update(_public_dice(defender_budget), effect=effect)
        return held
    defense = None
    if response == "无" or not defender_budget["possible"]:
        winner = None if attack["level"] == "大失败" else "attacker"
        counter_note = "对方的战技反击因体格无法实现" if response == "战技" and not defender_budget["possible"] else ""
    else:
        if defender_roll is None:
            if defender_budget["net"] == 0:
                defender_roll = draw(100, rng, pool)
            else:
                defender_roll = roll_bonus_penalty(defender_budget["bonus_dice"], defender_budget["penalty_dice"], rng)["roll"]
        skill_name = "dodge" if response == "闪避" else "fight"
        defense = skill_check(defender[skill_name], defender_roll)
        winner = _opposed(attack["level"], defense["level"], "反击" if response == "战技" else response)
        counter_note = ""
    damage = 0
    maximized = False
    if response == "反击" and winner == "defender":
        raw = _strike_damage(
            defender["damage"],
            defender.get("db") or _ZERO_BONUS,
            defender.get("impaling", False),
            defense["level"] if defense else "失败",
            allow_extreme=False,
            extreme_impale=False,
            rng=rng,
            queue=pool,
        )
        attacker = apply_damage(attacker, raw, rng, pool)
        damage = attacker["last_damage"]
    return _maneuver_body(
        attacker,
        defender,
        attack["level"],
        defense["level"] if defense else None,
        winner,
        damage > 0,
        damage,
        maximized,
        effect,
        defender_effect,
        budget,
        counter_note,
        response,
    )


def resolve_shot(
    attacker: dict,
    target: dict,
    difficulty: str = "常规",
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
) -> dict:
    """射击不是对抗。失败不造成伤害。枪械不加伤害加值。超射程只有大成功贯穿。"""
    attacker = _clone(attacker)
    target = _clone(target)
    pool = _pool(queue)
    dice = net_dice(bonus_dice, penalty_dice)
    if not attacker.get("auto") and roll is None:
        held = _hold("attacker", "射击", attacker["shoot"], attacker, target)
        held["pending"].update(bonus_dice=dice["bonus_dice"], penalty_dice=dice["penalty_dice"], net=dice["net"], net_kind=dice["net_kind"])
        return held
    if roll is None:
        roll = draw(100, rng, pool) if dice["net"] == 0 else roll_bonus_penalty(dice["bonus_dice"], dice["penalty_dice"], rng)["roll"]
    check = skill_check(attacker["shoot"], roll, difficulty)
    if not check["success"]:
        return _attack_result(attacker, target, False, 0, False, check["level"], None, None)
    extreme_impale = not (difficulty == "极难" and check["level"] != "大成功")
    raw = _strike_damage(
        attacker["damage"],
        _ZERO_BONUS,
        attacker.get("impaling", False),
        check["level"],
        allow_extreme=True,
        extreme_impale=extreme_impale,
        rng=rng,
        queue=pool,
    )
    target = apply_damage(target, raw, rng, pool)
    return _attack_result(
        attacker,
        target,
        True,
        target["last_damage"],
        check["level"] in _EXTREME,
        check["level"],
        None,
        "attacker",
    )


def resolve_first_aid(
    actor: dict,
    target: dict,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """急救成功把濒死稳定在 1 点临时生命，不因此发动攻击。普通伤只恢复 1 点，且只能尝试一次。"""
    actor = _clone(actor)
    target = _clone(target)
    if not actor.get("auto") and roll is None:
        return {"pending": {"side": "actor", "kind": "急救", "value": actor["first_aid"]}, "success": False, "target": target}
    if roll is None:
        roll = draw(100, _rng(rng), _pool(queue))
    check = skill_check(actor["first_aid"], roll)
    if not check["success"]:
        return {"pending": None, "success": False, "level": check["level"], "target": target}
    if target.get("dying"):
        target["hp"] = 1
        target["dying"] = False
        target["stabilized"] = True
        target["unconscious"] = False
    else:
        if target.get("first_aid_used"):
            raise ValueError("非濒死的急救只能尝试一次")
        target["first_aid_used"] = True
        target["hp"] = min(target["max_hp"], target["hp"] + 1)
        if target["hp"] > 0 and not target.get("major_wound"):
            target["unconscious"] = False
    return {"pending": None, "success": True, "level": check["level"], "target": target}


def resolve_medicine(
    actor: dict,
    target: dict,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """濒死必须先急救稳定，医学才能回复 1D3 并擦除濒死。"""
    actor = _clone(actor)
    target = _clone(target)
    if target.get("dying") and not target.get("stabilized"):
        return {"pending": None, "success": False, "reason": "须先急救", "target": target}
    if not actor.get("auto") and roll is None:
        return {"pending": {"side": "actor", "kind": "医学", "value": actor["medicine"]}, "success": False, "target": target}
    pool = _pool(queue)
    if roll is None:
        roll = draw(100, _rng(rng), pool)
    check = skill_check(actor["medicine"], roll)
    if not check["success"]:
        return {"pending": None, "success": False, "level": check["level"], "target": target}
    heal = roll_formula("1D3", _rng(rng), pool)
    target["hp"] = min(target["max_hp"], target["hp"] + heal)
    target["stabilized"] = False
    target["dying"] = False
    if target["hp"] > 0:
        target["unconscious"] = False
    return {"pending": None, "success": True, "level": check["level"], "heal": heal, "target": target}


def apply_damage(
    target: dict,
    amount: int,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """先减护甲，再记生命。不记负数。重伤线是最大生命值的一半，奇数向上。"""
    person = _clone(target)
    person["last_damage"] = 0
    if person.get("dead"):
        return person
    dealt = max(0, amount - int(person.get("armor", 0)))
    person["last_damage"] = dealt
    if dealt == 0:
        return person
    if dealt > person["max_hp"]:
        person.update(hp=0, dead=True, dying=False, unconscious=True)
        return person
    was_unconscious = bool(person.get("unconscious"))
    if dealt >= _major_line(person["max_hp"]):
        person["major_wound"] = True
        person["prone"] = True
    person["hp"] = max(0, person["hp"] - dealt)
    if person["hp"] == 0 and person.get("major_wound"):
        just_dying = not person.get("dying")
        person["dying"] = True
        person["unconscious"] = True
        if just_dying:
            person["dying_round"] = person.get("round", 1)
        return person
    if person["hp"] == 0:
        person["unconscious"] = True
        return person
    if person.get("major_wound") and not was_unconscious and dealt >= _major_line(person["max_hp"]):
        con_roll = draw(100, _rng(rng), _pool(queue))
        person["con_roll"] = con_roll
        if not skill_check(person["con"], con_roll)["success"]:
            person["unconscious"] = True
    return person


def end_round(combatants: list[dict], round_no: int, rng: random.Random | None = None, queue: list[int] | None = None) -> list[dict]:
    """濒死角色在倒下之后的每一轮结束时做体质维持。失败即死。"""
    pool = _pool(queue)
    result = []
    for raw in combatants:
        person = _clone(raw)
        if person.get("dying") and not person.get("dead") and person.get("dying_round", round_no) < round_no:
            con_roll = draw(100, _rng(rng), pool)
            person["con_roll"] = con_roll
            if not skill_check(person["con"], con_roll)["success"]:
                person["dead"] = True
                person["dying"] = False
                person["hp"] = 0
        result.append(person)
    return result


def finish_helpless(target: dict) -> dict:
    """对已经昏迷或濒死的角色给予致命一击，按书中应当成功。"""
    person = _clone(target)
    if not person.get("unconscious") and not person.get("dying"):
        raise ValueError("目标仍能反抗")
    person["dead"] = True
    person["hp"] = 0
    person["dying"] = False
    person["unconscious"] = True
    return person


def _finish_melee(attacker, defender, attack_level, defense_level, winner, rng, queue) -> dict:
    maximized = False
    if winner == "attacker":
        raw = _strike_damage(
            attacker["damage"],
            attacker.get("db") or _ZERO_BONUS,
            attacker.get("impaling", False),
            attack_level,
            allow_extreme=True,
            extreme_impale=True,
            rng=rng,
            queue=queue,
        )
        defender = apply_damage(defender, raw, rng, queue)
        damage = defender["last_damage"]
        maximized = attack_level in _EXTREME
        hit = True
    elif winner == "defender":
        raw = _strike_damage(
            defender["damage"],
            defender.get("db") or _ZERO_BONUS,
            defender.get("impaling", False),
            defense_level,
            allow_extreme=False,
            extreme_impale=False,
            rng=rng,
            queue=queue,
        )
        attacker = apply_damage(attacker, raw, rng, queue)
        damage = attacker["last_damage"]
        hit = True
    else:
        damage = 0
        hit = False
    return _attack_result(attacker, defender, hit, damage, maximized, attack_level, defense_level, winner)


def _strike_damage(weapon, bonus, impaling, level, *, allow_extreme, extreme_impale, rng, queue) -> int:
    boosted = allow_extreme and level in _EXTREME
    if not boosted:
        return max(0, roll_formula(weapon, _rng(rng), queue) + _roll_bonus(bonus, rng, queue, maximize=False))
    extra = roll_formula(weapon, _rng(rng), queue) if impaling and extreme_impale else 0
    return max(0, extra + formula_max(weapon) + _roll_bonus(bonus, rng, queue, maximize=True))


def _roll_bonus(bonus: dict, rng, queue, *, maximize: bool) -> int:
    dice = int(bonus.get("dice", 0))
    sides = int(bonus.get("sides", 0))
    flat = int(bonus.get("flat", 0))
    if dice <= 0:
        return flat
    if maximize:
        return dice * sides + flat
    return flat + sum(draw(sides, _rng(rng), queue) for _ in range(dice))


def _opposed(attack_level: str, defense_level: str, response: str) -> str | None:
    if attack_level in _FAIL and defense_level in _FAIL:
        return None
    if _RANK[attack_level] > _RANK[defense_level]:
        return "attacker"
    if _RANK[defense_level] > _RANK[attack_level]:
        return "defender" if response == "反击" else None
    return "attacker" if response == "反击" else None


def _major_line(max_hp: int) -> int:
    if isinstance(max_hp, bool) or not isinstance(max_hp, int) or max_hp < 1:
        raise ValueError("最大生命值至少为 1")
    return (max_hp + 1) // 2


def _build(person: dict) -> int:
    value = person.get("build", 0)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("体格须为整数")
    return value


def _public_dice(info: dict) -> dict:
    return {
        "bonus_dice": info["bonus_dice"],
        "penalty_dice": info["penalty_dice"],
        "net": info["net"],
        "net_kind": info["net_kind"],
        "build_gap": info.get("build_gap", 0),
        "build_penalty": info.get("build_penalty", 0),
    }


def _defender_budget(defender: dict, attacker: dict, response: str) -> dict:
    if response == "战技":
        return maneuver_dice_budget(defender, attacker, 0, 0)
    info = net_dice(0, 0)
    return {**info, "possible": True, "build_gap": 0, "build_penalty": 0}


def _maneuver_body(
    attacker,
    defender,
    attack_level,
    defense_level,
    winner,
    hit,
    damage,
    maximized,
    effect,
    defender_effect,
    budget,
    reason,
    response: str = "无",
) -> dict:
    applied = False
    actor = None
    chosen = effect
    if winner == "attacker":
        applied, chosen, reason = _apply_effect(defender, effect, reason)
        actor = "attacker" if applied else None
    elif winner == "defender" and response == "战技":
        applied, chosen, reason = _apply_effect(attacker, defender_effect or "", reason)
        actor = "defender" if applied else None
    body = _attack_result(attacker, defender, hit, damage, maximized, attack_level, defense_level, winner)
    body["possible"] = budget["possible"]
    body["maneuver_result"] = {
        "effect": chosen,
        "applied": applied,
        "actor": actor,
        "reason": reason,
        "build_gap": budget["build_gap"],
        "build_penalty": budget["build_penalty"],
        "bonus_dice": budget["bonus_dice"],
        "penalty_dice": budget["penalty_dice"],
        "net": budget["net"],
        "net_kind": budget["net_kind"],
        "unsupported": list(_UNSUPPORTED),
    }
    return body


def _apply_effect(target: dict, effect: str, reason: str) -> tuple[bool, str, str]:
    flag = _EFFECTS.get(effect)
    if flag:
        target[flag] = True
        return True, effect, reason
    if effect:
        return False, effect, "该战技效果尚未实现，对抗结果仍然有效"
    return False, effect, reason or "没有写明战技效果"


def _hold(side: str, kind: str, value: int, attacker: dict, defender: dict) -> dict:
    return {
        "pending": {"side": side, "kind": kind, "value": value},
        "hit": False,
        "damage": 0,
        "maximized": False,
        "winner": None,
        "attacker": attacker,
        "defender": defender,
    }


def _attack_result(attacker, defender, hit, damage, maximized, attack_level, defense_level, winner) -> dict:
    return {
        "pending": None,
        "hit": hit,
        "damage": damage,
        "maximized": maximized,
        "winner": winner,
        "attacker_level": attack_level,
        "defender_level": defense_level,
        "attacker": attacker,
        "defender": defender,
    }


def _clone(person: dict) -> dict:
    copied = dict(person)
    bonus = copied.get("db")
    if isinstance(bonus, dict):
        copied["db"] = dict(bonus)
    return copied


def _pool(queue: list[int] | None) -> list[int]:
    return queue if queue is not None else []


def _rng(rng: random.Random | None) -> random.Random:
    return rng or random.Random()
