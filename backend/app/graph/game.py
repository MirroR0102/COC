"""KP 主图。

玩家的技能、攻击、闪避、射击、急救、医学、理智、智力、幕间成长、幸运回复和训练检定，在出目到达之前只暂停。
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
from app.rules.combat import empty_magazine, maneuver_dice_budget, note_spent_round, plan_autofire_barrages, resolve_autofire, resolve_first_aid, resolve_maneuver, resolve_medicine, resolve_melee, resolve_seek_cover, resolve_semiauto, resolve_shot
from app.rules.encounter import advance_encounter, start_encounter
from app.rules.weapons import reload_magazine
from app.rules.development import eligible_for_mark, marked_entries, resolve_development_phase
from app.rules.background import apply_background_edit
from app.rules.economy import resolve_economy_review
from app.rules.dice import cap_penalty_escalate_difficulty, fifth_value, net_dice, roll_bonus_penalty, roll_d100, skill_check
from app.rules.habit_fear import apply_habit_cap, tick_habit_fear
from app.rules.insanity_treatment import resolve_indefinite_recovery_check, resolve_indefinite_treatment_month, should_mark_underlying
from app.rules.luck_recover import resolve_luck_recover
from app.rules.mythos_tomes import resolve_learn_spell, resolve_tome_skim, resolve_tome_study
from app.rules.psycho_cure import resolve_psycho_cure
from app.rules.sanity import resolve_insanity_insight, resolve_mania_roll, resolve_phobia_roll, resolve_sanity
from app.rules.self_help import resolve_self_help
from app.rules.symptom_penalty import symptom_penalty_dice
from app.rules.training import resolve_training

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


_COMBAT_KINDS = {"melee", "shot", "maneuver", "semiauto", "autofire", "seek_cover"}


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
    if action.get("kind") == "autofire":
        spent = resolution.get("ammo_spent")
        wasted = resolution.get("wasted_ammo")
        waste = f"其中浪费 {wasted}。" if isinstance(wasted, int) and not isinstance(wasted, bool) and wasted > 0 else ""
        if resolution.get("ammo_spent") == 0 and resolution.get("reason"):
            return str(resolution["reason"])
        if resolution.get("malfunctioned"):
            return f"枪故障了，这一轮停下。耗弹 {spent}。{waste}"
        if resolution.get("truncated"):
            return f"弹匣不够，这一轮耗弹 {spent}。{waste}"
        if waste:
            return f"弹幕打完，耗弹 {spent}，{waste}"
        return f"弹幕打完，耗弹 {spent}。"
    if action.get("kind") == "seek_cover":
        lost = resolution.get("attacks_lost")
        if resolution.get("cover_penalty_on_shooter"):
            return f"找到掩体。下一次射击可以半遮掩。失去 {lost} 次攻击机会。"
        return f"没有找到掩体。仍失去 {lost} 次攻击机会。"
    if action.get("kind") == "self_help":
        san = resolution.get("san")
        if resolution.get("success"):
            text = f"自救回复了 {resolution.get('san_delta')} 点理智。理智现在是 {san}。"
            if resolution.get("cleared_underlying"):
                text += "脱离了潜在疯狂。"
            return text
        text = f"自救失败，失去 1 点理智。理智现在是 {san}。请修改这条背景。"
        if resolution.get("key_connection_lost"):
            text += "关键连接断了。"
        return text
    if action.get("kind") == "psycho_cure":
        note = resolution.get("note")
        if isinstance(note, str) and note:
            san = resolution.get("san")
            return f"{note}理智现在是 {san}。"
        return f"理智现在是 {resolution.get('san')}。"
    if action.get("kind") == "wait":
        left = resolution.get("bout_rounds")
        if isinstance(left, int) and not isinstance(left, bool):
            return f"你没有主动出手。临时疯狂发作还剩 {left} 轮。"
        return "你没有主动出手。"
    if action.get("kind") == "encounter_start":
        enc = resolution.get("encounter") if isinstance(resolution.get("encounter"), dict) else {}
        order = enc.get("order") or []
        active = order[enc.get("active_index", 0)] if order else None
        return f"遭遇开始，第 {enc.get('round')} 轮，轮到 {active}。"
    if action.get("kind") == "encounter_next":
        enc = resolution.get("encounter") if isinstance(resolution.get("encounter"), dict) else {}
        order = enc.get("order") or []
        active = order[enc.get("active_index", 0)] if order else None
        note = resolution.get("kp_note") or ""
        text = f"第 {enc.get('round')} 轮，轮到 {active}。"
        return f"{text}{note}" if note else text
    if action.get("kind") == "treatment":
        san = resolution.get("san")
        if resolution.get("skipped"):
            return "本月没有进展。"
        if resolution.get("recovered"):
            return f"理智检定通过，脱离了不定性疯狂。理智现在是 {san}。"
        if resolution.get("branch") == "harm":
            return f"疗程被拒绝，理智现在是 {san}。下个月没有进展。"
        if resolution.get("branch") == "none":
            return f"这个月没有疗效。理智仍是 {san}。"
        level = resolution.get("level")
        if level:
            return f"理智检定是{level}，仍处于潜在疯狂。理智现在是 {san}。"
        return f"理智现在是 {san}。"
    if action.get("kind") == "development":
        return _development_text(resolution)
    if action.get("kind") == "luck_recover":
        luck = resolution.get("luck")
        delta = resolution.get("luck_delta")
        if isinstance(delta, int) and not isinstance(delta, bool) and delta > 0:
            return f"幸运回复了 {delta} 点，现在是 {luck}。"
        return f"幸运没有回复，仍是 {luck}。"
    if action.get("kind") == "habit_fear":
        return "习惯恐惧消退了一点。账本里每种存在的累计损失各减 1。"
    if action.get("kind") == "economy":
        return _economy_text(resolution)
    if action.get("kind") == "background":
        return _background_text(resolution)
    if action.get("kind") in {"tome_skim", "tome_study", "learn_spell"}:
        return _tome_text(resolution)
    if action.get("kind") == "training":
        label = resolution.get("label") or "技能"
        if resolution.get("improved"):
            return f"{label} 出目 {resolution.get('roll')}，训练成长 {resolution.get('gain')}，现在是 {resolution.get('total')}。没有因此回复理智。"
        return f"{label} 出目 {resolution.get('roll')}，训练没有成长。"
    if action.get("kind") == "maneuver":
        maneuver = resolution.get("maneuver_result") if isinstance(resolution.get("maneuver_result"), dict) else {}
        effect = maneuver.get("effect") or action.get("effect") or ""
        note = maneuver.get("reason") or ""
        if effect == "咬住" and maneuver.get("applied"):
            return note or "咬住了，本回合受到持续撕咬。"
        if effect == "紧咬吸血" and maneuver.get("applied"):
            return note or "紧咬吸血已经附着。"
        if effect == "挣脱咬住":
            return note or ("挣脱了撕咬。" if maneuver.get("applied") else "没有挣脱。")
    if action.get("kind") == "shot" and resolution.get("after_half") is not None:
        raw = resolution.get("raw_damage")
        half = resolution.get("after_half")
        extra = f"掷出 {raw}，减半后 {half}。" if raw is not None else "枪械伤害先减半再减护甲。"
        level = resolution.get("level") or resolution.get("attacker_level")
        if level:
            return f"骰子落定，这一下是{level}。{extra}"
        return extra
    if action.get("kind") == "reload":
        left = resolution.get("magazine_left")
        note = resolution.get("kp_note") or ""
        return f"装弹花了一个动作。弹匣现在是 {left}。{note}"
    if action.get("kind") == "shot" and resolution.get("malfunctioned"):
        note = resolution.get("note") or "枪故障了，这一发没有打出去。"
        left = resolution.get("magazine_left")
        extra = f"弹匣还剩 {left}。" if isinstance(left, int) and not isinstance(left, bool) else ""
        return f"{note}{extra}"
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
    if not result.get("pending"):
        _attach_skill_mark(action, result)
    if result.get("pending"):
        pending = dict(result["pending"])
        events = []
        if action.get("kind") == "semiauto":
            events.extend(_semiauto_roll_events(action, result))
        elif action.get("kind") == "autofire":
            events.extend(_autofire_roll_events(action, result))
        elif action.get("kind") == "treatment" and result.get("psychoanalysis_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "精神分析",
                        "roll": result.get("psychoanalysis_roll"),
                        "level": result.get("psychoanalysis_level"),
                        "success": result.get("psychoanalysis_success"),
                    },
                }
            )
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
        "mode": action.get("mode") or "full_auto",
        "burst_size": action.get("burst_size"),
        "targets": [dict(item) for item in action.get("targets") or [] if isinstance(item, dict)],
        "bullets_per_target": action.get("bullets_per_target"),
        "malfunction": action.get("malfunction"),
        "fault_kind": action.get("fault_kind"),
        "weapon_id": action.get("weapon_id") if isinstance(action.get("weapon_id"), str) and action.get("weapon_id").strip() else None,
        "capacity": action.get("capacity") if isinstance(action.get("capacity"), int) and not isinstance(action.get("capacity"), bool) else None,
        "load": action.get("load") if action.get("load") in {"full", "one"} else "full",
        "care": action.get("care") or "private",
        "asylum_threshold": action.get("asylum_threshold") if action.get("asylum_threshold") is not None else 50,
        "psychoanalysis": action.get("psychoanalysis"),
        "psychoanalysis_roll": action.get("psychoanalysis_roll"),
        "blocked_this_month": bool(action.get("blocked_this_month")),
        "phase": action.get("phase") or "",
        "treatment_roll": action.get("treatment_roll"),
        "san_gain": action.get("san_gain"),
        "skill_label": action.get("skill_label").strip() if isinstance(action.get("skill_label"), str) else "",
        "used_luck": bool(action.get("used_luck")),
        "entries": [dict(item) for item in action.get("entries") or [] if isinstance(item, dict)],
        "san": action.get("san") if isinstance(action.get("san"), int) and not isinstance(action.get("san"), bool) else 0,
        "san_max": action.get("san_max") if isinstance(action.get("san_max"), int) and not isinstance(action.get("san_max"), bool) else 99,
        "attacks_per_round": action.get("attacks_per_round") if isinstance(action.get("attacks_per_round"), int) and not isinstance(action.get("attacks_per_round"), bool) else 1,
        "already_attacked_this_round": bool(action.get("already_attacked_this_round")),
        "anchor": action.get("anchor").strip() if isinstance(action.get("anchor"), str) else "",
        "use_key_connection": bool(action.get("use_key_connection")),
        "key_connection": action.get("key_connection").strip() if isinstance(action.get("key_connection"), str) else "",
        "mythos": action.get("mythos") if isinstance(action.get("mythos"), int) and not isinstance(action.get("mythos"), bool) else None,
        "new_key_connection": action.get("new_key_connection").strip() if isinstance(action.get("new_key_connection"), str) else "",
        "promote_to_key_connection": bool(action.get("promote_to_key_connection")),
        "forbidden": bool(action.get("forbidden")),
        "target_kind": action.get("target_kind") if action.get("target_kind") in {"phobia", "mania"} else "",
        "target_id": action.get("target_id").strip() if isinstance(action.get("target_id"), str) else "",
        "luck": action.get("luck") if isinstance(action.get("luck"), int) and not isinstance(action.get("luck"), bool) else None,
        "skill_value": action.get("skill_value") if isinstance(action.get("skill_value"), int) and not isinstance(action.get("skill_value"), bool) else None,
        "months": action.get("months") if isinstance(action.get("months"), int) and not isinstance(action.get("months"), bool) else 4,
        "habit_fear": [dict(item) for item in action.get("habit_fear") or [] if isinstance(item, dict)],
        "creature": action.get("creature").strip() if isinstance(action.get("creature"), str) else "",
        "habit_cap": action.get("habit_cap") if isinstance(action.get("habit_cap"), int) and not isinstance(action.get("habit_cap"), bool) else None,
        "credit": action.get("credit") if isinstance(action.get("credit"), int) and not isinstance(action.get("credit"), bool) else None,
        "outcome": action.get("outcome") if isinstance(action.get("outcome"), str) and action.get("outcome") else "unchanged",
        "era": action.get("era") if isinstance(action.get("era"), str) and action.get("era") else "1920s",
        "cash": _optional_money(action.get("cash")),
        "assets": _optional_money(action.get("assets")),
        "social_security": bool(action.get("social_security")),
        "target_band": action.get("target_band").strip() if isinstance(action.get("target_band"), str) else "",
        "op": action.get("op").strip() if isinstance(action.get("op"), str) else "",
        "entry_id": action.get("entry_id").strip() if isinstance(action.get("entry_id"), str) else "",
        "category": action.get("category").strip() if isinstance(action.get("category"), str) else "",
        "key_connection_entry_id": action.get("key_connection_entry_id").strip() if isinstance(action.get("key_connection_entry_id"), str) else "",
        "tome_id": action.get("tome_id").strip() if isinstance(action.get("tome_id"), str) else "",
        "title": action.get("title").strip() if isinstance(action.get("title"), str) else "",
        "language": action.get("language").strip() if isinstance(action.get("language"), str) else "",
        "san_loss": action.get("san_loss").strip() if isinstance(action.get("san_loss"), str) else "",
        "cmi": action.get("cmi") if isinstance(action.get("cmi"), int) and not isinstance(action.get("cmi"), bool) else None,
        "cmf": action.get("cmf") if isinstance(action.get("cmf"), int) and not isinstance(action.get("cmf"), bool) else None,
        "mythos_rating": action.get("mythos_rating") if isinstance(action.get("mythos_rating"), int) and not isinstance(action.get("mythos_rating"), bool) else None,
        "study_weeks": action.get("study_weeks") if isinstance(action.get("study_weeks"), int) and not isinstance(action.get("study_weeks"), bool) else None,
        "spell_hints": [item.strip() for item in action.get("spell_hints") or [] if isinstance(item, str) and item.strip()],
        "tomes": [dict(item) for item in action.get("tomes") or [] if isinstance(item, dict)],
        "tome_study_active": action.get("tome_study_active").strip() if isinstance(action.get("tome_study_active"), str) and action.get("tome_study_active").strip() else None,
        "spells": [item.strip() for item in action.get("spells") or [] if isinstance(item, str) and item.strip()],
        "skill_marks": [item.strip() for item in action.get("skill_marks") or [] if isinstance(item, str) and item.strip()],
        "believer": action.get("believer") is not False,
        "read_difficulty": action.get("read_difficulty") if isinstance(action.get("read_difficulty"), str) and action.get("read_difficulty") else "hard",
        "skip_read_check": bool(action.get("skip_read_check")),
        "language_value": action.get("language_value") if isinstance(action.get("language_value"), int) and not isinstance(action.get("language_value"), bool) else None,
        "abandon": bool(action.get("abandon")),
        "spell_name": action.get("spell_name").strip() if isinstance(action.get("spell_name"), str) else "",
        "weeks": action.get("weeks") if isinstance(action.get("weeks"), int) and not isinstance(action.get("weeks"), bool) else None,
        "study_pass": action.get("study_pass") if isinstance(action.get("study_pass"), int) and not isinstance(action.get("study_pass"), bool) else None,
        "extra_skill_marks": [item.strip() for item in action.get("extra_skill_marks") or [] if isinstance(item, str) and item.strip()],
        "encounter": action.get("encounter") if isinstance(action.get("encounter"), dict) else {},
        "combatants": [dict(item) for item in action.get("combatants") or [] if isinstance(item, dict)],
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
    if kind == "autofire":
        _click_autofire(action, rng)
        return
    if kind == "treatment":
        phase = action.get("phase")
        if phase == "psychoanalysis" and action.get("psychoanalysis_roll") is None:
            action["psychoanalysis_roll"] = roll_d100(rng)["roll"]
        elif phase == "recovery" and action.get("roll") is None:
            action["roll"] = roll_d100(rng)["roll"]
        return
    if kind == "development":
        _click_development(action, rng)
        return
    if kind == "psycho_cure":
        if action.get("phase") == "symptom_san":
            if action.get("roll") is None:
                action["roll"] = roll_d100(rng)["roll"]
        elif action.get("psychoanalysis_roll") is None:
            action["psychoanalysis_roll"] = roll_d100(rng)["roll"]
        return
    if kind == "tome_skim" and action.get("roll") is None and not action.get("skip_read_check"):
        action["roll"] = roll_d100(rng)["roll"]
        return
    if kind == "learn_spell" and action.get("roll") is None:
        action["roll"] = roll_d100(rng)["roll"]
        return
    if kind in {"luck_recover", "training"} and action.get("roll") is None:
        action["roll"] = roll_d100(rng)["roll"]
        return
    if kind == "self_help" and action.get("roll") is None:
        if action.get("use_key_connection"):
            action["bonus_dice"] = max(int(action.get("bonus_dice") or 0), 1)
            action["roll"] = _clicked_roll(action, rng)
        else:
            action["roll"] = roll_d100(rng)["roll"]
        return
    if kind in {"skill", "shot", "sanity", "insight", "first_aid", "medicine", "seek_cover"} and action["roll"] is None:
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


def _shot_malfunction(action: dict) -> int | None:
    """显式故障值优先。0 表示不检查。没写时才看攻击者身上的武器故障值。"""
    raw = action.get("malfunction")
    if raw is None:
        person = action.get("attacker") if isinstance(action.get("attacker"), dict) else {}
        raw = person.get("malfunction")
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        return None
    return raw


def _settle(action: dict, rng: random.Random) -> dict:
    rng.setstate(action["_rng_state"])
    queue = list(action["queue"])
    kind = action["kind"]
    if kind == "encounter_start":
        combatants = action.get("combatants") or []
        if not combatants:
            raise ValueError("开始遭遇需要参战名单")
        encounter = action.get("encounter") if isinstance(action.get("encounter"), dict) else {}
        return {
            "pending": None,
            "encounter": start_encounter(
                combatants,
                notes=encounter.get("notes", ""),
                foes=list(encounter.get("foes") or []),
            ),
        }
    if kind == "encounter_next":
        encounter = action.get("encounter") if isinstance(action.get("encounter"), dict) else {}
        combatants = action.get("combatants") if isinstance(action.get("combatants"), list) else encounter.get("combatants")
        if not combatants:
            raise ValueError("没有可推进的遭遇")
        result = advance_encounter(encounter, combatants)
        return {"pending": None, "encounter": result, "kp_note": result.get("kp_note", "")}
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
            malfunction=_shot_malfunction(action),
            fault_kind=action.get("fault_kind"),
        )
        if isinstance(magazine, int) and not isinstance(magazine, bool):
            note_spent_round(result, magazine, 1)
        return result
    if kind == "reload":
        return reload_magazine(
            action.get("magazine"),
            weapon_id=action.get("weapon_id"),
            capacity=action.get("capacity"),
            load=action.get("load") or "full",
        )
    if kind == "autofire":
        return _settle_autofire(action, rng, queue)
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
    if kind == "seek_cover":
        actor = action.get("actor") if isinstance(action.get("actor"), dict) else {}
        return resolve_seek_cover(
            actor,
            action.get("roll"),
            rng,
            queue,
            attacks_per_round=action.get("attacks_per_round") or 1,
            already_attacked_this_round=bool(action.get("already_attacked_this_round")),
        )
    if kind == "first_aid":
        return resolve_first_aid(action["actor"], action["target"], action["roll"], rng, queue)
    if kind == "medicine":
        return resolve_medicine(action["actor"], action["target"], action["roll"], rng, queue)
    if kind == "sanity":
        if action["current"] is None or not action["success"] or not action["failure"]:
            raise ValueError("理智检定需要当前理智、成功损失和失败损失")
        result = resolve_sanity(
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
        return _apply_habit_to_sanity(action, result)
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
    if kind == "treatment":
        return _settle_treatment(action, rng, queue)
    if kind == "psycho_cure":
        return resolve_psycho_cure(
            psychoanalysis=action.get("psychoanalysis") if action.get("psychoanalysis") is not None else 1,
            san=action.get("current") if action.get("current") is not None else 0,
            target_kind=action.get("target_kind") or "",
            target_id=action.get("target_id") or "",
            phobias=action.get("phobias"),
            manias=action.get("manias"),
            psychoanalysis_roll=action.get("psychoanalysis_roll"),
            roll=action.get("roll"),
            rng=rng,
            queue=queue,
            phase=action.get("phase") or "",
        )
    if kind == "self_help":
        return resolve_self_help(
            anchor=action.get("anchor") or "",
            current_san=action.get("current") if action.get("current") is not None else 0,
            roll=action.get("roll"),
            rng=rng,
            queue=queue,
            san_max=action.get("san_max") if action.get("san_max") is not None else 99,
            mythos=action.get("mythos"),
            use_key_connection=bool(action.get("use_key_connection")),
            key_connection=action.get("key_connection") or None,
            underlying=bool(action.get("underlying_insanity")),
            new_key_connection=action.get("new_key_connection") or None,
            promote_to_key_connection=bool(action.get("promote_to_key_connection")),
            forbidden=bool(action.get("forbidden")),
        )
    if kind == "luck_recover":
        return resolve_luck_recover(action.get("luck"), action.get("roll"), rng, queue)
    if kind == "habit_fear":
        return tick_habit_fear(action.get("habit_fear") or [])
    if kind in {"tome_skim", "tome_study", "learn_spell"}:
        return _settle_tome(kind, action, rng, queue)
    if kind == "background":
        return apply_background_edit(
            entries=action.get("entries") or [],
            key_connection=action.get("key_connection") or None,
            key_connection_entry_id=action.get("key_connection_entry_id") or None,
            op=action.get("op") or "",
            entry_id=action.get("entry_id") or None,
            category=action.get("category") or None,
            text=action.get("text") or "",
            actor="player",
        )
    if kind == "economy":
        if action.get("credit") is None:
            raise ValueError("经济回顾需要信用评级")
        return resolve_economy_review(
            credit=action["credit"],
            cash=action.get("cash"),
            assets=action.get("assets"),
            outcome=action.get("outcome") or "unchanged",
            era=action.get("era") or "1920s",
            social_security=bool(action.get("social_security")),
            target_band=action.get("target_band") or None,
            rng=rng,
            queue=queue,
        )
    if kind == "training":
        if action.get("skill_value") is None:
            raise ValueError("训练需要技能值")
        return resolve_training(
            action.get("skill_label") or "",
            action.get("skill_value"),
            action.get("roll"),
            rng,
            queue,
            months=action.get("months") if action.get("months") is not None else 4,
        )
    if kind == "development":
        return resolve_development_phase(
            action.get("entries") or [],
            action.get("rolls"),
            rng,
            queue,
            san=action.get("san") or 0,
            san_max=action.get("san_max") if action.get("san_max") is not None else 99,
        )
    if kind == "phobia":
        return resolve_phobia_roll(action.get("phobia_roll"), action.get("phobia_entry"), rng, queue)
    if kind == "mania":
        return resolve_mania_roll(action.get("mania_roll"), action.get("mania_entry"), rng, queue)
    raise ValueError(f"不认识的行动：{kind}")


def _settle_treatment(action: dict, rng: random.Random, queue: list[int]) -> dict:
    if action.get("phase") == "recovery":
        current = action.get("current")
        if current is None:
            raise ValueError("脱离检定缺少回复后的理智")
        checked = resolve_indefinite_recovery_check(current, action.get("roll"), rng, queue, auto=bool(action.get("auto")))
        if checked.get("pending"):
            pending = dict(checked["pending"])
            pending.update(
                {
                    "phase": "recovery",
                    "san": current,
                    "value": current,
                    "care": action.get("care"),
                    "treatment_roll": action.get("treatment_roll"),
                    "san_gain": action.get("san_gain"),
                    "needs_recovery_san_check": True,
                    "branch": "success",
                }
            )
            return {"pending": pending, "san": current, "needs_recovery_san_check": True}
        return {
            "pending": None,
            "kind": "treatment",
            "care": action.get("care") or "private",
            "branch": "success",
            "san": current,
            "san_gain": action.get("san_gain") or 0,
            "san_loss": 0,
            "treatment_roll": action.get("treatment_roll"),
            "needs_recovery_san_check": False,
            "blocked_next_month": False,
            "recovered": checked["recovered"],
            "roll": checked["roll"],
            "level": checked["level"],
            "success": checked["success"],
            "skipped": False,
            "kp_may_clear_at_downtime": not checked["recovered"],
        }
    if action.get("current") is None:
        raise ValueError("疗程需要当前理智")
    month = resolve_indefinite_treatment_month(
        care=action.get("care") or "private",
        current_san=action["current"],
        maximum_san=action.get("maximum") if action.get("maximum") is not None else 99,
        treatment_roll=action.get("treatment_roll"),
        asylum_threshold=action.get("asylum_threshold") if action.get("asylum_threshold") is not None else 50,
        psychoanalysis=action.get("psychoanalysis"),
        psychoanalysis_roll=action.get("psychoanalysis_roll"),
        blocked_this_month=bool(action.get("blocked_this_month")),
        rng=rng,
        queue=queue,
    )
    if month.get("pending"):
        pending = dict(month["pending"])
        pending["phase"] = "psychoanalysis"
        pending["care"] = month.get("care")
        return {**month, "pending": pending}
    if month.get("needs_recovery_san_check"):
        return {
            **month,
            "pending": {
                "kind": "理智",
                "phase": "recovery",
                "value": month["san"],
                "san": month["san"],
                "san_gain": month["san_gain"],
                "care": month["care"],
                "treatment_roll": month["treatment_roll"],
                "branch": month["branch"],
                "needs_recovery_san_check": True,
                "psychoanalysis_roll": month.get("psychoanalysis_roll"),
                "asylum_threshold": month.get("asylum_threshold"),
            },
        }
    return month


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
    if kind == "autofire":
        return _autofire_roll_events(action, result)
    if kind == "treatment":
        events = []
        if action.get("phase") != "recovery" and result.get("psychoanalysis_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "精神分析",
                        "roll": result.get("psychoanalysis_roll"),
                        "level": result.get("psychoanalysis_level"),
                        "success": result.get("psychoanalysis_success"),
                    },
                }
            )
        if action.get("phase") == "recovery" and result.get("roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "理智",
                        "roll": result.get("roll"),
                        "level": result.get("level"),
                        "success": result.get("success"),
                    },
                }
            )
        return events
    if kind == "development":
        events = []
        for item in result.get("items") or []:
            if not isinstance(item, dict) or item.get("roll") is None:
                continue
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "幕间成长",
                        "skill": item.get("label"),
                        "roll": item.get("roll"),
                        "improved": item.get("improved"),
                        "gain": item.get("gain"),
                        "total": item.get("total"),
                    },
                }
            )
        return events
    if kind == "psycho_cure":
        events = []
        if action.get("phase") != "symptom_san" and action.get("psychoanalysis_roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "精神分析",
                        "roll": action.get("psychoanalysis_roll"),
                        "level": result.get("psychoanalysis_level") or result.get("level"),
                        "success": result.get("psychoanalysis_success", result.get("success")),
                        "goal": "remove_symptom",
                    },
                }
            )
        if action.get("phase") == "symptom_san" and result.get("roll") is not None:
            events.append(
                {
                    "event": "roll",
                    "data": {
                        "kind": "理智",
                        "roll": result.get("roll"),
                        "level": result.get("level"),
                        "success": result.get("success"),
                        "goal": "remove_symptom",
                    },
                }
            )
        return events
    if kind == "luck_recover" and result.get("roll") is not None:
        return [
            {
                "event": "roll",
                "data": {
                    "kind": "幸运回复",
                    "roll": result.get("roll"),
                    "improved": bool(result.get("improved")),
                    "luck": result.get("luck"),
                    "luck_delta": result.get("luck_delta") or 0,
                },
            }
        ]
    if kind in {"tome_skim", "learn_spell"} and result.get("roll") is not None:
        return [
            {
                "event": "roll",
                "data": {
                    "kind": "阅读" if kind == "tome_skim" else "学法术",
                    "roll": result.get("roll"),
                    "level": result.get("level"),
                    "success": result.get("success"),
                    "skill": result.get("title"),
                },
            }
        ]
    if kind == "training" and result.get("roll") is not None:
        return [
            {
                "event": "roll",
                "data": {
                    "kind": "训练",
                    "skill": result.get("label"),
                    "roll": result.get("roll"),
                    "improved": bool(result.get("improved")),
                    "gain": result.get("gain") or 0,
                    "total": result.get("total"),
                },
            }
        ]
    if kind == "self_help" and result.get("roll") is not None:
        data = {
            "kind": "自救",
            "roll": result.get("roll"),
            "level": result.get("level"),
            "success": result.get("success"),
        }
        return [{"event": "roll", "data": _dice_fields(data, action.get("_dice"))}]
    if kind in {"shot", "first_aid", "medicine", "sanity", "insight", "seek_cover"}:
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
    sources = []
    for key in ("attacker", "defender", "actor", "target"):
        person = result.get(key)
        if isinstance(person, dict) and "hp" in person:
            sources.append(person)
    for person in result.get("targets") or []:
        if isinstance(person, dict) and "hp" in person:
            sources.append(person)
    for person in sources:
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
            for flag in ("bite_held", "bite_holding"):
                people[-1][flag] = bool(person.get(flag))
            if person.get("bite_holder_id"):
                people[-1]["bite_holder_id"] = person["bite_holder_id"]
            if person.get("bite_kind"):
                people[-1]["bite_kind"] = person["bite_kind"]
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
    if "encounter" in result:
        data["encounter"] = result["encounter"]
    if isinstance(result.get("raw_damage"), int) and not isinstance(result.get("raw_damage"), bool):
        data["raw_damage"] = result["raw_damage"]
    if isinstance(result.get("after_half"), int) and not isinstance(result.get("after_half"), bool):
        data["after_half"] = result["after_half"]
    if isinstance(result.get("note"), str) and result["note"]:
        data["note"] = result["note"]
    left = result.get("magazine_left")
    if isinstance(left, int) and not isinstance(left, bool) and left >= 0:
        data["magazine_left"] = left
        if isinstance(result.get("ammo_spent"), int) and not isinstance(result.get("ammo_spent"), bool):
            data["ammo_spent"] = result["ammo_spent"]
    wasted = result.get("wasted_ammo")
    if isinstance(wasted, int) and not isinstance(wasted, bool) and wasted > 0:
        data["wasted_ammo"] = wasted
    if result.get("malfunctioned"):
        data["malfunctioned"] = True
        if result.get("fault_kind"):
            data["fault_kind"] = result["fault_kind"]
        rounds_jammed = result.get("jam_rounds")
        if isinstance(rounds_jammed, int) and not isinstance(rounds_jammed, bool):
            data["jam_rounds"] = rounds_jammed
    if result.get("truncated") and result.get("reason"):
        data["truncated"] = True
        data["reason"] = result["reason"]
    if action.get("kind") == "seek_cover":
        data["cover_penalty_on_shooter"] = bool(result.get("cover_penalty_on_shooter"))
        data["lose_next_attack"] = bool(result.get("lose_next_attack"))
        data["lose_all_attacks"] = bool(result.get("lose_all_attacks"))
        lost = result.get("attacks_lost")
        if isinstance(lost, int) and not isinstance(lost, bool):
            data["attacks_lost"] = lost
    if action.get("kind") == "self_help" and not result.get("pending"):
        if isinstance(result.get("san_delta"), int) and not isinstance(result.get("san_delta"), bool):
            data["san_delta"] = result["san_delta"]
        data["key_connection"] = result.get("key_connection")
        data["key_connection_lost"] = bool(result.get("key_connection_lost"))
        if result.get("cleared_underlying"):
            data["underlying_insanity"] = False
        if isinstance(result.get("background_anchor"), str) and result["background_anchor"]:
            data["background_anchor"] = result["background_anchor"]
        if isinstance(result.get("background_note"), str) and result["background_note"]:
            data["background_note"] = result["background_note"]
        if isinstance(result.get("kp_note"), str) and result["kp_note"]:
            data["kp_note"] = result["kp_note"]
    if action.get("kind") == "psycho_cure" and not result.get("pending"):
        if isinstance(result.get("san_delta"), int) and not isinstance(result.get("san_delta"), bool):
            data["san_delta"] = result["san_delta"]
        data["san_gain"] = 0
        if result.get("removed") and result.get("target_kind") == "phobia":
            data["remove_phobia_id"] = result.get("target_id")
        if result.get("removed") and result.get("target_kind") == "mania":
            data["remove_mania_id"] = result.get("target_id")
        if result.get("psycho_relation_broken"):
            data["psycho_relation_broken"] = True
        if isinstance(result.get("note"), str) and result["note"]:
            data["background_note"] = result["note"]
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
    if should_mark_underlying(bool(result.get("indefinite"))):
        data["indefinite"] = True
        data["underlying_insanity"] = True
    lost = result.get("lost_today")
    if isinstance(lost, int) and not isinstance(lost, bool):
        data["san_lost_today"] = lost
    day_start = action.get("day_start")
    if action.get("kind") == "sanity" and isinstance(day_start, int) and not isinstance(day_start, bool) and day_start > 0:
        data["san_day_start"] = day_start
    if action.get("kind") == "treatment":
        if "blocked_next_month" in result:
            data["treatment_blocked_next"] = bool(result.get("blocked_next_month"))
        if result.get("care"):
            data["treatment_care"] = result["care"]
        if result.get("recovered") is True:
            data["underlying_insanity"] = False
            data["treatment_blocked_next"] = False
        if result.get("branch"):
            data["branch"] = result["branch"]
        if result.get("skipped"):
            data["skipped"] = True
        gain = result.get("san_gain")
        loss = result.get("san_loss")
        if isinstance(gain, int) and not isinstance(gain, bool):
            data["san_gain"] = gain
        if isinstance(loss, int) and not isinstance(loss, bool):
            data["san_loss"] = loss
    mark = result.get("skill_mark")
    if isinstance(mark, str) and mark.strip():
        data["skill_mark"] = mark.strip()
    if not result.get("pending") and isinstance(result.get("habit_fear"), list):
        data["habit_fear"] = result["habit_fear"]
    if action.get("kind") == "luck_recover" and not result.get("pending"):
        if isinstance(result.get("luck"), int) and not isinstance(result.get("luck"), bool):
            data["luck"] = result["luck"]
        if isinstance(result.get("luck_delta"), int) and not isinstance(result.get("luck_delta"), bool):
            data["luck_delta"] = result["luck_delta"]
    if action.get("kind") in {"tome_skim", "tome_study", "learn_spell"} and not result.get("pending"):
        delta = result.get("mythos_delta")
        if isinstance(delta, int) and not isinstance(delta, bool) and delta > 0 and isinstance(result.get("mythos"), int) and not isinstance(result.get("mythos"), bool):
            data["mythos"] = result["mythos"]
            data["skills_patch"] = [{"label": "克苏鲁神话", "total": result["mythos"]}]
        if isinstance(result.get("san"), int) and not isinstance(result.get("san"), bool):
            data["san"] = result["san"]
        if isinstance(result.get("san_max"), int) and not isinstance(result.get("san_max"), bool):
            data["san_max"] = result["san_max"]
        if isinstance(result.get("san_loss"), int) and not isinstance(result.get("san_loss"), bool):
            data["san_loss"] = result["san_loss"]
        if isinstance(result.get("tomes"), list):
            data["tomes"] = result["tomes"]
        data["tome_study_active"] = result.get("tome_study_active")
        if isinstance(result.get("spells"), list):
            data["spells"] = result["spells"]
        added = result.get("marks_added")
        if isinstance(added, list) and added:
            data["skill_marks_added"] = added
        if isinstance(result.get("kp_note"), str):
            data["kp_note"] = result["kp_note"]
        if isinstance(result.get("weeks"), int) and not isinstance(result.get("weeks"), bool):
            data["weeks"] = result["weeks"]
    if action.get("kind") == "background" and not result.get("pending"):
        if isinstance(result.get("background_entries"), list):
            data["background_entries"] = result["background_entries"]
        data["key_connection"] = result.get("key_connection")
        data["key_connection_entry_id"] = result.get("key_connection_entry_id")
        if isinstance(result.get("kp_note"), str):
            data["kp_note"] = result["kp_note"]
    if action.get("kind") == "economy" and not result.get("pending"):
        if isinstance(result.get("credit"), int) and not isinstance(result.get("credit"), bool):
            data["credit"] = result["credit"]
            data["skills_patch"] = [{"label": "信用评级", "total": result["credit"]}]
        for key in ("cash", "assets", "spending_level"):
            if isinstance(result.get(key), (int, float)) and not isinstance(result.get(key), bool):
                data[key] = result[key]
        if isinstance(result.get("credit_delta"), int) and not isinstance(result.get("credit_delta"), bool):
            data["credit_delta"] = result["credit_delta"]
        if isinstance(result.get("living_standard"), str):
            data["living_standard"] = result["living_standard"]
        if isinstance(result.get("table_cash"), (int, float)) and not isinstance(result.get("table_cash"), bool):
            data["table_cash"] = result["table_cash"]
        if result.get("economy_hard_times") is True:
            data["economy_hard_times"] = True
        if isinstance(result.get("reason"), str) and result["reason"]:
            data["reason"] = result["reason"]
        if isinstance(result.get("kp_note"), str):
            data["kp_note"] = result["kp_note"]
        if isinstance(result.get("rolls"), list):
            data["economy_rolls"] = result["rolls"]
    if action.get("kind") == "training" and not result.get("pending"):
        label = result.get("label")
        total = result.get("total")
        if isinstance(label, str) and label and isinstance(total, int) and not isinstance(total, bool):
            data["skills_patch"] = [{"label": label, "total": total}]
            data["training"] = {
                "label": label,
                "roll": result.get("roll"),
                "improved": bool(result.get("improved")),
                "gain": result.get("gain") or 0,
                "total": total,
            }
        data["san_delta"] = 0
        if isinstance(result.get("kp_note"), str):
            data["kp_note"] = result["kp_note"]
    if action.get("kind") == "development" and not result.get("pending"):
        items = [item for item in result.get("items") or [] if isinstance(item, dict)]
        data["development"] = items
        data["skills_patch"] = [
            {"label": item["label"], "total": item["total"]}
            for item in items
            if item.get("checked") and isinstance(item.get("label"), str) and isinstance(item.get("total"), int) and not isinstance(item.get("total"), bool)
        ]
        data["clear_skill_marks"] = True
        data["san_delta"] = result.get("san_delta") or 0
        if isinstance(result.get("san"), int) and not isinstance(result.get("san"), bool):
            data["san"] = result["san"]
        if isinstance(result.get("kp_note"), str):
            data["kp_note"] = result["kp_note"]
    return _tag_symptom(data, action)


def _optional_money(value: object) -> int | float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _settle_tome(kind: str, action: dict, rng: random.Random, queue: list[int]) -> dict:
    spec = _tome_spec(action)
    shared = {
        "tome": spec,
        "tomes": action.get("tomes") or [],
        "tome_study_active": action.get("tome_study_active"),
        "abandon": bool(action.get("abandon")),
    }
    if kind == "tome_skim":
        return resolve_tome_skim(
            **shared,
            mythos=action.get("mythos") if action.get("mythos") is not None else 0,
            san=action.get("san") if action.get("san") is not None else 0,
            san_max=action.get("san_max"),
            language_value=action.get("language_value"),
            roll=action.get("roll"),
            read_difficulty=action.get("read_difficulty") or "hard",
            skip_read_check=bool(action.get("skip_read_check")),
            believer=action.get("believer") is not False,
            rng=rng,
            queue=queue,
        )
    if kind == "tome_study":
        return resolve_tome_study(
            **shared,
            mythos=action.get("mythos") if action.get("mythos") is not None else 0,
            san=action.get("san") if action.get("san") is not None else 0,
            san_max=action.get("san_max"),
            believer=action.get("believer") is not False,
            study_pass=action.get("study_pass"),
            extra_skill_marks=action.get("extra_skill_marks") or [],
            skill_marks=action.get("skill_marks") or [],
            rng=rng,
            queue=queue,
        )
    return resolve_learn_spell(
        **shared,
        spell_name=action.get("spell_name") or "",
        spells=action.get("spells") or [],
        intelligence=action.get("intelligence"),
        roll=action.get("roll"),
        weeks=action.get("weeks"),
        allow_any_spell=False,
        san=action.get("san") if action.get("san") is not None else 0,
        san_max=action.get("san_max"),
        mythos=action.get("mythos") if action.get("mythos") is not None else 0,
        rng=rng,
        queue=queue,
    )


def _tome_spec(action: dict) -> dict:
    spec: dict = {}
    if action.get("tome_id"):
        spec["tome_id"] = action["tome_id"]
    for key in ("title", "language", "san_loss"):
        if action.get(key):
            spec[key] = action[key]
    for key in ("cmi", "cmf", "mythos_rating", "study_weeks"):
        if action.get(key) is not None:
            spec[key] = action[key]
    if action.get("spell_hints"):
        spec["spell_hints"] = action["spell_hints"]
    return spec


def _tome_text(resolution: dict) -> str:
    title = resolution.get("title") or "这本书"
    if resolution.get("op") == "skim" and not resolution.get("success"):
        return "没有读懂。不加神话，也不失去理智。"
    if resolution.get("op") == "skim":
        return f"泛读了《{title}》。克苏鲁神话 {resolution.get('mythos_before')} 到 {resolution.get('mythos')}。理智 {resolution.get('san')}，最大理智 {resolution.get('san_max')}。"
    if resolution.get("op") == "study":
        return f"精读了《{title}》。这一轮是 {resolution.get('weeks')} 周。克苏鲁神话 {resolution.get('mythos_before')} 到 {resolution.get('mythos')}。理智 {resolution.get('san')}，最大理智 {resolution.get('san_max')}。"
    name = resolution.get("spell_name") or "法术"
    if resolution.get("success") and resolution.get("learned") is False:
        return f"已经会{name}。花费 {resolution.get('weeks')} 周。学习法术不失去理智。"
    if resolution.get("success"):
        return f"学会了{name}。花费 {resolution.get('weeks')} 周。学习法术不失去理智。"
    return f"没有学会{name}。花费 {resolution.get('weeks')} 周。学习法术不失去理智。"


def _background_text(resolution: dict) -> str:
    key = resolution.get("key_connection")
    if isinstance(key, str) and key.strip():
        return f"背景已记下。关键连接是{key.strip()}。"
    return "背景已记下。现在没有关键连接。"


def _economy_text(resolution: dict) -> str:
    before = resolution.get("credit_before")
    after = resolution.get("credit")
    cash = resolution.get("cash")
    assets = resolution.get("assets")
    lines = [f"信用评级从 {before} 到 {after}。现金 {cash}，其他资产 {assets}。"]
    reason = resolution.get("reason")
    if isinstance(reason, str) and reason:
        lines.append(reason)
    note = resolution.get("kp_note")
    if isinstance(note, str) and note:
        lines.append(note)
    return "".join(lines)


def _apply_habit_to_sanity(action: dict, result: dict) -> dict:
    """带了存在名字时，按账本截断这次理智损失，并写回累计。"""
    creature = action.get("creature") or ""
    if not creature or result.get("pending"):
        return result
    rolled = result.get("loss") if isinstance(result.get("loss"), int) and not isinstance(result.get("loss"), bool) else 0
    capped = apply_habit_cap(action.get("habit_fear") or [], creature, rolled, cap=action.get("habit_cap"))
    actual = capped["actual"]
    current = action.get("current") if isinstance(action.get("current"), int) and not isinstance(action.get("current"), bool) else 0
    maximum = action.get("maximum") if isinstance(action.get("maximum"), int) and not isinstance(action.get("maximum"), bool) else 99
    lost_today = action.get("lost_today") if isinstance(action.get("lost_today"), int) and not isinstance(action.get("lost_today"), bool) else 0
    san = min(maximum, max(0, current - actual))
    lost = lost_today + actual
    day_start = action.get("day_start")
    result["loss"] = actual
    result["san"] = san
    result["lost_today"] = lost
    result["temporary_gate"] = actual >= 5 and san > 0
    result["permanent"] = san == 0
    result["indefinite"] = bool(isinstance(day_start, int) and not isinstance(day_start, bool) and day_start > 0 and lost >= fifth_value(day_start) and san > 0)
    result["habit_fear"] = capped["habit_fear"]
    result["habit_rolled"] = capped["rolled_loss"]
    return result


def _development_text(resolution: dict) -> str:
    lines = []
    for item in resolution.get("items") or []:
        if not isinstance(item, dict) or item.get("skipped"):
            continue
        label = item.get("label") or "技能"
        if item.get("improved"):
            lines.append(f"{label} 出目 {item.get('roll')}，成长 {item.get('gain')}，现在是 {item.get('total')}。")
        else:
            lines.append(f"{label} 出目 {item.get('roll')}，没有成长。")
    delta = resolution.get("san_delta")
    if isinstance(delta, int) and not isinstance(delta, bool) and delta > 0:
        lines.append(f"技能跨过 90，理智加 {delta}，现在是 {resolution.get('san')}。")
    if not lines:
        lines.append("没有可成长的技能。")
    note = resolution.get("kp_note")
    if isinstance(note, str) and note.strip():
        lines.append(note.strip())
    return "\n".join(lines)


def _click_development(action: dict, rng: random.Random) -> None:
    """一次点击补齐每个已标记技能还缺的玩家百分骰。1D10 仍留到结算。"""
    if not action.get("click"):
        return
    rolls = []
    for item in action.get("rolls") or []:
        if isinstance(item, bool) or not isinstance(item, int):
            break
        rolls.append(item)
    while len(rolls) < len(marked_entries(action.get("entries") or [])):
        rolls.append(roll_d100(rng)["roll"])
    action["rolls"] = rolls


def _attach_skill_mark(action: dict, result: dict) -> None:
    """成功且没有净奖励时，在结算上记下一个技能名。名字不可靠就不标记。"""
    if result.get("pending") or action.get("kind") == "development":
        return
    candidate = _mark_candidate(action, result)
    if candidate is None:
        return
    label, won, success, net = candidate
    if not label:
        result["skill_mark_reason"] = "未提供技能名，本次不标记"
        return
    if eligible_for_mark(label, success=success, net_bonus=net, opposed_won=won, used_luck=bool(action.get("used_luck"))):
        result["skill_mark"] = label


def _mark_candidate(action: dict, result: dict) -> tuple[str, bool, bool, int] | None:
    kind = action.get("kind")
    given = action.get("skill_label") if isinstance(action.get("skill_label"), str) else ""
    label = given.strip()
    if kind == "skill":
        return label, True, bool(result.get("success")), _result_net(result, action)
    if kind == "shot":
        return label or "射击", True, bool(result.get("hit")), _result_net(result, action)
    if kind in {"semiauto", "autofire"}:
        groups = result.get("shots") if kind == "semiauto" else result.get("groups")
        for shot in groups or []:
            if isinstance(shot, dict) and shot.get("hit") and _result_net(shot, action) <= 0:
                return label or "射击", True, True, 0
        return None
    if kind == "first_aid":
        return label or "急救", True, bool(result.get("success")), _result_net(result, action)
    if kind == "medicine":
        return label or "医学", True, bool(result.get("success")), _result_net(result, action)
    if kind in {"melee", "maneuver"}:
        winner = result.get("winner")
        if winner == "attacker":
            return label or "格斗", True, True, _side_net(action, "attacker")
        if winner == "defender":
            response = action.get("response") or "反击"
            fallback = "闪避" if response == "闪避" else "格斗"
            return label or fallback, True, True, _side_net(action, "defender")
    return None


def _result_net(result: dict, action: dict) -> int:
    net = result.get("net")
    if isinstance(net, int) and not isinstance(net, bool):
        return net
    return net_dice(action.get("bonus_dice") or 0, action.get("penalty_dice") or 0)["net"]


def _side_net(action: dict, side: str) -> int:
    dice = action.get("_attacker_dice" if side == "attacker" else "_defender_dice")
    if isinstance(dice, dict):
        net = dice.get("net")
        if isinstance(net, int) and not isinstance(net, bool):
            return net
    if side == "attacker":
        return net_dice(action.get("bonus_dice") or 0, action.get("penalty_dice") or 0)["net"]
    return 0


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


def _tracked_magazine(action: dict) -> int | None:
    magazine = action.get("magazine")
    if isinstance(magazine, int) and not isinstance(magazine, bool):
        return magazine
    return None


def _autofire_targets(action: dict) -> list[dict]:
    raw = action.get("targets")
    targets = [dict(item) for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
    if not targets and isinstance(action.get("target"), dict):
        targets = [dict(action["target"])]
    if not targets:
        raise ValueError("弹幕至少要有一个目标")
    if action.get("half_hidden"):
        for item in targets:
            item.setdefault("half_hidden", True)
    return targets


def _settle_autofire(action: dict, rng: random.Random, queue: list[int]) -> dict:
    tracked = _tracked_magazine(action)
    attacker = action.get("attacker") or {}
    targets = _autofire_targets(action)
    if tracked is not None and tracked < 1:
        return empty_magazine(attacker, targets[0])
    result = resolve_autofire(
        attacker,
        targets,
        mode=action.get("mode") or "full_auto",
        difficulty=action.get("difficulty") or "常规",
        burst_size=action.get("burst_size"),
        bullets_per_target=action.get("bullets_per_target"),
        magazine=tracked,
        malfunction=action.get("malfunction"),
        fault_kind=action.get("fault_kind"),
        rolls=action.get("rolls"),
        rng=rng,
        queue=queue,
        bonus_dice=action.get("bonus_dice") or 0,
        penalty_dice=action.get("penalty_dice") or 0,
    )
    pending = result.get("pending")
    if isinstance(pending, dict):
        prefix = []
        for group in result.get("groups") or []:
            roll = group.get("roll") if isinstance(group, dict) else None
            if isinstance(roll, int) and not isinstance(roll, bool):
                prefix.append(roll)
        remembered = dict(pending)
        remembered["rolls"] = prefix
        result["pending"] = remembered
        return result
    plan = result.get("plan") if isinstance(result.get("plan"), dict) else {}
    if plan.get("truncated"):
        result["truncated"] = True
        if not result.get("reason"):
            result["reason"] = "弹匣不够，后面的弹幕没有打出去。"
    if tracked is not None:
        spent = result.get("ammo_spent")
        if not isinstance(spent, int) or isinstance(spent, bool) or spent < 0:
            spent = 0
        note_spent_round(result, tracked, min(spent, tracked))
    return result


def _click_autofire(action: dict, rng: random.Random) -> None:
    """一次点击只补齐下一组还没有的出目。已给出的前缀原样保留。"""
    if not action.get("click"):
        return
    tracked = _tracked_magazine(action)
    if tracked is not None and tracked < 1:
        return
    attacker = action.get("attacker") or {}
    if "shoot" not in attacker:
        return
    targets = _autofire_targets(action)
    plan = plan_autofire_barrages(
        attacker["shoot"],
        targets,
        mode=action.get("mode") or "full_auto",
        burst_size=action.get("burst_size"),
        bullets_per_target=action.get("bullets_per_target"),
        magazine=tracked,
        bonus_dice=action.get("bonus_dice") or 0,
        penalty_dice=action.get("penalty_dice") or 0,
        difficulty=action.get("difficulty") or "常规",
    )
    groups = plan.get("groups") or []
    if not groups:
        action["_known_before"] = 0
        return
    rolls = _leading_rolls(action.get("rolls"), len(groups))
    action["_known_before"] = len(rolls)
    if len(rolls) >= len(groups):
        action["rolls"] = rolls
        return
    planned = groups[len(rolls)]
    extra = int(planned.get("accumulated_penalty") or 0) + (1 if planned.get("half_hidden") else 0)
    capped = cap_penalty_escalate_difficulty(
        planned.get("difficulty") or "常规",
        planned.get("bonus_dice") or 0,
        (planned.get("penalty_dice") or 0) + extra,
    )
    if capped["net"] == 0:
        rolls.append(roll_d100(rng)["roll"])
    else:
        picked = roll_bonus_penalty(capped["bonus_dice"], capped["penalty_dice"], rng)
        action["_dice"] = picked
        rolls.append(picked["roll"])
    action["rolls"] = rolls


def _autofire_roll_events(action: dict, result: dict) -> list[dict]:
    groups = result.get("groups") if isinstance(result.get("groups"), list) else []
    start = action.get("_known_before") if action.get("click") else 0
    if not isinstance(start, int) or isinstance(start, bool) or start < 0:
        start = 0
    events = []
    for group in groups[start:]:
        if not isinstance(group, dict) or group.get("roll") is None:
            continue
        data = {
            "kind": "弹幕",
            "roll": group["roll"],
            "level": group.get("level"),
            "success": group.get("hit"),
            "check_index": group.get("check_index"),
            "bullets": group.get("bullets"),
            "hits": group.get("hits"),
            "damage": group.get("damage"),
            "accumulated_penalty": group.get("accumulated_penalty"),
            "target_id": group.get("target_id"),
        }
        events.append({"event": "roll", "data": _tag_symptom(_dice_fields(data, group), action)})
    return events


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
    if action.get("effect") in {"escape_bite", "挣脱咬住"}:
        if not attacker.get("auto") and action["attacker_roll"] is None:
            action["attacker_roll"] = roll_d100(rng)["roll"]
            return
        if not defender.get("auto") and action["defender_roll"] is None and action["attacker_roll"] is not None:
            action["defender_roll"] = roll_d100(rng)["roll"]
        return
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
    if action.get("effect") in {"escape_bite", "挣脱咬住"}:
        if attacker.get("auto") and action["attacker_roll"] is None:
            action["attacker_roll"] = roll_d100(rng)["roll"]
        if defender.get("auto") and action["defender_roll"] is None and action["attacker_roll"] is not None:
            action["defender_roll"] = roll_d100(rng)["roll"]
        return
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
    if kind in {"shot", "semiauto", "autofire"}:
        return "射击"
    if kind == "seek_cover":
        return "寻找掩体"
    if kind == "first_aid":
        return "急救 治疗"
    if kind == "medicine":
        return "医学 治疗"
    if kind == "sanity":
        return "理智检定"
    if kind == "insight":
        return "临时疯狂"
    if kind == "treatment":
        return "不定性疯狂"
    if kind == "development":
        return "幕间成长"
    if kind == "self_help":
        return "自救"
    if kind == "luck_recover":
        return "回复幸运值"
    if kind == "habit_fear":
        return "习惯恐惧"
    if kind == "training":
        return "训练"
    if kind == "economy":
        return "信用评级"
    if kind in {"tome_skim", "tome_study", "learn_spell"}:
        return "阅读魔法书"
    if kind == "background":
        return "调查员背景"
    if kind == "psycho_cure":
        return "精神分析"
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
    "seek_cover": "寻找掩体",
}
