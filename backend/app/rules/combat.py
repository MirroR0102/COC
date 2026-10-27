"""近战、射击、伤害与濒死。

出目经 app.rules.dice。玩家的攻击、闪避、反击、射击和急救在没有出目时只返回暂停，
不结算伤害。敌人的攻击骰、所有伤害骰、重伤后的体质检定和濒死维持由引擎掷。
对照：资料/rulebook-kb/keeper/06-combat.md
"""
import random

from app.rules.dice import cap_penalty_escalate_difficulty, draw, formula_max, net_dice, roll_bonus_penalty, roll_formula, skill_check

_EFFECTS = {
    "缴械": "disarmed",
    "击倒": "prone",
    "抱摔": "restrained",
    "拖拽": "moved",
    "持续劣势": "disadvantaged",
    "撞落": "knocked_off",
    "推出窗外": "through_window",
}
# 吸取属性不是单个布尔位，成功后按公式扣属性。旧名「持续伤害」会映射成持续劣势。
_UNSUPPORTED: list[str] = []
_FALL_DICE = {"淤泥": "1D3", "mud": "1D3", "草地": "1D6", "grass": "1D6", "水泥": "1D10", "concrete": "1D10"}
_DRAIN_KEYS = {"STR": "str", "CON": "con", "POW": "pow", "DEX": "dex", "APP": "app"}
_DISADVANTAGE_MODES = {"penalty_on_target", "bonus_vs_target"}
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


def outnumbered_bonus(
    defenses_used_this_round: int = 0,
    defender_attacks_per_round: int = 1,
    immune_outnumbered: bool = False,
) -> int:
    """本轮已用的闪避或反击达到该目标每轮攻击次数时，下一次近战攻击获得 1 枚奖励骰。

    不适用于远程。神话免疫只看 immune_outnumbered，不查怪物表。调用方自己记本轮次数。
    """
    defenses = _count(defenses_used_this_round, "本轮防御次数")
    attacks = _count(defender_attacks_per_round, "每轮攻击次数")
    if immune_outnumbered:
        return 0
    if defenses >= attacks:
        return 1
    return 0


def resolve_melee(
    attacker: dict,
    defender: dict,
    response: str,
    attacker_roll: int | None = None,
    defender_roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    defenses_used_this_round: int = 0,
    defender_attacks_per_round: int = 1,
    immune_outnumbered: bool = False,
) -> dict:
    """近战对抗。response 为反击、闪避或无。无表示目标无法闪避或反击。

    不传奖罚和寡不敌众时，出目方式与原来相同。寡不敌众只给攻击方加 1 枚奖励骰。
    """
    if response not in ("反击", "闪避", "无"):
        raise ValueError("应对须为反击、闪避或无")
    attacker = _clone(attacker)
    defender = _clone(defender)
    budget = _melee_budget(bonus_dice, penalty_dice, defenses_used_this_round, defender_attacks_per_round, immune_outnumbered)
    pool = _pool(queue)
    if not attacker.get("auto") and attacker_roll is None:
        held = _hold("attacker", "攻击", attacker["fight"], attacker, defender)
        return _with_melee_dice(held, budget)
    if attacker_roll is None:
        attacker_roll = _percentile_or_pool(budget, rng, pool)
    attack = skill_check(attacker["fight"], attacker_roll)
    if response != "无" and not defender.get("auto") and defender_roll is None:
        skill_name = "dodge" if response == "闪避" else "fight"
        held = _hold("defender", response, defender[skill_name], attacker, defender)
        held["attacker_roll"] = attacker_roll
        held["attacker_level"] = attack["level"]
        return _with_melee_dice(held, budget)
    if response == "无":
        defense = None
        winner = None if attack["level"] == "大失败" else "attacker"
    else:
        if defender_roll is None:
            defender_roll = draw(100, rng, pool)
        skill_name = "dodge" if response == "闪避" else "fight"
        defense = skill_check(defender[skill_name], defender_roll)
        winner = _opposed(attack["level"], defense["level"], response)
    finished = _finish_melee(attacker, defender, attack["level"], defense["level"] if defense else None, winner, rng, pool)
    return _with_melee_dice(finished, budget)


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
    *,
    defenses_used_this_round: int = 0,
    defender_attacks_per_round: int = 1,
    immune_outnumbered: bool = False,
    disadvantage_mode: str = "penalty_on_target",
    fall_feet: int | None = None,
    fall_surface: str | None = None,
    drain_characteristic: str | None = None,
    drain_formula: str | None = None,
    drain_permanent: bool = True,
    opposed_pow: bool = False,
    attacker_pow_roll: int | None = None,
    defender_pow_roll: int | None = None,
) -> dict:
    """近战战技。成功默认只标记效果。坠落和吸取只在调用方传入对应参数时结算。"""
    effect = _canon_effect(effect)
    defender_effect = _canon_effect(defender_effect) if defender_effect else defender_effect
    if effect == "挣脱咬住":
        return resolve_escape_bite(attacker, defender, attacker_roll, defender_roll, rng, queue)
    if response not in ("反击", "闪避", "战技", "无"):
        raise ValueError("应对须为反击、闪避、战技或无")
    options = {
        "disadvantage_mode": disadvantage_mode,
        "fall_feet": fall_feet,
        "fall_surface": fall_surface,
        "drain_characteristic": drain_characteristic,
        "drain_formula": drain_formula,
        "drain_permanent": drain_permanent,
        "opposed_pow": opposed_pow,
        "pow_won": True,
    }
    _validate_effect_options(effect, defender_effect, options)
    attacker = _clone(attacker)
    defender = _clone(defender)
    extra = outnumbered_bonus(defenses_used_this_round, defender_attacks_per_round, immune_outnumbered)
    budget = maneuver_dice_budget(attacker, defender, bonus_dice + extra, penalty_dice)
    budget["outnumbered_bonus"] = extra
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
    pow_rolls = {"attacker": attacker_pow_roll, "defender": defender_pow_roll}
    held = _pow_gate(attacker, defender, winner, response, effect, defender_effect, opposed_pow, pow_rolls, rng, pool)
    if held:
        held["attacker_roll"] = attacker_roll
        held["defender_roll"] = defender_roll
        held["attacker_level"] = attack["level"]
        held["defender_level"] = defense["level"] if defense else None
        return held
    if opposed_pow and _drain_side(winner, response, effect, defender_effect):
        options["pow_won"] = _drainer_won(attacker, defender, winner, response, effect, defender_effect, pow_rolls)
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
        options,
        rng,
        pool,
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
    accumulated_penalty: int = 0,
    half_hidden: bool = False,
    malfunction: int | None = None,
    fault_kind: str | None = None,
) -> dict:
    """射击不是对抗。失败不造成伤害。枪械不加伤害加值。超射程只有大成功贯穿。

    连射累计惩罚、半遮掩和调用方给出的惩罚加在一起后，第三枚及以后改升难度。
    不传这些字段时，仍是一次普通射击。寡不敌众不会从这里自动加上。
    """
    attacker = _clone(attacker)
    target = _clone(target)
    pool = _pool(queue)
    extra = _count(accumulated_penalty, "连射累计惩罚") + (1 if half_hidden else 0)
    capped = cap_penalty_escalate_difficulty(difficulty, bonus_dice, penalty_dice + extra)
    if not attacker.get("auto") and roll is None:
        held = _hold("attacker", "射击", attacker["shoot"], attacker, target)
        return _with_shot_dice(held, capped, half_hidden)
    if roll is None:
        roll = draw(100, rng, pool) if capped["net"] == 0 else roll_bonus_penalty(capped["bonus_dice"], capped["penalty_dice"], rng)["roll"]
    check = skill_check(attacker["shoot"], roll, capped["difficulty"])
    fault = _shot_fault(roll, malfunction, fault_kind, attacker, target, check, rng, pool)
    if fault is not None:
        return _with_shot_dice(fault, capped, half_hidden)
    if not check["success"]:
        missed = _attack_result(attacker, target, False, 0, False, check["level"], None, None)
        return _with_shot_dice(missed, capped, half_hidden)
    extreme_impale = not (capped["difficulty"] == "极难" and check["level"] != "大成功")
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
    target = apply_damage(target, raw, rng, pool, firearm=True)
    hit = _attack_result(
        attacker,
        target,
        True,
        target["last_damage"],
        check["level"] in _EXTREME,
        check["level"],
        None,
        "attacker",
    )
    hit["raw_damage"] = target.get("raw_damage", raw)
    if target.get("firearm_half_applied"):
        hit["after_half"] = target.get("after_half")
        hit["note"] = "枪械伤害先减半再减护甲"
    return _with_shot_dice(hit, capped, half_hidden)


