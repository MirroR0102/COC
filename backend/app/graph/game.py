"""KP 主图。

玩家的技能、攻击、闪避、射击、急救、医学、理智和智力检定，在出目到达之前只暂停。
暂停期间不调用叙事，也不检索条文。出目可以由玩家提交，也可以点一次由规则引擎掷 d100。
敌人的攻击骰、伤害骰、理智损失骰仍由规则引擎掷。叙事只能在结算之后发生。
检索只给叙事补一两句摘录，不改出目、伤害、理智或成功等级。
"""
from __future__ import annotations

import random
from typing import Callable, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from app.config import get_settings
from app.knowledge.search import search_knowledge
from app.rules.combat import empty_magazine, maneuver_dice_budget, note_spent_round, resolve_first_aid, resolve_maneuver, resolve_medicine, resolve_melee, resolve_semiauto, resolve_shot
from app.rules.dice import cap_penalty_escalate_difficulty, net_dice, roll_bonus_penalty, roll_d100, skill_check
from app.rules.sanity import resolve_insanity_insight, resolve_mania_roll, resolve_phobia_roll, resolve_sanity
from app.rules.symptom_penalty import symptom_penalty_dice

Narrator = Callable[[dict, dict], str]


class TurnState(TypedDict, total=False):
    action: dict
    pending: dict | None
    resolution: dict | None
    narration: str
    events: list


def build_graph(narrator: Narrator | None = None):
    """编译 KP 图：结算节点在前，叙事节点只在没有 pending 时进入。"""
    voice = narrator or stub_narrator
    graph = StateGraph(TurnState)
    graph.add_node("play", _play)
    graph.add_node("narrate", lambda state: _narrate(state, voice))
    graph.add_edge(START, "play")
    graph.add_conditional_edges("play", _route, {"stop": END, "narrate": "narrate"})
    graph.add_edge("narrate", END)
    return graph.compile()


_COMBAT_KINDS = {"melee", "shot", "maneuver", "semiauto"}


def _reject_combat_bout(action: dict) -> None:
    """临时疯狂的战斗轮只拦主动攻击和战技。

    bout_rounds 不是正整数时不拦，表Ⅷ 的 None 也不是发作轮。
    被拒绝的出手不扣轮数；只有 kind 为 wait 的「跳过本轮」才减 1。
    """
    rounds = action.get("bout_rounds")
    if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds <= 0:
        return
    if action.get("kind") in _COMBAT_KINDS:
        raise ValueError("临时疯狂发作中，本轮无法主动攻击或使用战技")


def run_turn(action: dict, narrator: Narrator | None = None) -> dict:
    """跑一轮。缺玩家出目时 events 里只有 pending_roll，不会有叙事。"""
    if not isinstance(action, dict) or not action.get("kind"):
        raise ValueError("行动须写明 kind")
    _reject_combat_bout(action)
    voice = narrator
    if voice is None and action.get("llm"):
        voice = llm_narrator
    result = build_graph(voice).invoke(
        {"action": action, "pending": None, "resolution": None, "narration": "", "events": []}
    )
    return {
        "pending": result.get("pending"),
        "narration": result.get("narration") or "",
        "resolution": result.get("resolution"),
        "events": result.get("events") or [],
    }


def stub_narrator(resolution: dict, action: dict) -> str:
    """结算之后才允许说成败。这里只转述引擎已经给出的等级。"""
    if action.get("kind") == "talk":
        return "你把话说了出去。"
    if action.get("kind") == "semiauto":
        count = resolution.get("shot_count")
        if resolution.get("truncated") and not count:
            return "弹匣是空的，这一轮没有开火。"
        if resolution.get("truncated"):
            return f"弹匣不够，这一轮只打出 {count} 发。"
        return f"半自动连射打出 {count} 发。"
    if action.get("kind") == "wait":
        left = resolution.get("bout_rounds")
        if isinstance(left, int) and not isinstance(left, bool):
            return f"你没有主动出手。临时疯狂发作还剩 {left} 轮。"
        return "你没有主动出手。"
    level = resolution.get("level") or resolution.get("attacker_level")
    if level:
        return f"骰子落定，这一下是{level}。"
    if "san" in resolution:
        return f"理智现在是 {resolution['san']}。"
    return "尘埃落定。"


