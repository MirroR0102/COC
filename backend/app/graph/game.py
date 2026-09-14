"""KP 跑团主图。

图结构（v0.3）：
    router ──需求检查/战斗──▶ combat ──▶ narrate ──▶ resolve ──▶ END
      ├─────需要技能检定──▶ roll ──▶ narrate
      └─────否则────────────────▶ narrate

- combat：战斗轮结算（玩家攻击/逃离 + 敌人反击 + 濒死维持），数值全部由规则引擎产出；
- resolve：执行 KP 输出里的系统标记（[[SAN:..]] / [[MOB:..]] / [[COMBAT:END]]）。
"""
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from app.kb import search_rules
from app.llm.providers import get_llm, llm_available
from app.rules import combat as COMBAT
from app.rules import sanity as SANITY
from app.rules.creation import derive as derive_attributes
from app.rules.dice import skill_check
from app.vectorstore.store import search

from .state import GameState

KP_SYSTEM_PROMPT = """你是克苏鲁跑团（CoC 第七版）的守秘人（KP），正在主持一场单人冒险。

叙事要求：
1. 用第二人称"你"描述玩家角色的所见所感，营造悬疑、压抑的氛围
2. 篇幅严格控制在 120~220 字：只写一个场景切片，点到为止，不要铺陈成小说；
   结尾另起一行，用一行给出 2~3 个可行的行动方向
3. 检定由系统完成：{roll_info} 是本次检定的真实结果，你必须严格依据它叙事，
   绝不自行编造骰点或检定结论
4. 不确定的细节可以即兴发挥，但不替玩家做决定，不替玩家说话
5. 输出纯文本，不要使用 Markdown 标记（如 **、#、- 等）；需要强调时用文字本身
6. 检定/战斗/理智的结果会以「系统结算记录」形式提供给你（仅供叙事参考）。你的回复
   只写叙事正文，绝不输出「【战斗结算】」「【理智检定】」这类系统格式文本，
   也不得编造与记录不符的结果

系统标记（玩家不可见；仅在剧情确实需要时输出，放在回复最末尾、单独成行。
标记之外不要写任何说明文字——尤其不要写「系统指令：」这类前缀，否则会泄露给玩家）：
- 需要玩家做理智检定时：[[SAN:成功损失/失败损失]]（如 [[SAN:1/1D4]]）
- 敌对目标出现、需要进入战斗时（每个敌人一行）：[[MOB:名称|hp=11|dodge=30|fight=45|dmg=1D4|db=0|armor=0|dex=50]]
- 战斗彻底结束（全灭/脱离/停战）时：[[COMBAT:END]]
战斗中你会收到【战斗简报】（敌我血量与命中结果），你只负责描写画面与后果，绝不自行结算或编造数值。
"""

# 动作关键词 → COC7 技能名（技能值从角色卡读取，缺失则回落基础值）
ACTION_SKILLS: dict[str, str] = {
    "侦查": "侦查",
    "观察": "侦查",
    "查看": "侦查",
    "检查": "侦查",
    "搜索": "侦查",
    "翻找": "侦查",
    "打量": "侦查",
    "聆听": "聆听",
    "倾听": "聆听",
    "听": "聆听",
    "开枪": "射击(手枪)",
    "射击": "射击(手枪)",
    "闪避": "闪避",
    "躲避": "闪避",
    "格斗": "格斗(斗殴)",
    "搏斗": "格斗(斗殴)",
    "挥拳": "格斗(斗殴)",
    "投掷": "投掷",
    "扔": "投掷",
    "心理学": "心理学",
    "察言观色": "心理学",
    "图书馆": "图书馆使用",
    "查阅": "图书馆使用",
    "潜行": "潜行",
    "蹑手蹑脚": "潜行",
    "偷偷": "潜行",
    "急救": "急救",
    "包扎": "急救",
    "攀爬": "攀爬",
    "开锁": "锁匠",
    "撬锁": "锁匠",
    "追踪": "追踪",
    "驾驶": "汽车驾驶",
    "说服": "说服",
    "恐吓": "恐吓",
    "取悦": "取悦",
    "医学": "医学",
    "神秘学": "神秘学",
    "历史": "历史",
    "博物学": "博物学",
}