def resolve_semiauto(
    attacker: dict,
    target: dict,
    shots: int,
    *,
    rolls: list | None = None,
    difficulty: str = "常规",
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    half_hidden: bool = False,
    magazine: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """一轮半自动，只打一个目标。第 i 发（从 0 起）的连射累计惩罚是 i，再交给 resolve_shot。

    不改单发射击在累计惩罚为 0 时的结果。缺任何一发玩家出目就停在这一发，不结算后面的，也不替玩家掷。
    给了弹匣时，本轮最多打到弹匣里的发数；没给弹匣则不追踪弹药。不做故障表。
    """
    declared, fired, truncated = _semiauto_bounds(shots, magazine)
    shooter = _clone(attacker)
    person = _clone(target)
    if fired == 0:
        empty = empty_magazine(shooter, person)
        empty.update({"shots": [], "shot_count": 0, "declared": declared, "truncated": True, "reason": "弹匣不足，本轮没有开火"})
        return empty
    pool = _pool(queue)
    aligned = _align_rolls(rolls, fired)
    settled: list[dict] = []
    for index in range(fired):
        roll = aligned[index]
        if roll is None and shooter.get("auto"):
            roll = _auto_shot_roll(shooter, difficulty, bonus_dice, penalty_dice + index, rng, pool)
        shot = resolve_shot(
            shooter,
            person,
            difficulty,
            roll,
            rng,
            pool,
            bonus_dice,
            penalty_dice,
            index,
            half_hidden,
        )
        shot["shot_index"] = index
        shot["accumulated_penalty"] = index
        if shot.get("pending"):
            pending = dict(shot["pending"])
            pending["shot_index"] = index
            pending["shots"] = fired
            pending["declared"] = declared
            pending["accumulated_penalty"] = index
            pending["rolls"] = [item["roll"] for item in settled]
            return {
                "pending": pending,
                "shots": settled,
                "shot_count": len(settled),
                "declared": declared,
                "truncated": truncated,
                "attacker": shooter,
                "defender": person,
            }
        shot["roll"] = roll
        settled.append(shot)
        shooter = shot["attacker"]
        person = shot["defender"]
    body = {
        "pending": None,
        "shots": settled,
        "shot_count": fired,
        "declared": declared,
        "truncated": truncated,
        "ammo_spent": fired,
        "attacker": shooter,
        "defender": person,
        "hit": any(item.get("hit") for item in settled),
        "damage": sum(int(item.get("damage") or 0) for item in settled),
    }
    if magazine is not None:
        body["magazine_left"] = _count(magazine, "弹匣") - fired
    if truncated:
        body["reason"] = "弹匣不足，后续射击被截断"
    return body


def note_spent_round(result: dict, magazine: int | None, spent: int) -> dict:
    """单发结算完成后补上耗弹。弹匣为空，或这一发还在待掷时，不改原来的结果。"""
    if magazine is None or result.get("pending"):
        return result
    left = _count(magazine, "弹匣")
    result["ammo_spent"] = spent
    result["magazine_left"] = left - spent
    return result


def autofire_burst_capacity(skill: int) -> int:
    """全自动一组弹幕的上限：射击技能的十分之一，向下取整，至少 3 发。短点射不用这个上限。"""
    if isinstance(skill, bool) or not isinstance(skill, int) or skill < 0:
        raise ValueError("射击技能须为非负整数")
    return max(3, skill // 10)


def plan_autofire_barrages(
    skill: int,
    targets: list[dict],
    *,
    mode: str = "full_auto",
    burst_size: int | None = None,
    bullets_per_target: int | None = None,
    magazine: int | None = None,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    difficulty: str = "常规",
) -> dict:
    """把声明的火力拆成弹幕。换目标的间距只浪费弹药，不改变组弹数，也不增加惩罚骰。

    弹匣从前往后截断：先付本组之前的浪费，再发射装得下的子弹。装不下的后续组直接去掉。
    故障还没发生，这里的耗弹是打完计划时的数量。
    """
    if mode not in {"full_auto", "short_burst"}:
        raise ValueError("射击模式须为 full_auto 或 short_burst")
    if not isinstance(targets, list) or not targets:
        raise ValueError("至少要有一个目标")
    capacity = autofire_burst_capacity(skill)
    limit = _burst_limit(mode, capacity, burst_size)
    if mode == "short_burst" and len(targets) != 1:
        raise ValueError("短点射只有一组弹幕，不能带多个目标")
    bonus = _count(bonus_dice, "奖励骰")
    penalty = _count(penalty_dice, "惩罚骰")
    remaining = None if magazine is None else _count(magazine, "弹匣")
    groups: list[dict] = []
    wasted = 0
    spent_bullets = 0
    previous = None
    for index, target in enumerate(targets):
        if not isinstance(target, dict):
            raise ValueError("目标须为对象")
        declared = _declared_bullets(target, mode, limit, bullets_per_target)
        chunks = _chunks(declared, limit)
        for offset, chunk in enumerate(chunks):
            waste = 0 if previous is None or previous == index else _count(target.get("gap", 0), "目标间距")
            if remaining is not None and waste > remaining:
                return _plan_body(mode, capacity, groups, wasted, spent_bullets, remaining, True)
            if remaining is not None:
                remaining -= waste
            take = chunk if remaining is None else min(chunk, remaining)
            if take <= 0:
                return _plan_body(mode, capacity, groups, wasted + waste, spent_bullets, remaining, True)
            if remaining is not None:
                remaining -= take
            wasted += waste
            spent_bullets += take
            check_index = len(groups) + 1
            groups.append(
                {
                    "bullets": take,
                    "target_id": target.get("id", index),
                    "target_index": index,
                    "check_index": check_index,
                    "accumulated_penalty": check_index - 1,
                    "wasted_before": waste,
                    "half_hidden": bool(target.get("half_hidden")),
                    "bonus_dice": bonus + _count(target.get("bonus_dice", 0), "奖励骰"),
                    "penalty_dice": penalty + _count(target.get("penalty_dice", 0), "惩罚骰"),
                    "difficulty": target.get("difficulty") or difficulty,
                }
            )
            previous = index
            if remaining == 0:
                shortened = take < chunk or offset < len(chunks) - 1 or index < len(targets) - 1
                return _plan_body(mode, capacity, groups, wasted, spent_bullets, remaining, shortened)
    return _plan_body(mode, capacity, groups, wasted, spent_bullets, remaining, False)


def resolve_barrage_group(
    attacker: dict,
    target: dict,
    *,
    bullets: int,
    difficulty: str = "常规",
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    accumulated_penalty: int = 0,
    half_hidden: bool = False,
    malfunction: int | None = None,
    fault_kind: str | None = None,
    check_index: int = 1,
    wasted_before: int = 0,
    target_index: int = 0,
) -> dict:
    """结算一组弹幕。检定难度复用 cap_penalty_escalate_difficulty，不在这里另写第三惩罚。

    常规或困难成功命中一半（至少 1 发）。极难成功或大成功全部命中，前一半贯穿。
    难度已经是极难时，极难成功只命中、不贯穿；大成功仍可贯穿，与单发射击一致。
    每发单独减护甲。出目达到故障值时枪没开火，这一组不造成伤害。
    """
    attacker = _clone(attacker)
    person = _clone(target)
    pool = _pool(queue)
    count = _count(bullets, "弹幕弹数")
    if count < 1:
        raise ValueError("弹幕至少 1 发")
    extra = _count(accumulated_penalty, "连射累计惩罚") + (1 if half_hidden else 0)
    capped = cap_penalty_escalate_difficulty(difficulty, bonus_dice, penalty_dice + extra)
    threshold = _malfunction_threshold(malfunction)
    kind = _fault_kind(fault_kind) if threshold is not None else "dud"
    if not attacker.get("auto") and roll is None:
        pending = {
            "side": "attacker",
            "kind": "弹幕",
            "value": attacker["shoot"],
            "check_index": check_index,
            "bullets": count,
            **_shot_fields(capped, half_hidden),
        }
        return _group_shell(
            person,
            target_index,
            count,
            check_index,
            accumulated_penalty,
            wasted_before,
            pending=pending,
        )
    if roll is None:
        roll = draw(100, rng, pool) if capped["net"] == 0 else roll_bonus_penalty(capped["bonus_dice"], capped["penalty_dice"], rng)["roll"]
    check = skill_check(attacker["shoot"], roll, capped["difficulty"])
    jammed = threshold is not None and roll >= threshold
    if jammed:
        rounds = draw(6, rng, pool) if kind == "jam" else 0
        body = _group_shell(
            person,
            target_index,
            count,
            check_index,
            accumulated_penalty,
            wasted_before,
            roll=roll,
            level=check["level"],
            fired=False,
            malfunctioned=True,
            fumble=check["level"] == "大失败",
            jam_rounds=rounds,
            needs_repair=kind == "jam",
            fault_kind=kind,
        )
        body.update(_shot_fields(capped, half_hidden))
        return body
    hits, impales = _volley_hits(check["level"], check["success"], count, capped["difficulty"], bool(attacker.get("impaling")))
    dealt: list[int] = []
    for index in range(hits):
        raw = _bullet_damage(attacker["damage"], index < impales, rng, pool)
        person = apply_damage(person, raw, rng, pool, firearm=True)
        dealt.append(person["last_damage"])
    body = _group_shell(
        person,
        target_index,
        count,
        check_index,
        accumulated_penalty,
        wasted_before,
        roll=roll,
        level=check["level"],
        fired=True,
        hits=hits,
        impales=impales,
        damage=sum(dealt),
        bullet_damage=dealt,
        fumble=check["level"] == "大失败",
    )
    body.update(_shot_fields(capped, half_hidden))
    return body


def resolve_autofire(
    attacker: dict,
    targets: list[dict],
    *,
    mode: str = "full_auto",
    difficulty: str = "常规",
    burst_size: int | None = None,
    bullets_per_target: int | None = None,
    magazine: int | None = None,
    malfunction: int | None = None,
    fault_kind: str | None = None,
    rolls: list[int] | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
) -> dict:
    """一轮全自动或短点射。先规划分组，再按检定顺序结算。故障后不再打后面的组。

    半自动的「每发一个惩罚」不在这里循环，调用方逐发使用 resolve_shot。
    弹匣库存只返回本轮耗弹，不写回会话。
    """
    if not isinstance(attacker, dict) or "shoot" not in attacker:
        raise ValueError("射击者缺少 shoot")
    plan = plan_autofire_barrages(
        attacker["shoot"],
        targets,
        mode=mode,
        burst_size=burst_size,
        bullets_per_target=bullets_per_target,
        magazine=magazine,
        bonus_dice=bonus_dice,
        penalty_dice=penalty_dice,
        difficulty=difficulty,
    )
    people = [_clone(item) for item in targets]
    pool = _pool(queue)
    groups: list[dict] = []
    for planned in plan["groups"]:
        roll = None if rolls is None or planned["check_index"] - 1 >= len(rolls) else rolls[planned["check_index"] - 1]
        outcome = resolve_barrage_group(
            attacker,
            people[planned["target_index"]],
            bullets=planned["bullets"],
            difficulty=planned["difficulty"],
            roll=roll,
            rng=rng,
            queue=pool,
            bonus_dice=planned["bonus_dice"],
            penalty_dice=planned["penalty_dice"],
            accumulated_penalty=planned["accumulated_penalty"],
            half_hidden=planned["half_hidden"],
            malfunction=malfunction,
            fault_kind=fault_kind,
            check_index=planned["check_index"],
            wasted_before=planned["wasted_before"],
            target_index=planned["target_index"],
        )
        if outcome.get("pending"):
            return _autofire_body(attacker, people, plan, groups, pending=outcome["pending"])
        people[planned["target_index"]] = outcome["target"]
        groups.append(outcome)
        if outcome["malfunctioned"]:
            return _autofire_body(attacker, people, plan, groups, stopped=True)
    return _autofire_body(attacker, people, plan, groups)


def _burst_limit(mode: str, capacity: int, burst_size: int | None) -> int:
    if mode == "full_auto":
        return capacity
    if burst_size not in {2, 3}:
        raise ValueError("短点射弹数只能是 2 或 3")
    return burst_size


def _declared_bullets(target: dict, mode: str, limit: int, bullets_per_target: int | None) -> int:
    if mode == "short_burst":
        return limit
    chosen = target["bullets"] if "bullets" in target and target["bullets"] is not None else bullets_per_target
    if chosen is None:
        return limit
    count = _count(chosen, "声明弹数")
    if count < 1:
        raise ValueError("声明弹数至少为 1")
    return count


def _chunks(total: int, limit: int) -> list[int]:
    groups = []
    left = total
    while left > 0:
        take = min(limit, left)
        groups.append(take)
        left -= take
    return groups


def _plan_body(mode: str, capacity: int, groups: list[dict], wasted: int, bullets: int, remaining: int | None, truncated: bool) -> dict:
    return {
        "mode": mode,
        "capacity": capacity,
        "groups": groups,
        "wasted_ammo": wasted,
        "ammo_spent": wasted + bullets,
        "magazine_left": remaining,
        "truncated": truncated,
    }


def _shot_fault(roll, malfunction, fault_kind, attacker, target, check, rng, pool):
    """单发故障用这一发的攻击骰。达到故障值就停火，不再结算伤害。"""
    threshold = _malfunction_threshold(malfunction)
    if threshold is None or roll < threshold:
        return None
    kind = _fault_kind(fault_kind)
    jammed = _attack_result(attacker, target, False, 0, False, check["level"], None, None)
    jammed["roll"] = roll
    jammed["level"] = check["level"]
    jammed["success"] = False
    jammed["malfunctioned"] = True
    jammed["fault_kind"] = kind
    jammed["fired"] = True
    if kind == "jam":
        rounds = draw(6, rng, pool)
        jammed["jam_rounds"] = rounds
        jammed["needs_repair"] = True
        jammed["note"] = f"卡壳。需要 {rounds} 个战斗轮，并做一次成功的机械维修或射击检定才能再开火。本包不逐轮重试。"
    else:
        jammed["jam_rounds"] = 0
        jammed["needs_repair"] = False
        jammed["note"] = "哑弹。这一发没有打出去。"
    return jammed


def _malfunction_threshold(value: int | None) -> int | None:
    if value is None:
        return None
    number = _count(value, "故障值")
    if number == 0:
        return None
    if number > 100:
        raise ValueError("故障值不能大于 100")
    return number


def _fault_kind(kind: str | None) -> str:
    if kind is None or kind in {"dud", "哑弹"}:
        return "dud"
    if kind in {"jam", "卡壳"}:
        return "jam"
    raise ValueError("故障种类须为哑弹或卡壳")


def _volley_hits(level: str, success: bool, bullets: int, difficulty: str, impaling: bool) -> tuple[int, int]:
    if not success:
        return 0, 0
    half = max(1, bullets // 2)
    if level not in _EXTREME:
        return half, 0
    impales = half if impaling and not (difficulty == "极难" and level != "大成功") else 0
    return bullets, impales


def _bullet_damage(weapon: str, impale: bool, rng, pool: list[int]) -> int:
    if not impale:
        return _strike_damage(weapon, _ZERO_BONUS, False, "常规成功", allow_extreme=False, extreme_impale=False, rng=rng, queue=pool)
    return _strike_damage(weapon, _ZERO_BONUS, True, "极难成功", allow_extreme=True, extreme_impale=True, rng=rng, queue=pool)


def _semiauto_bounds(shots: object, magazine: int | None) -> tuple[int, int, bool]:
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1 or shots > 3:
        raise ValueError("半自动连射须为 1 到 3 发")
    if magazine is None:
        return shots, shots, False
    left = _count(magazine, "弹匣")
    fired = min(shots, left)
    return shots, fired, fired < shots


def _align_rolls(rolls: list | None, fired: int) -> list[int | None]:
    if rolls is None:
        return [None] * fired
    if not isinstance(rolls, list):
        raise ValueError("连射出目须为列表")
    aligned: list[int | None] = []
    for item in list(rolls)[:fired]:
        if item is None:
            aligned.append(None)
            continue
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError("连射出目须为整数")
        aligned.append(item)
    while len(aligned) < fired:
        aligned.append(None)
    return aligned


def _auto_shot_roll(attacker: dict, difficulty: str, bonus_dice: int, penalty_dice: int, rng, pool: list[int]) -> int:
    capped = cap_penalty_escalate_difficulty(difficulty, bonus_dice, penalty_dice)
    if capped["net"] == 0:
        return draw(100, rng, pool)
    return roll_bonus_penalty(capped["bonus_dice"], capped["penalty_dice"], rng)["roll"]


def empty_magazine(attacker: dict, target: dict) -> dict:
    return {
        "pending": None,
        "hit": False,
        "damage": 0,
        "truncated": True,
        "ammo_spent": 0,
        "magazine_left": 0,
        "reason": "弹匣不足，本轮没有开火",
        "attacker": attacker,
        "defender": target,
    }


def _shot_fields(capped: dict, half_hidden: bool) -> dict:
    return {
        "difficulty": capped["difficulty"],
        "bonus_dice": capped["bonus_dice"],
        "penalty_dice": capped["penalty_dice"],
        "net": capped["net"],
        "net_kind": capped["net_kind"],
        "escalations": capped["escalations"],
        "half_hidden": bool(half_hidden),
    }


def _group_shell(
    target: dict,
    target_index: int,
    bullets: int,
    check_index: int,
    accumulated_penalty: int,
    wasted_before: int,
    *,
    pending: dict | None = None,
    roll: int | None = None,
    level: str | None = None,
    fired: bool = False,
    hits: int = 0,
    impales: int = 0,
    damage: int = 0,
    bullet_damage: list[int] | None = None,
    malfunctioned: bool = False,
    fumble: bool = False,
    jam_rounds: int | None = None,
    needs_repair: bool = False,
    fault_kind: str | None = None,
) -> dict:
    return {
        "pending": pending,
        "target": target,
        "target_id": target.get("id", target_index),
        "target_index": target_index,
        "bullets": bullets,
        "check_index": check_index,
        "accumulated_penalty": accumulated_penalty,
        "wasted_before": wasted_before,
        "roll": roll,
        "level": level,
        "hit": hits > 0,
        "hits": hits,
        "impales": impales,
        "damage": damage,
        "bullet_damage": bullet_damage or [],
        "fired": fired,
        "malfunctioned": malfunctioned,
        "fumble": fumble,
        "jam_rounds": jam_rounds,
        "needs_repair": needs_repair,
        "fault_kind": fault_kind,
    }


def _autofire_body(attacker: dict, targets: list[dict], plan: dict, groups: list[dict], *, pending: dict | None = None, stopped: bool = False) -> dict:
    wasted = sum(group["wasted_before"] for group in groups)
    fired_bullets = sum(group["bullets"] for group in groups if group["fired"])
    last = groups[-1] if groups else None
    jammed = bool(last and last["malfunctioned"])
    return {
        "pending": pending,
        "mode": plan["mode"],
        "capacity": plan["capacity"],
        "plan": plan,
        "groups": groups,
        "wasted_ammo": wasted,
        "ammo_spent": wasted + fired_bullets,
        "stopped": stopped or jammed,
        "malfunctioned": jammed,
        "fumble": bool(last and last["fumble"] and jammed),
        "jam_rounds": last["jam_rounds"] if jammed else None,
        "needs_repair": bool(last and last["needs_repair"]) if jammed else False,
        "fault_kind": last["fault_kind"] if jammed else None,
        "damage": sum(group["damage"] for group in groups),
        "attacker": _clone(attacker),
        "targets": targets,
    }


def resolve_seek_cover(
    actor: dict,
    roll: int | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    attacks_per_round: int = 1,
    already_attacked_this_round: bool = False,
) -> dict:
    """寻找掩体是一次闪避检定。成功才让射击者承受惩罚；无论成败都失去下一次攻击。

    每轮攻击多于 1 次时，失去全部攻击机会。不造成伤害，也不改生命。
    射击者的惩罚由下一次 resolve_shot(half_hidden=True) 或 penalty_dice 传入，这里不记账。
    """
    attacks = _count(attacks_per_round, "每轮攻击次数")
    if attacks < 1:
        raise ValueError("每轮攻击次数至少为 1")
    actor = _clone(actor)
    if not actor.get("auto") and roll is None:
        return {
            "pending": {"side": "actor", "kind": "寻找掩体", "value": actor["dodge"]},
            "success": False,
            "cover_penalty_on_shooter": False,
            "lose_next_attack": False,
            "lose_all_attacks": False,
            "attacks_lost": 0,
            "actor": actor,
        }
    if roll is None:
        roll = draw(100, rng, _pool(queue))
    check = skill_check(actor["dodge"], roll)
    lose_all = attacks > 1
    return {
        "pending": None,
        "roll": roll,
        "level": check["level"],
        "success": check["success"],
        "cover_penalty_on_shooter": check["success"],
        "lose_next_attack": True,
        "lose_all_attacks": lose_all,
        "attacks_lost": attacks if lose_all else 1,
        "already_attacked_this_round": bool(already_attacked_this_round),
        "actor": actor,
    }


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
    *,
    firearm: bool = False,
) -> dict:
    """先减护甲，再记生命。不记负数。重伤线是最大生命值的一半，奇数向上。

    目标带 firearm_damage_half 且来源是火器或抛射时，先把掷出的伤害向下取整减半，再减整数护甲。
    """
    person = _clone(target)
    person["last_damage"] = 0
    person["raw_damage"] = amount
    person["firearm_half_applied"] = False
    if person.get("dead"):
        return person
    incoming = amount
    if firearm and person.get("firearm_damage_half"):
        incoming = amount // 2
        person["after_half"] = incoming
        person["firearm_half_applied"] = True
    dealt = max(0, incoming - int(person.get("armor", 0)))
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
    options: dict | None = None,
    rng: random.Random | None = None,
    pool: list[int] | None = None,
) -> dict:
    applied = False
    actor = None
    chosen = effect
    extra: dict = {}
    options = options or {}
    pool = pool if pool is not None else []
    if winner == "attacker":
        options["bite_holder_id"] = attacker.get("id")
        applied, chosen, reason, extra = _apply_effect(defender, effect, reason, options, rng, pool)
        actor = "attacker" if applied else None
        if extra.get("bite_held"):
            _mark_bite_holder(attacker, defender, extra)
    elif winner == "defender" and response == "战技":
        options["bite_holder_id"] = defender.get("id")
        applied, chosen, reason, extra = _apply_effect(attacker, defender_effect or "", reason, options, rng, pool)
        actor = "defender" if applied else None
        if extra.get("bite_held"):
            _mark_bite_holder(defender, attacker, extra)
    if extra.get("fall_damage"):
        damage = extra["fall_damage"]
        hit = damage > 0
    if "bite_tick" in extra:
        damage = extra["bite_tick"]
        hit = damage > 0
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
        "outnumbered_bonus": budget.get("outnumbered_bonus", 0),
        "unsupported": list(_UNSUPPORTED),
        **extra,
    }
    return body