def narration_messages(resolution: dict, action: dict) -> list[dict]:
    """模型只能看见已结算结果和检索摘录。摘录里的数字不是这次的出目。"""
    refs = action.get("_refs") if isinstance(action.get("_refs"), list) else []
    excerpts = [
        {"heading": item.get("heading"), "excerpt": item.get("excerpt")}
        for item in refs
        if isinstance(item, dict)
    ]
    return [
        {
            "role": "system",
            "content": (
                "你是克苏鲁的呼唤守秘人。成败、伤害和理智损失已经由规则引擎算完，只能改写叙事。"
                "摘录只用来对齐说法。不要把摘录里的数字当成这次的出目、伤害或理智损失。"
                "不要另掷骰，不要改结算里的数字。没有摘录时，只转述结算结果。"
            ),
        },
        {
            "role": "user",
            "content": str(
                {
                    "action": action.get("kind"),
                    "resolution": _public_resolution(resolution),
                    "excerpts": excerpts,
                }
            ),
        },
    ]


def llm_narrator(resolution: dict, action: dict) -> str:
    """只改写已经结算的结果。没有密钥或请求失败时退回固定句子。"""
    settings = get_settings()
    key = settings.openai_api_key.strip()
    if not key:
        return stub_narrator(resolution, action)
    payload = {
        "model": settings.openai_model,
        "temperature": 0.7,
        "messages": narration_messages(resolution, action),
    }
    try:
        response = httpx.post(
            settings.openai_base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError):
        return stub_narrator(resolution, action)


def _play(state: TurnState) -> dict:
    _reject_combat_bout(state["action"])
    action = _prepare(state["action"])
    rng = random.Random(action["seed"]) if action.get("seed") is not None else random.Random()
    result = _settle(action, rng)
    if result.get("pending"):
        pending = dict(result["pending"])
        events = []
        if action.get("kind") == "semiauto":
            events.extend(_semiauto_roll_events(action, result))
        elif result.get("attacker_roll") is not None:
            pending["attacker_roll"] = result["attacker_roll"]
            events.append({"event": "roll", "data": {"side": "attacker", "kind": "攻击", "roll": result["attacker_roll"]}})
        _tag_symptom(pending, action)
        events.append({"event": "pending_roll", "data": pending})
        events.append({"event": "done", "data": {"pending": pending, "narration": ""}})
        action.pop("_rng_state", None)
        return {"action": action, "pending": pending, "resolution": None, "narration": "", "events": events}
    events = _roll_events(action, result)
    events.append({"event": "vitals", "data": _vitals(action, result)})
    action.pop("_rng_state", None)
    return {"action": action, "pending": None, "resolution": result, "events": events}


def _narrate(state: TurnState, narrator: Narrator) -> dict:
    if state.get("pending") or not state.get("resolution"):
        return {"narration": ""}
    resolution = state["resolution"]
    action = state["action"]
    refs = [] if action.get("kind") == "talk" else _lookup_refs(action)
    context = dict(action)
    context["_refs"] = refs
    plain = stub_narrator(resolution, action)
    spoken = plain if action.get("kind") == "wait" else narrator(resolution, context)
    if not isinstance(spoken, str) or not spoken.strip():
        spoken = plain
    else:
        spoken = spoken.strip()
    if spoken == plain:
        spoken = _cite(plain, refs)
    events = list(state.get("events") or [])
    data: dict = {"text": spoken}
    if refs:
        data["refs"] = refs
    events.append({"event": "narration", "data": data})
    events.append({"event": "done", "data": {"pending": None, "narration": spoken}})
    return {"narration": spoken, "events": events}


def _route(state: TurnState) -> str:
    if state.get("pending"):
        return "stop"
    return "narrate"