# COC7 基础技能值（角色卡未列出该技能时使用）
BASE_SKILLS: dict[str, int] = {
    "侦查": 25,
    "聆听": 20,
    "射击(手枪)": 20,
    "闪避": 25,
    "格斗(斗殴)": 25,
    "投掷": 20,
    "心理学": 10,
    "图书馆使用": 20,
    "潜行": 20,
    "急救": 30,
    "攀爬": 20,
    "锁匠": 1,
    "追踪": 10,
    "汽车驾驶": 20,
    "说服": 10,
    "恐吓": 15,
    "取悦": 15,
    "医学": 1,
    "神秘学": 5,
    "历史": 5,
    "博物学": 10,
}


def _match_skill(action: str) -> str | None:
    """从玩家行动里匹配一个 COC7 技能名。"""
    return next((skill for kw, skill in ACTION_SKILLS.items() if kw in action), None)


def _skill_value(state: GameState, skill: str) -> int:
    """技能值：优先角色卡，其次 COC7 基础值。

    角色卡技能名与检定技能名做「主名」比较（"射击" ↔ "射击(手枪)"）。
    """
    character = state.get("character") or {}
    base_name = skill.split("(")[0]
    for key, value in (character.get("skills") or {}).items():
        if str(key).split("(")[0] == base_name:
            try:
                return int(value)
            except (TypeError, ValueError):
                break
    return BASE_SKILLS.get(skill, 20)


# ── KP 系统标记（LLM 触发、引擎执行）──
MARKER_RE = re.compile(r"\[\[(SAN|MOB|COMBAT)\s*:([^\]]*)\]\]", re.I)
# 标记被剥掉后可能残留的标签行（如「系统指令：」），整行丢弃
RESIDUE_RE = re.compile(r"^[ \t]*(?:系统指令|系统标记|系统提示|指令|标记)[ \t]*[:：]?[ \t]*$", re.M)
ATTACK_WORDS = (
    "攻击", "开枪", "射击", "砍", "捅", "刺", "殴打", "出拳", "挥拳",
    "搏斗", "打他", "打它", "开枪打", "射击他", "射击它",
)
FLEE_WORDS = ("逃跑", "逃走", "撤离", "撤退", "逃离", "拔腿", "溜走")