def fall_damage_formula(feet: int, surface: str) -> str:
    """表Ⅲ：每满 10 英尺一段。不足 10 英尺没有坠落骰。多段合成一枚骰式，例如 25 英尺水泥是 2D10。"""
    height = _count(feet, "坠落高度")
    if not isinstance(surface, str):
        raise ValueError("落点材质须为淤泥、草地或水泥")
    die = _FALL_DICE.get(surface.strip())
    if not die:
        raise ValueError("落点材质须为淤泥、草地或水泥")
    segments = height // 10
    if segments == 0:
        return "0"
    if segments == 1:
        return die
    return f"{segments}D{die[2:]}"


def apply_drain(
    target: dict,
    characteristic: str,
    formula: str,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
    *,
    permanent: bool = True,
) -> dict:
    """按骰式扣一项属性，最低到 0。不改生命。归零后的死亡或昏迷由调用方处理。"""
    key = _drain_key(characteristic)
    if key not in target:
        raise ValueError(f"人物缺少{characteristic}")
    current = target[key]
    if isinstance(current, bool) or not isinstance(current, int) or current < 0:
        raise ValueError(f"{characteristic}须为非负整数")
    rolled = roll_formula(formula, rng, queue if queue is not None else [])
    drained = min(current, max(0, rolled))
    target[key] = current - drained
    note = "属性已降到 0，归零后果交调用方" if target[key] == 0 else ""
    return {
        "characteristic": key,
        "drain_roll": rolled,
        "drained": drained,
        "remaining": target[key],
        "drain_permanent": permanent,
        "drain_note": note,
    }