def _prepare(action: dict) -> dict:
    prepared = {
        "kind": action.get("kind"),
        "click": bool(action.get("click")),
        "seed": action.get("seed"),
        "queue": list(action.get("queue") or []),
        "roll": action.get("roll"),
        "value": action.get("value"),
        "difficulty": action.get("difficulty") or "常规",
        "attacker": action.get("attacker"),
        "defender": action.get("defender"),
        "target": action.get("target"),
        "actor": action.get("actor"),
        "response": action.get("response") or "反击",
        "attacker_roll": action.get("attacker_roll"),
        "defender_roll": action.get("defender_roll"),
        "current": action.get("current"),
        "maximum": action.get("maximum") if action.get("maximum") is not None else 99,
        "success": action.get("success"),
        "failure": action.get("failure"),
        "auto": bool(action.get("auto")),
        "day_start": action.get("day_start"),
        "lost_today": action.get("lost_today") or 0,
        "intelligence": action.get("intelligence"),
        "text": action.get("text") or "",
        "llm": bool(action.get("llm")),
        "bonus_dice": action.get("bonus_dice") or 0,
        "penalty_dice": action.get("penalty_dice") or 0,
        "effect": action.get("effect") or "",
        "defender_effect": action.get("defender_effect") or "",
        "disadvantage_mode": action.get("disadvantage_mode") or "penalty_on_target",
        "fall_feet": action.get("fall_feet"),
        "fall_surface": action.get("fall_surface"),
        "drain_characteristic": action.get("drain_characteristic"),
        "drain_formula": action.get("drain_formula"),
        "drain_permanent": action.get("drain_permanent") if action.get("drain_permanent") is not None else True,
        "opposed_pow": bool(action.get("opposed_pow")),
        "attacker_pow_roll": action.get("attacker_pow_roll"),
        "defender_pow_roll": action.get("defender_pow_roll"),
        "bout_rounds": action.get("bout_rounds"),
        "phobias": list(action.get("phobias") or []),
        "manias": list(action.get("manias") or []),
        "underlying_insanity": bool(action.get("underlying_insanity")),
        "symptom": action.get("symptom") or action.get("symptom_id"),
        "facing_phobia_trigger": bool(action.get("facing_phobia_trigger")),
        "phobia_fight_or_flee": bool(action.get("phobia_fight_or_flee")),
        "facing_mania_trigger": bool(action.get("facing_mania_trigger")),
        "mania_immersed": bool(action.get("mania_immersed")),
        "expand_tables": bool(action.get("expand_tables")),
        "phobia_roll": action.get("phobia_roll"),
        "mania_roll": action.get("mania_roll"),
        "phobia_entry": action.get("phobia_entry"),
        "mania_entry": action.get("mania_entry"),
        "shots": action.get("shots"),
        "rolls": action.get("rolls"),
        "magazine": action.get("magazine"),
        "half_hidden": bool(action.get("half_hidden")),
    }
    _apply_symptom_penalty(prepared)
    rng = random.Random(prepared["seed"]) if prepared["seed"] is not None else random.Random()
    _fill_click(prepared, rng)
    _fill_auto(prepared, rng)
    prepared["_rng_state"] = rng.getstate()
    return prepared


def _fill_click(action: dict, rng: random.Random) -> None:
    if not action["click"]:
        return
    kind = action["kind"]
    if kind == "semiauto":
        _click_semiauto(action, rng)
        return
    if kind in {"skill", "shot", "sanity", "insight", "first_aid", "medicine"} and action["roll"] is None:
        action["roll"] = _clicked_roll(action, rng) if kind in {"skill", "shot"} else roll_d100(rng)["roll"]
        return
    if kind == "maneuver":
        _click_maneuver(action, rng)
        return
    if kind != "melee":
        return
    attacker = action.get("attacker") or {}
    defender = action.get("defender") or {}
    if not attacker.get("auto") and action["attacker_roll"] is None:
        action["attacker_roll"] = roll_d100(rng)["roll"]
        return
    if action["response"] != "无" and not defender.get("auto") and action["defender_roll"] is None:
        action["defender_roll"] = roll_d100(rng)["roll"]