def parse_markers(text: str) -> tuple[str, list[dict[str, str]]]:
    """从 KP 文本中提取系统标记，返回（去除标记的文本, 标记列表）。"""
    markers: list[dict[str, str]] = []

    def _collect(match: re.Match) -> str:
        markers.append({"kind": match.group(1).upper(), "args": match.group(2).strip()})
        return ""

    clean = MARKER_RE.sub(_collect, text or "")
    clean = RESIDUE_RE.sub("", clean)
    clean = re.sub(r"[ \t]+\n", "\n", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean, markers


def _parse_mob(args: str) -> dict:
    """解析 [[MOB:名称|hp=..|dodge=..|fight=..|dmg=..|db=..|armor=..|dex=..]]。"""
    parts = [p.strip() for p in args.split("|") if p.strip()]
    mob: dict = {
        "name": parts[0] if parts else "未知存在",
        "hp": 10, "hp_max": 10, "dodge": 25, "fight": 40,
        "dmg": "1D3", "db": "0", "armor": 0, "dex": 50, "status": "alive",
    }
    for part in parts[1:]:
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        key, value = key.strip().lower(), value.strip()
        if key in ("hp", "dodge", "fight", "armor", "dex"):
            try:
                mob[key] = int(float(value))
            except ValueError:
                pass
        elif key == "dmg":
            mob["dmg"] = value
        elif key == "db":
            mob["db"] = value
    mob["hp_max"] = mob["hp"]
    return mob


def _is_attack(action: str) -> bool:
    return any(word in action for word in ATTACK_WORDS)


def _is_flee(action: str) -> bool:
    return any(word in action for word in FLEE_WORDS)


def _pick_weapon(action: str) -> str:
    """从行动文本推断使用的武器（名称直接命中优先，否则按关键词）。"""
    for name in COMBAT.WEAPONS:
        if name in action:
            return name
    if any(k in action for k in ("开枪", "射击", "枪", "左轮")):
        return COMBAT.FIREARM_DEFAULT
    if "刀" in action or "匕首" in action:
        return "小刀"
    if "斧" in action:
        return "手斧"
    if "棍" in action or "棒" in action:
        return "棍棒"
    return "徒手"


def _character_db(character: dict) -> str:
    """角色的伤害加值（由属性推导）。"""
    try:
        return str(derive_attributes(character.get("attrs") or {}, int(character.get("age") or 30)).get("db", "0"))
    except Exception:
        return "0"


def _combat_brief(state: GameState) -> str:
    """从 combat_event / 战斗状态生成给 KP 的简报。"""
    event = state.get("combat_event")
    if not event:
        return ""
    lines = [f"【战斗简报·第 {event.get('round')} 轮】"]
    lines.extend(event.get("log") or [])
    for enemy in event.get("enemies") or []:
        state_text = "已倒下" if enemy.get("status") != "alive" else f"HP {enemy.get('hp')}/{enemy.get('hp_max')}"
        lines.append(f"敌人：{enemy.get('name')}（{state_text}）")
    player = event.get("player") or {}
    if player:
        lines.append(f"你：HP {player.get('hp')}/{player.get('hp_max')}")
    return "\n".join(lines)


def _router(state: GameState) -> GameState:
    """路由节点：决定本轮走 战斗结算 / 技能检定 / 直接叙事。"""
    action = (state.get("action") or "").strip()
    status = state.get("status") or {}
    combat = state.get("combat") or {}
    if status.get("dying") or (combat.get("active") and action):
        return {**state, "route": "combat", "needs_roll": False}
    needs_roll = bool(action) and _match_skill(action) is not None
    return {**state, "route": "roll" if needs_roll else "narrate", "needs_roll": needs_roll}


def _roll(state: GameState) -> GameState:
    """检定节点：调用 COC7 规则引擎产出真实骰点（LLM 无权编造）。

    技能值取自角色卡，未列出该技能时用 COC7 基础值。
    """
    action = state.get("action") or ""
    skill = _match_skill(action) or "侦查"
    result = skill_check(_skill_value(state, skill))
    result["skill_name"] = skill
    return {**state, "roll": result, "phase": "roll"}


def _combat_turn(state: GameState) -> GameState:
    """战斗节点：玩家攻击/逃离 → 敌人反击 → 濒死维持检定，全部由规则引擎结算。"""
    character = dict(state.get("character") or {})
    attrs = character.get("attrs") or {}
    combat = dict(state.get("combat") or {})
    enemies = [dict(e) for e in (combat.get("enemies") or [])]
    status = dict(state.get("status") or {})
    action = state.get("action") or ""
    logs: list[str] = []

    if not combat.get("active") and any(e.get("status") == "alive" for e in enemies):
        combat = {"active": True, "round": int(combat.get("round") or 1), "enemies": enemies, "status": "fighting"}
    combat.setdefault("status", "fighting")
    combat.setdefault("round", 1)
    combat["enemies"] = enemies

    # ── 濒死维持检定（每轮一次）──
    if status.get("dying") and not status.get("dead"):
        cc = COMBAT.con_check(int(attrs.get("体质") or 50))
        if cc["success"]:
            logs.append(f"濒死维持：体质检定 D100={cc['roll']} ≤ {cc['target']} —— 你还剩最后一口气")
        else:
            status["dead"] = True
            character["hp"] = 0
            combat["active"] = False
            combat["status"] = "player_dead"
            logs.append(f"濒死维持：体质检定 D100={cc['roll']} > {cc['target']} —— 你倒下了")

    player_attack = None
    enemy_attacks: list[dict] = []

    if not status.get("dead") and not status.get("unconscious") and combat.get("active"):
        if _is_flee(action):
            dex = int(attrs.get("敏捷") or 50)
            flee = skill_check(dex)
            if flee["success"]:
                combat["active"] = False
                combat["status"] = "escaped"
                status["escaped"] = True
                logs.append(f"脱离战斗：敏捷检定 D100={flee['roll']} ≤ {dex} 成功，你突出了包围")
            else:
                logs.append(f"脱离战斗：敏捷检定 D100={flee['roll']} > {dex} 失败，你被拦住了")
        elif _is_attack(action):
            weapon_name = _pick_weapon(action)
            weapon = COMBAT.WEAPONS[weapon_name]
            target = next((e for e in enemies if e.get("status") == "alive" and e["name"] in action), None) \
                or next((e for e in enemies if e.get("status") == "alive"), None)
            if target is None:
                logs.append("已经没有可以攻击的目标了")
            else:
                skill_name = weapon["skill"]
                skill_val = _skill_value(state, skill_name)
                if weapon.get("melee"):
                    res = COMBAT.resolve_melee(
                        skill_val,
                        {"dodge": int(target.get("dodge") or 0), "fight": int(target.get("fight") or 0)},
                        weapon,
                        _character_db(character),
                    )
                    band = "近战"
                else:
                    band = "长射程" if ("远" in action or "长" in action) else "基础"
                    res = COMBAT.resolve_firearm(skill_val, band, weapon)
                if res.get("hit"):
                    dmg = int(res["damage"]["total"])
                    applied = COMBAT.apply_damage(int(target.get("hp") or 0), dmg, int(target.get("armor") or 0))
                    target["hp"] = applied["hp_after"]
                    if target["hp"] <= 0:
                        target["status"] = "dead"
                    player_attack = {
                        "weapon": weapon_name, "band": band, "target": target["name"],
                        "damage": applied["damage"], "target_hp": target["hp"],
                        "target_hp_max": target.get("hp_max"), "breakdown": res["damage"]["breakdown"],
                    }
                    logs.append(
                        f"你使用{weapon_name}命中了{target['name']}：伤害 {applied['damage']}（{res['damage']['breakdown']}），"
                        f"对方 HP {target['hp']}/{target.get('hp_max')}" + ("，已倒下" if target["status"] == "dead" else "")
                    )
                else:
                    player_attack = {"weapon": weapon_name, "band": band, "target": target["name"], "hit": False}
                    logs.append(f"你使用{weapon_name}的攻击落空了")

        # ── 敌人反击（存活敌人各一次）──
        if combat.get("active") and not status.get("dead"):
            player_dodge = _skill_value(state, "闪避")
            for enemy in enemies:
                if enemy.get("status") != "alive":
                    continue
                adv_weapon = {"damage": enemy.get("dmg") or "1D3", "add_db": True}
                er = COMBAT.resolve_melee(
                    int(enemy.get("fight") or 40),
                    {"dodge": player_dodge, "fight": 0},
                    adv_weapon,
                    str(enemy.get("db") or "0"),
                )
                entry = {"name": enemy["name"], "hit": False}
                if er.get("hit"):
                    dmg = int(er["damage"]["total"])
                    applied = COMBAT.apply_damage(int(character.get("hp") or 0), dmg, 0)
                    character["hp"] = applied["hp_after"]
                    entry.update({"hit": True, "damage": applied["damage"], "breakdown": er["damage"]["breakdown"]})
                    logs.append(f"{enemy['name']}击中你：伤害 {applied['damage']}，你的 HP {character['hp']}/{character.get('hp_max')}")
                    if COMBAT.is_major_wound(applied["damage"], int(character.get("hp_max") or 1)):
                        cc = COMBAT.con_check(int(attrs.get("体质") or 50))
                        if not cc["success"]:
                            status["unconscious"] = True
                            combat["active"] = False
                            combat["status"] = "knockout"
                            logs.append("这是重伤！体质检定失败，你眼前一黑，昏了过去")
                        else:
                            logs.append("这是重伤！体质检定成功，你咬牙撑住了")
                    if character["hp"] <= 0 and not status.get("dead"):
                        status["dying"] = True
                        combat["active"] = False
                        combat["status"] = "player_dying"
                        logs.append("你的生命值归零——濒死，必须有人稳定伤情，否则每轮体质检定决定生死")
                else:
                    logs.append(f"{enemy['name']}的攻击被你闪开")
                enemy_attacks.append(entry)

        # ── 敌人全灭 → 战斗自动结束 ──
        if combat.get("active") and enemies and all(e.get("status") != "alive" for e in enemies):
            combat["active"] = False
            combat["status"] = "cleared"
            logs.append("敌人全部倒下，战斗结束")

    combat["enemies"] = enemies
    combat["round"] = int(combat.get("round") or 1) + (1 if combat.get("active") else 0)

    event = {
        "round": int(combat.get("round") or 1),
        "player_attack": player_attack,
        "enemy_attacks": enemy_attacks,
        "enemies": [
            {"name": e["name"], "hp": e.get("hp"), "hp_max": e.get("hp_max"), "status": e.get("status", "alive")}
            for e in enemies
        ],
        "player": {
            "hp": character.get("hp"), "hp_max": character.get("hp_max"),
            "status": (
                "dead" if status.get("dead") else
                "dying" if status.get("dying") else
                "unconscious" if status.get("unconscious") else "ok"
            ),
        },
        "log": logs,
    }
    return {
        **state,
        "character": character,
        "combat": combat,
        "status": status,
        "combat_event": event,
        "phase": "combat",
    }


def _resolve(state: GameState) -> GameState:
    """结算节点：执行 KP 输出的系统标记（SAN 检定 / 敌人登场 / 战斗结束）。"""
    markers = state.get("markers") or []
    if not markers:
        return state

    character = dict(state.get("character") or {})
    attrs = character.get("attrs") or {}
    combat = dict(state.get("combat") or {})
    daily = int(state.get("daily_san_loss") or 0)
    san_event = None

    for marker in markers:
        kind, args = marker.get("kind"), marker.get("args", "")
        if kind == "SAN":
            try:
                event = SANITY.evaluate_sanity_event(
                    int(character.get("san") or 50),
                    args,
                    int(attrs.get("智力") or 50),
                    daily,
                )
            except Exception:
                continue
            character["san"] = event["san_after"]
            daily = event["daily"]["after"]
            san_event = event
        elif kind == "MOB":
            if not combat.get("active"):
                combat = {"active": True, "round": 1, "enemies": [], "status": "fighting"}
            combat.setdefault("enemies", []).append(_parse_mob(args))
        elif kind == "COMBAT":
            if combat and args.upper().startswith("END"):
                combat["active"] = False
                combat["status"] = "ended"

    return {
        **state,
        "character": character,
        "combat": combat,
        "daily_san_loss": daily,
        "san_event": san_event,
        "phase": "end",
    }


async def _narrate(state: GameState) -> GameState:
    """叙事节点：LLM 以 KP 身份产出旁白（流式累积），RAG 检索剧本背景注入上下文。

    这里用 astream 而不是 ainvoke：token 级事件会被 LangGraph 捕获，
    /api/game/turn/stream 据此向前端逐字推送。
    """
    action = state.get("action") or ""
    history = (state.get("history") or [])[-8:]

    roll = state.get("roll")
    if roll:
        roll_info = (
            f"{roll.get('skill_name', '技能')}检定：出目 {roll['roll']} / "
            f"目标 {roll['target']} → {roll['degree']}"
        )
    else:
        roll_info = "本轮无检定"

    # 剧本检索：绑定了剧本就只在该剧本的分块里检索，避免跨剧本串味
    scenario_id = state.get("scenario_id")
    hits = search(
        "scenario",
        action or "开场 背景 现状",
        top_k=3,
        where={"scenario_id": scenario_id} if scenario_id else None,
    )
    context = "\n\n".join(f"- {d}" for d in hits) if hits else "（本局未绑定剧本，或剧本库为空）"

    # 规则检索：仅在行动语句明显涉及规则/判定时注入，避免干扰叙事
    rule_ref = ""
    try:
        if action:
            hits_r = [h for h in search_rules(action, top_k=2) if h["score"] >= 8]
            if hits_r:
                rule_ref = "\n".join(f"- {h['text'][:300]}" for h in hits_r)
    except Exception:
        rule_ref = ""

    character = state.get("character") or {}
    if character:
        char_brief = (
            f"{character.get('name', '调查员')}"
            f"（{character.get('occupation') or '职业不详'}），"
            f"HP {character.get('hp', '?')}/{character.get('hp_max', '?')}，"
            f"SAN {character.get('san', '?')}/{character.get('san_max', '?')}"
        )
    else:
        char_brief = "（未提供角色卡）"

    messages = [
        SystemMessage(content=KP_SYSTEM_PROMPT.format(roll_info=roll_info)),
        SystemMessage(content=f"调查员：{char_brief}"),
        SystemMessage(content=f"剧本背景资料：\n{context}"),
        *(
            [SystemMessage(content=_combat_brief(state))]
            if _combat_brief(state)
            else []
        ),
        *(
            [
                SystemMessage(
                    content="【理智事件】" + "；".join((state.get("san_event") or {}).get("logs") or [])
                )
            ]
            if state.get("san_event")
            else []
        ),
        *(
            [
                SystemMessage(
                    content=(
                        "【系统结算记录】（已生效的历史结果，仅供保持叙事一致；"
                        "不要照抄格式、不要输出系统文本）：\n"
                        + "\n".join(state.get("sys_notes") or [])
                    )
                )
            ]
            if state.get("sys_notes")
            else []
        ),
        *(
            [
                SystemMessage(
                    content=(
                        "规则参考（仅当需要向玩家解释规则或判定依据时参考；"
                        f"旁白风格与数值一律以系统指令为准）：\n{rule_ref}"
                    )
                )
            ]
            if rule_ref
            else []
        ),
        *[
            HumanMessage(content=m["content"])
            if m.get("role") == "user"
            else AIMessage(content=m["content"])
            for m in history
        ],
    ]
    if action:
        messages.append(HumanMessage(content=f"玩家行动：{action}"))

    try:
        if not llm_available():
            reply = "（KP 已就位，但尚未配置 LLM —— 请在 backend/.env 填入 OPENAI_API_KEY）"
        else:
            parts: list[str] = []
            async for piece in get_llm().astream(messages):
                if isinstance(piece.content, str):
                    parts.append(piece.content)
            reply = "".join(parts)
    except Exception as exc:  # LLM 异常不打断流程，错误信息透出给前端
        reply = f"（KP 走神了：{exc}）"

    clean_reply, markers = parse_markers(reply)
    return {**state, "kp_reply": clean_reply, "markers": markers, "phase": "narrate"}


_game_graph = None


def build_game_graph():
    """构建并缓存 KP 主图（v0.3：含战斗与 SAN 节点）。"""
    global _game_graph
    if _game_graph is None:
        graph = StateGraph(GameState)
        graph.add_node("router", _router)
        graph.add_node("combat", _combat_turn)
        graph.add_node("roll", _roll)
        graph.add_node("narrate", _narrate)
        graph.add_node("resolve", _resolve)

        graph.set_entry_point("router")
        graph.add_conditional_edges(
            "router",
            lambda s: s.get("route") or "narrate",
            {"combat": "combat", "roll": "roll", "narrate": "narrate"},
        )
        graph.add_edge("combat", "narrate")
        graph.add_edge("roll", "narrate")
        graph.add_edge("narrate", "resolve")
        graph.add_edge("resolve", END)
        _game_graph = graph.compile()
    return _game_graph