def _canon_effect(name: str | None) -> str:
    if name in {"bite_hold", "咬住"}:
        return "咬住"
    if name in {"escape_bite", "挣脱咬住"}:
        return "挣脱咬住"
    if name in {"blood_drain_hold", "紧咬吸血"}:
        return "紧咬吸血"
    return name or ""


def resolve_escape_bite(
    attacker: dict,
    defender: dict,
    attacker_roll: int | None,
    defender_roll: int | None,
    rng: random.Random | None,
    queue: list[int] | None,
) -> dict:
    """对抗 STR 挣脱咬住或紧咬。成功清标记；失败再受一轮持续效果。"""
    attacker = _clone(attacker)
    defender = _clone(defender)
    victim, holder = _bite_pair(attacker, defender)
    if victim is None or holder is None:
        raise ValueError("没有被咬住")
    if isinstance(attacker.get("str"), bool) or not isinstance(attacker.get("str"), int) or isinstance(defender.get("str"), bool) or not isinstance(defender.get("str"), int):
        raise ValueError("挣脱咬住需要双方的力量")
    pool = _pool(queue)
    if not attacker.get("auto") and attacker_roll is None:
        held = _hold("attacker", "挣脱", attacker["str"], attacker, defender)
        held["pending"]["effect"] = "挣脱咬住"
        return held
    if attacker_roll is None:
        attacker_roll = draw(100, rng, pool)
    attack = skill_check(attacker["str"], attacker_roll)
    if not defender.get("auto") and defender_roll is None:
        held = _hold("defender", "挣脱", defender["str"], attacker, defender)
        held["attacker_roll"] = attacker_roll
        held["attacker_level"] = attack["level"]
        held["pending"]["effect"] = "挣脱咬住"
        return held
    if defender_roll is None:
        defender_roll = draw(100, rng, pool)
    defense = skill_check(defender["str"], defender_roll)
    winner = _opposed(attack["level"], defense["level"], "反击")
    extra: dict = {"effect": "挣脱咬住", "bite_kind": victim.get("bite_kind") or "ghoul"}
    damage = 0
    if winner == "attacker":
        _clear_bite(attacker)
        _clear_bite(defender)
        extra["applied"] = True
        extra["bite_cleared"] = True
        extra["reason"] = "挣脱了撕咬。"
        applied = True
    else:
        extra["applied"] = False
        extra["bite_cleared"] = False
        extra["reason"] = "没有挣脱。"
        applied = False
        kind = victim.get("bite_kind") or "ghoul"
        if kind == "byakhee":
            info = apply_drain(victim, "STR", "3D10", rng, pool)
            extra.update(info)
            if victim.get("str") == 0:
                victim["dead"] = True
                victim["hp"] = 0
            extra["reason"] = _join(extra["reason"], f"本回合吸血 {info['drained']} 点力量。")
        else:
            raw = roll_formula("1D4", rng, pool)
            updated = apply_damage(victim, raw, rng, pool)
            victim.clear()
            victim.update(updated)
            damage = victim.get("last_damage", 0)
            extra["bite_tick"] = damage
            extra["reason"] = _join(extra["reason"], f"本回合撕咬 {damage}。")
    extra["unsupported"] = list(_UNSUPPORTED)
    extra["build_gap"] = 0
    extra["build_penalty"] = 0
    extra["bonus_dice"] = 0
    extra["penalty_dice"] = 0
    extra["net"] = 0
    extra["net_kind"] = "none"
    extra["outnumbered_bonus"] = 0
    extra["actor"] = "attacker" if applied else None
    body = _attack_result(attacker, defender, damage > 0, damage, False, attack["level"], defense["level"], winner)
    body["possible"] = True
    body["maneuver_result"] = extra
    return body