def _fill_auto(action: dict, rng: random.Random) -> None:
    kind = action["kind"]
    if kind == "melee":
        attacker = action.get("attacker") or {}
        defender = action.get("defender") or {}
        if attacker.get("auto") and action["attacker_roll"] is None:
            action["attacker_roll"] = roll_d100(rng)["roll"]
        if action["response"] != "无" and defender.get("auto") and action["defender_roll"] is None and action["attacker_roll"] is not None:
            action["defender_roll"] = roll_d100(rng)["roll"]
        return
    if kind == "maneuver":
        _auto_maneuver(action, rng)
        return
    actor = action.get("attacker") if kind == "shot" else action.get("actor")
    if kind in {"shot", "first_aid", "medicine"} and isinstance(actor, dict) and actor.get("auto") and action["roll"] is None:
        action["roll"] = _clicked_roll(action, rng) if kind == "shot" else roll_d100(rng)["roll"]
        return
    if kind in {"sanity", "insight"} and action["auto"] and action["roll"] is None:
        action["roll"] = roll_d100(rng)["roll"]


def _settle(action: dict, rng: random.Random) -> dict:
    rng.setstate(action["_rng_state"])
    queue = list(action["queue"])
    kind = action["kind"]
    if kind == "talk":
        return {"pending": None, "kind": "talk"}
    if kind == "wait":
        # 只扣正整数发作轮，不掷骰。None 不是发作，跳过也不改这个字段。
        rounds = action.get("bout_rounds")
        left = rounds - 1 if isinstance(rounds, int) and not isinstance(rounds, bool) and rounds > 0 else None
        return {"pending": None, "kind": "wait", "bout_rounds": left}
    if kind == "skill":
        if action["value"] is None:
            raise ValueError("技能检定缺少技能值")
        if action["roll"] is None:
            return {"pending": {"kind": "技能", "value": action["value"], "difficulty": action["difficulty"], **net_dice(action["bonus_dice"], action["penalty_dice"])}}
        result = skill_check(action["value"], action["roll"], action["difficulty"])
        return {**result, **(action.get("_dice") or net_dice(action["bonus_dice"], action["penalty_dice"]))}
    if kind == "maneuver":
        if not action.get("effect"):
            raise ValueError("战技需要写明效果")
        return resolve_maneuver(
            action["attacker"],
            action["defender"],
            action["response"],
            action["effect"],
            action["attacker_roll"],
            action["defender_roll"],
            action["bonus_dice"],
            action["penalty_dice"],
            action.get("defender_effect") or None,
            rng,
            queue,
            disadvantage_mode=action.get("disadvantage_mode") or "penalty_on_target",
            fall_feet=action.get("fall_feet"),
            fall_surface=action.get("fall_surface"),
            drain_characteristic=action.get("drain_characteristic"),
            drain_formula=action.get("drain_formula"),
            drain_permanent=action.get("drain_permanent") if action.get("drain_permanent") is not None else True,
            opposed_pow=bool(action.get("opposed_pow")),
            attacker_pow_roll=action.get("attacker_pow_roll"),
            defender_pow_roll=action.get("defender_pow_roll"),
        )
    if kind == "melee":
        return resolve_melee(
            action["attacker"],
            action["defender"],
            action["response"],
            action["attacker_roll"],
            action["defender_roll"],
            rng,
            queue,
        )
    if kind == "shot":
        magazine = action.get("magazine")
        if isinstance(magazine, int) and not isinstance(magazine, bool) and magazine < 1:
            return empty_magazine(action.get("attacker") or {}, action.get("target") or {})
        result = resolve_shot(
            action["attacker"],
            action["target"],
            action["difficulty"],
            action["roll"],
            rng,
            queue,
            action["bonus_dice"],
            action["penalty_dice"],
        )
        if isinstance(magazine, int) and not isinstance(magazine, bool):
            note_spent_round(result, magazine, 1)
        return result
    if kind == "semiauto":
        return resolve_semiauto(
            action["attacker"],
            action["target"],
            action.get("shots"),
            rolls=action.get("rolls"),
            difficulty=action["difficulty"],
            bonus_dice=action["bonus_dice"],
            penalty_dice=action["penalty_dice"],
            half_hidden=bool(action.get("half_hidden")),
            magazine=action.get("magazine") if isinstance(action.get("magazine"), int) and not isinstance(action.get("magazine"), bool) else None,
            rng=rng,
            queue=queue,
        )
    if kind == "first_aid":
        return resolve_first_aid(action["actor"], action["target"], action["roll"], rng, queue)
    if kind == "medicine":
        return resolve_medicine(action["actor"], action["target"], action["roll"], rng, queue)
    if kind == "sanity":
        if action["current"] is None or not action["success"] or not action["failure"]:
            raise ValueError("理智检定需要当前理智、成功损失和失败损失")
        return resolve_sanity(
            current=action["current"],
            maximum=action["maximum"],
            success=action["success"],
            failure=action["failure"],
            roll=action["roll"],
            auto=action["auto"],
            rng=rng,
            queue=queue,
            day_start=action["day_start"],
            lost_today=action["lost_today"],
        )
    if kind == "insight":
        if action["intelligence"] is None:
            raise ValueError("智力检定缺少智力")
        return resolve_insanity_insight(
            action["intelligence"],
            action["roll"],
            rng,
            queue,
            auto=action["auto"],
            expand_tables=bool(action.get("expand_tables")),
            phobia_roll=action.get("phobia_roll"),
            mania_roll=action.get("mania_roll"),
            phobia_entry=action.get("phobia_entry"),
            mania_entry=action.get("mania_entry"),
        )
    if kind == "phobia":
        return resolve_phobia_roll(action.get("phobia_roll"), action.get("phobia_entry"), rng, queue)
    if kind == "mania":
        return resolve_mania_roll(action.get("mania_roll"), action.get("mania_entry"), rng, queue)
    raise ValueError(f"不认识的行动：{kind}")


def _roll_events(action: dict, result: dict) -> list[dict]:
    kind = action["kind"]
    if kind == "wait":
        return []
    if kind == "skill":
        data = {"kind": "技能", "roll": result["roll"], "level": result["level"], "success": result["success"]}
        return [{"event": "roll", "data": _tag_symptom(_dice_fields(data, result), action)}]
    if kind == "melee":
        events = []
        if action.get("attacker_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": _tag_symptom(
                        _dice_fields(
                            {
                                "side": "attacker",
                                "kind": "攻击",
                                "roll": action["attacker_roll"],
                                "level": result.get("attacker_level"),
                            },
                            action.get("_attacker_dice"),
                        ),
                        action,
                    ),
                }
            )
        if action.get("defender_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "side": "defender",
                        "kind": action["response"],
                        "roll": action["defender_roll"],
                        "level": result.get("defender_level"),
                    },
                }
            )
        return events
    if kind == "maneuver":
        events = []
        if action.get("attacker_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": _tag_symptom(
                        _dice_fields(
                            {
                                "side": "attacker",
                                "kind": "战技",
                                "roll": action["attacker_roll"],
                                "level": result.get("attacker_level"),
                            },
                            action.get("_attacker_dice"),
                        ),
                        action,
                    ),
                }
            )
        if action.get("defender_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": _dice_fields(
                        {
                            "side": "defender",
                            "kind": action["response"],
                            "roll": action["defender_roll"],
                            "level": result.get("defender_level"),
                        },
                        action.get("_defender_dice"),
                    ),
                }
            )
        return events
    if kind == "semiauto":
        return _semiauto_roll_events(action, result)
    if kind in {"shot", "first_aid", "medicine", "sanity", "insight"}:
        roll = result.get("roll", action.get("roll"))
        if roll is None:
            return []
        data = {"kind": _KIND_LABEL[kind], "roll": roll, "level": result.get("level"), "success": result.get("success")}
        tagged = _dice_fields(data, action.get("_dice"))
        if kind == "shot":
            tagged = _tag_symptom(tagged, action)
        return [{"event": "roll", "data": tagged}]
    return []