def _bite_pair(left: dict, right: dict) -> tuple[dict | None, dict | None]:
    if left.get("bite_held"):
        return left, right
    if right.get("bite_held"):
        return right, left
    if right.get("bite_holding"):
        return left, right
    if left.get("bite_holding"):
        return right, left
    return None, None


def _clear_bite(person: dict) -> None:
    for key in ("bite_held", "bite_holding", "bite_holder_id", "bite_target_id", "bite_kind", "bite_damage"):
        person.pop(key, None)


def _mark_bite_holder(holder: dict, victim: dict, extra: dict) -> None:
    holder["bite_holding"] = True
    holder["bite_target_id"] = victim.get("id")
    holder["bite_kind"] = extra.get("bite_kind") or "ghoul"
    holder["bite_damage"] = extra.get("bite_damage")


def _apply_bite_hold(target: dict, reason: str, options: dict, rng, pool: list[int], *, kind: str) -> tuple[bool, str, str, dict]:
    holder = options.get("bite_holder_id") or ""
    target["bite_held"] = True
    target["bite_holder_id"] = holder
    target["bite_kind"] = kind
    extra = {"bite_held": True, "bite_holder_id": holder, "bite_kind": kind}
    if kind == "byakhee":
        target["bite_damage"] = "3D10"
        extra["bite_damage"] = "3D10"
        info = apply_drain(target, "STR", "3D10", rng, pool)
        extra.update(info)
        if target.get("str") == 0:
            target["dead"] = True
            target["hp"] = 0
        note = f"紧咬吸血，本回合吸取 {info['drained']} 点力量。每日回血未做。"
        extra["kp_note"] = note
        return True, "紧咬吸血", _join(reason, note), extra
    target["bite_damage"] = "1D4"
    extra["bite_damage"] = "1D4"
    raw = roll_formula("1D4", rng, pool)
    updated = apply_damage(target, raw, rng, pool)
    target.clear()
    target.update(updated)
    extra["bite_tick"] = target.get("last_damage", 0)
    note = f"咬住后本回合撕咬 {extra['bite_tick']}。守秘人应停用该食尸鬼本轮剩余爪击。"
    extra["kp_note"] = note
    return True, "咬住", _join(reason, note), extra


def _apply_effect(target: dict, effect: str, reason: str, options: dict, rng, pool: list[int]) -> tuple[bool, str, str, dict]:
    # 「持续伤害」是旧名。映射成持续劣势，避免被当成每轮扣血。
    alias = effect == "持续伤害"
    name = "持续劣势" if alias else effect
    if alias:
        reason = _join(reason, "旧名持续伤害已按持续劣势记账，不表示每轮扣血。")
    if name == "持续劣势":
        mode = options.get("disadvantage_mode") or "penalty_on_target"
        if mode not in _DISADVANTAGE_MODES:
            raise ValueError("持续劣势方向须为 penalty_on_target 或 bonus_vs_target")
        target["disadvantaged"] = True
        target["disadvantage_mode"] = mode
        return True, "持续劣势", reason, {"disadvantage_mode": mode}
    if name == "撞落":
        target["knocked_off"] = True
        target["moved"] = True
        return True, name, reason, _maybe_fall(target, options, rng, pool)
    if name == "推出窗外":
        target["through_window"] = True
        target["knocked_off"] = True
        target["moved"] = True
        return True, name, reason, _maybe_fall(target, options, rng, pool)
    if name == "咬住":
        return _apply_bite_hold(target, reason, options, rng, pool, kind="ghoul")
    if name == "紧咬吸血":
        return _apply_bite_hold(target, reason, options, rng, pool, kind="byakhee")
    if name == "吸取属性":
        if options.get("opposed_pow") and not options.get("pow_won"):
            return False, name, _join(reason, "POW 对抗未取胜，未吸取属性"), {"drained": 0}
        info = apply_drain(
            target,
            options["drain_characteristic"],
            options["drain_formula"],
            rng,
            pool,
            permanent=bool(options.get("drain_permanent", True)),
        )
        return True, name, _join(reason, info["drain_note"]), info
    flag = _EFFECTS.get(name)
    if flag:
        target[flag] = True
        return True, name, reason, {}
    if effect:
        return False, effect, "该战技效果尚未实现，对抗结果仍然有效", {}
    return False, effect, reason or "没有写明战技效果", {}