def _vitals(action: dict, result: dict) -> dict:
    people = []
    for key in ("attacker", "defender", "actor", "target"):
        person = result.get(key)
        if isinstance(person, dict) and "hp" in person:
            people.append(
                {
                    "id": person.get("id"),
                    "hp": person.get("hp"),
                    "dying": bool(person.get("dying")),
                    "unconscious": bool(person.get("unconscious")),
                    "dead": bool(person.get("dead")),
                    "disarmed": bool(person.get("disarmed")),
                    "prone": bool(person.get("prone")),
                    "restrained": bool(person.get("restrained")),
                    "moved": bool(person.get("moved")),
                    "disadvantaged": bool(person.get("disadvantaged")),
                    "knocked_off": bool(person.get("knocked_off")),
                    "through_window": bool(person.get("through_window")),
                }
            )
            if isinstance(person.get("disadvantage_mode"), str):
                people[-1]["disadvantage_mode"] = person["disadvantage_mode"]
            for stat in ("str", "con", "pow", "dex", "app"):
                value = person.get(stat)
                if isinstance(value, int) and not isinstance(value, bool):
                    people[-1][stat] = value
    data = {
        "people": people,
        "damage": result.get("damage"),
        "san": result.get("san"),
        "loss": result.get("loss"),
        "temporary_gate": result.get("temporary_gate"),
        "maneuver": result.get("maneuver_result"),
    }
    left = result.get("magazine_left")
    if isinstance(left, int) and not isinstance(left, bool) and left >= 0:
        data["magazine_left"] = left
        if isinstance(result.get("ammo_spent"), int) and not isinstance(result.get("ammo_spent"), bool):
            data["ammo_spent"] = result["ammo_spent"]
    if result.get("truncated") and result.get("reason"):
        data["truncated"] = True
        data["reason"] = result["reason"]
    rounds = result.get("bout_rounds")
    if isinstance(rounds, int) and not isinstance(rounds, bool) and rounds >= 0:
        data["bout_rounds"] = rounds
    for key in (
        "symptom_id",
        "symptom_summary",
        "phobia_id",
        "phobia_summary",
        "phobia_latin",
        "mania_id",
        "mania_summary",
        "mania_latin",
    ):
        if result.get(key):
            data[key] = result[key]
    return _tag_symptom(data, action)


def _apply_symptom_penalty(action: dict) -> None:
    """症状惩罚先并入 penalty_dice，之后才是体格惩罚、连射累计和封顶。"""
    info = symptom_penalty_dice(
        phobias=action.get("phobias"),
        manias=action.get("manias"),
        underlying_insanity=bool(action.get("underlying_insanity")),
        bout_rounds=action.get("bout_rounds"),
        symptom=action.get("symptom"),
        facing_phobia_trigger=bool(action.get("facing_phobia_trigger")),
        phobia_fight_or_flee=bool(action.get("phobia_fight_or_flee")),
        facing_mania_trigger=bool(action.get("facing_mania_trigger")),
        mania_immersed=bool(action.get("mania_immersed")),
        kind=action.get("kind"),
    )
    action["_symptom_penalty"] = info
    if info["extra_penalty"]:
        action["penalty_dice"] = int(action.get("penalty_dice") or 0) + info["extra_penalty"]


def _tag_symptom(data: dict, action: dict) -> dict:
    info = action.get("_symptom_penalty")
    if not isinstance(info, dict) or not info.get("extra_penalty"):
        return data
    data["symptom_penalty"] = info["symptom_penalty"]
    data["symptom_penalty_reasons"] = list(info["reasons"])
    return data


def _click_semiauto(action: dict, rng: random.Random) -> None:
    """一次点击只补齐下一发还没有的出目。已经给出的前缀原样保留。"""
    if not action.get("click"):
        return
    magazine = action.get("magazine")
    tracked = magazine if isinstance(magazine, int) and not isinstance(magazine, bool) else None
    _declared, fired, _truncated = _semiauto_fired(action.get("shots"), tracked)
    rolls = _leading_rolls(action.get("rolls"), fired)
    action["_known_before"] = len(rolls)
    if len(rolls) >= fired:
        action["rolls"] = rolls
        return
    index = len(rolls)
    capped = cap_penalty_escalate_difficulty(action["difficulty"], action["bonus_dice"] or 0, (action["penalty_dice"] or 0) + index)
    if capped["net"] == 0:
        rolls.append(roll_d100(rng)["roll"])
    else:
        picked = roll_bonus_penalty(capped["bonus_dice"], capped["penalty_dice"], rng)
        action["_dice"] = picked
        rolls.append(picked["roll"])
    action["rolls"] = rolls


def _semiauto_fired(shots: object, magazine: int | None) -> tuple[int, int, bool]:
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1 or shots > 3:
        raise ValueError("半自动连射须为 1 到 3 发")
    if magazine is None:
        return shots, shots, False
    if magazine < 0:
        raise ValueError("弹匣须为非负整数")
    fired = min(shots, magazine)
    return shots, fired, fired < shots


def _leading_rolls(value: object, limit: int) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("连射出目须为列表")
    found: list[int] = []
    for item in value:
        if item is None:
            break
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError("连射出目须为整数")
        found.append(item)
        if len(found) >= limit:
            break
    return found


def _semiauto_roll_events(action: dict, result: dict) -> list[dict]:
    shots = result.get("shots") if isinstance(result.get("shots"), list) else []
    start = action.get("_known_before") if action.get("click") else 0
    if not isinstance(start, int) or isinstance(start, bool) or start < 0:
        start = 0
    events = []
    for shot in shots[start:]:
        if not isinstance(shot, dict) or shot.get("roll") is None:
            continue
        data = {
            "kind": "射击",
            "roll": shot["roll"],
            "level": shot.get("attacker_level"),
            "success": shot.get("hit"),
            "shot_index": shot.get("shot_index"),
            "accumulated_penalty": shot.get("accumulated_penalty"),
        }
        events.append({"event": "roll", "data": _tag_symptom(_dice_fields(data, shot), action)})
    return events


def _clicked_roll(action: dict, rng: random.Random) -> int:
    bonus = action.get("bonus_dice") or 0
    penalty = action.get("penalty_dice") or 0
    if not bonus and not penalty:
        return roll_d100(rng)["roll"]
    picked = roll_bonus_penalty(bonus, penalty, rng)
    action["_dice"] = picked
    return picked["roll"]


def _click_maneuver(action: dict, rng: random.Random) -> None:
    attacker = action.get("attacker") or {}
    defender = action.get("defender") or {}
    budget = maneuver_dice_budget(attacker, defender, action.get("bonus_dice") or 0, action.get("penalty_dice") or 0)
    if not budget["possible"]:
        return
    if not attacker.get("auto") and action["attacker_roll"] is None:
        picked = roll_bonus_penalty(budget["bonus_dice"], budget["penalty_dice"], rng)
        action["attacker_roll"] = picked["roll"]
        action["_attacker_dice"] = picked
        return
    if action["response"] != "无" and action["attacker_roll"] is not None and not defender.get("auto") and action["defender_roll"] is None:
        action["defender_roll"] = _defender_clicked_roll(action, defender, attacker, rng)
        return
    _click_pow(action, rng)


def _click_pow(action: dict, rng: random.Random) -> None:
    if not action.get("opposed_pow"):
        return
    names = {action.get("effect") or ""}
    if action.get("response") == "战技":
        names.add(action.get("defender_effect") or "")
    if "吸取属性" not in names:
        return
    attacker = action.get("attacker") or {}
    defender = action.get("defender") or {}
    if action.get("attacker_roll") is None:
        return
    if not attacker.get("auto") and action.get("attacker_pow_roll") is None:
        action["attacker_pow_roll"] = roll_d100(rng)["roll"]
        return
    if action.get("response") != "无" and action.get("defender_roll") is None:
        return
    if not defender.get("auto") and action.get("defender_pow_roll") is None:
        action["defender_pow_roll"] = roll_d100(rng)["roll"]


def _auto_maneuver(action: dict, rng: random.Random) -> None:
    attacker = action.get("attacker") or {}
    defender = action.get("defender") or {}
    budget = maneuver_dice_budget(attacker, defender, action.get("bonus_dice") or 0, action.get("penalty_dice") or 0)
    if not budget["possible"]:
        return
    if attacker.get("auto") and action["attacker_roll"] is None:
        picked = roll_bonus_penalty(budget["bonus_dice"], budget["penalty_dice"], rng)
        action["attacker_roll"] = picked["roll"]
        action["_attacker_dice"] = picked
    if action["response"] == "无" or not defender.get("auto") or action["defender_roll"] is not None or action["attacker_roll"] is None:
        return
    action["defender_roll"] = _defender_clicked_roll(action, defender, attacker, rng)