def _maybe_fall(target: dict, options: dict, rng, pool: list[int]) -> dict:
    feet = options.get("fall_feet")
    surface = options.get("fall_surface")
    if feet is None and surface is None:
        return {}
    formula = fall_damage_formula(feet, surface)
    raw = roll_formula(formula, rng, pool)
    updated = apply_damage(target, raw, rng, pool)
    target.clear()
    target.update(updated)
    return {"fall_formula": formula, "fall_damage": target.get("last_damage", 0)}


def _validate_effect_options(effect: str | None, defender_effect: str | None, options: dict) -> None:
    for raw in (effect, defender_effect):
        if not raw:
            continue
        name = "持续劣势" if raw == "持续伤害" else raw
        if name == "持续劣势" and options["disadvantage_mode"] not in _DISADVANTAGE_MODES:
            raise ValueError("持续劣势方向须为 penalty_on_target 或 bonus_vs_target")
        if name in {"撞落", "推出窗外"}:
            feet = options["fall_feet"]
            surface = options["fall_surface"]
            if (feet is None) != (surface is None):
                raise ValueError("坠落需要同时给出高度和材质")
            if feet is not None:
                fall_damage_formula(feet, surface)
        if name == "吸取属性":
            if not options["drain_characteristic"] or not options["drain_formula"]:
                raise ValueError("吸取属性需要 drain_characteristic 与 drain_formula")
            _drain_key(options["drain_characteristic"])