def _defender_clicked_roll(action: dict, defender: dict, attacker: dict, rng: random.Random) -> int:
    if action["response"] != "战技":
        return roll_d100(rng)["roll"]
    budget = maneuver_dice_budget(defender, attacker, 0, 0)
    if not budget["possible"]:
        return roll_d100(rng)["roll"]
    picked = roll_bonus_penalty(budget["bonus_dice"], budget["penalty_dice"], rng)
    action["_defender_dice"] = picked
    return picked["roll"]


def _dice_fields(data: dict, dice: dict | None) -> dict:
    if not isinstance(dice, dict):
        return data
    for key in ("options", "net", "net_kind", "bonus_dice", "penalty_dice", "tens_dice", "ones"):
        if key in dice:
            data[key] = dice[key]
    return data


def _public_resolution(resolution: dict) -> dict:
    hidden = {"attacker", "defender", "actor", "target"}
    return {key: value for key, value in resolution.items() if key not in hidden}


def _lookup_refs(action: dict) -> list[dict]:
    """结算之后才查书。目录缺失或检索失败时返回空列表。"""
    query = _rule_query(action)
    if not query:
        return []
    try:
        hits = _search_hits(query)
        used = query
        if action.get("kind") == "maneuver":
            heading = str(hits[0].get("heading") or "") if hits else ""
            if not hits or ("战技" not in heading and "6.3" not in heading):
                fallback = _search_hits("战技")
                if fallback:
                    hits = fallback
                    used = "战技"
    except Exception:
        return []
    return _pack_refs(hits, used)


def _rule_query(action: dict) -> str:
    kind = action.get("kind")
    if kind == "skill":
        bonus = action.get("bonus_dice") or 0
        penalty = action.get("penalty_dice") or 0
        base = "奖励骰与惩罚骰" if bonus or penalty else "技能检定的成功等级"
        label = action.get("skill") or action.get("name")
        if isinstance(label, str) and label.strip():
            return f"{base} {label.strip()}"
        return base
    if kind == "melee":
        response = action.get("response") or "反击"
        if response == "闪避":
            return "近战 闪避"
        if response == "反击":
            return "近战 反击"
        return "近战"
    if kind == "maneuver":
        effect = str(action.get("effect") or "").strip()
        return f"战技 {effect}".strip()
    if kind in {"shot", "semiauto"}:
        return "射击"
    if kind == "first_aid":
        return "急救 治疗"
    if kind == "medicine":
        return "医学 治疗"
    if kind == "sanity":
        return "理智检定"
    if kind == "insight":
        return "临时疯狂"
    return ""


def _search_hits(query: str) -> list[dict]:
    found = search_knowledge(query, limit=3, source="keeper")
    if not isinstance(found, dict) or not found.get("ready"):
        return []
    results = found.get("results")
    return [item for item in results if isinstance(item, dict)] if isinstance(results, list) else []


def _pack_refs(hits: list[dict], query: str) -> list[dict]:
    refs: list[dict] = []
    for hit in hits:
        excerpt = _clip(str(hit.get("excerpt") or ""))
        heading = str(hit.get("heading") or hit.get("title") or "条文")
        if not excerpt:
            continue
        if refs and not _heading_matches(query, heading):
            continue
        refs.append(
            {
                "path": str(hit.get("path") or ""),
                "chapter": str(hit.get("chapter") or ""),
                "heading": heading,
                "excerpt": excerpt,
            }
        )
        if len(refs) == 2:
            break
    return refs


def _heading_matches(query: str, heading: str) -> bool:
    parts = [part for part in query.split() if len(part) >= 2]
    if not parts:
        return query in heading
    return any(part in heading for part in parts)


def _clip(text: str, limit: int = 72) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[:limit].rstrip() + "…"


def _cite(text: str, refs: list[dict]) -> str:
    lines = [text]
    for ref in refs[:2]:
        heading = ref.get("heading") or "条文"
        excerpt = ref.get("excerpt") or ""
        if excerpt:
            lines.append(f"参考 {heading}：{excerpt}")
    return "\n".join(lines)


_KIND_LABEL = {
    "shot": "射击",
    "first_aid": "急救",
    "medicine": "医学",
    "sanity": "理智",
    "insight": "智力",
}