def _drain_key(characteristic: str) -> str:
    if not isinstance(characteristic, str):
        raise ValueError("吸取属性只接受 STR、CON、POW、DEX、APP")
    key = _DRAIN_KEYS.get(characteristic.strip().upper())
    if not key:
        raise ValueError("吸取属性只接受 STR、CON、POW、DEX、APP")
    return key


def _canonical_name(effect: str | None) -> str:
    if effect == "持续伤害":
        return "持续劣势"
    return effect or ""


def _drain_side(winner: str | None, response: str, effect: str, defender_effect: str | None) -> str | None:
    if winner == "attacker" and _canonical_name(effect) == "吸取属性":
        return "attacker"
    if winner == "defender" and response == "战技" and _canonical_name(defender_effect) == "吸取属性":
        return "defender"
    return None


def _pow_gate(attacker, defender, winner, response, effect, defender_effect, opposed, rolls, rng, pool) -> dict | None:
    side = _drain_side(winner, response, effect, defender_effect) if opposed else None
    if not side:
        return None
    drainer = attacker if side == "attacker" else defender
    victim = defender if side == "attacker" else attacker
    if "pow" not in drainer or "pow" not in victim:
        raise ValueError("POW 对抗需要双方的 pow")
    own = "attacker" if side == "attacker" else "defender"
    other = "defender" if side == "attacker" else "attacker"
    if rolls[own] is None and not drainer.get("auto"):
        return _hold(side, "POW", drainer["pow"], attacker, defender)
    if rolls[own] is None:
        rolls[own] = draw(100, rng, pool)
    if rolls[other] is None and not victim.get("auto"):
        return _hold(other, "POW", victim["pow"], attacker, defender)
    if rolls[other] is None:
        rolls[other] = draw(100, rng, pool)
    return None


def _drainer_won(attacker, defender, winner, response, effect, defender_effect, rolls) -> bool:
    side = _drain_side(winner, response, effect, defender_effect)
    if side is None:
        return False
    drainer = attacker if side == "attacker" else defender
    victim = defender if side == "attacker" else attacker
    drainer_roll = rolls["attacker"] if side == "attacker" else rolls["defender"]
    victim_roll = rolls["defender"] if side == "attacker" else rolls["attacker"]
    contest = _opposed(skill_check(drainer["pow"], drainer_roll)["level"], skill_check(victim["pow"], victim_roll)["level"], "反击")
    return contest == "attacker"


def _join(reason: str, note: str) -> str:
    if not note:
        return reason
    if not reason:
        return note
    return f"{reason} {note}"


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


def _count(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value


def _melee_budget(bonus_dice: int, penalty_dice: int, defenses: int, attacks: int, immune: bool) -> dict:
    extra = outnumbered_bonus(defenses, attacks, immune)
    info = net_dice(bonus_dice + extra, penalty_dice)
    info["outnumbered_bonus"] = extra
    return info


def _percentile_or_pool(budget: dict, rng: random.Random | None, pool: list[int]) -> int:
    if budget["net"] == 0:
        return draw(100, rng, pool)
    return roll_bonus_penalty(budget["bonus_dice"], budget["penalty_dice"], rng)["roll"]


def _with_melee_dice(result: dict, budget: dict) -> dict:
    fields = {
        "bonus_dice": budget["bonus_dice"],
        "penalty_dice": budget["penalty_dice"],
        "net": budget["net"],
        "net_kind": budget["net_kind"],
        "outnumbered_bonus": budget["outnumbered_bonus"],
    }
    if isinstance(result.get("pending"), dict):
        result["pending"].update(fields)
    else:
        result.update(fields)
    return result


def _with_shot_dice(result: dict, capped: dict, half_hidden: bool) -> dict:
    fields = {
        "difficulty": capped["difficulty"],
        "bonus_dice": capped["bonus_dice"],
        "penalty_dice": capped["penalty_dice"],
        "net": capped["net"],
        "net_kind": capped["net_kind"],
        "escalations": capped["escalations"],
        "half_hidden": bool(half_hidden),
    }
    if isinstance(result.get("pending"), dict):
        result["pending"].update(fields)
    else:
        result.update(fields)
    return result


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
