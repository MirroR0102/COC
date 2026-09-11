"""KP 跑团主图（骨架版）。

图结构（当前）：
    router ──需要检定──▶ roll ──▶ narrate ──▶ END
      └──────不需要检定─────────▶ narrate ──▶ END

计划中的后续节点：combat（战斗轮）、sanity（理智判定）、
save（MySQL 存盘）、recall（独立 RAG 检索节点，目前内嵌在 narrate 中）。
"""
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from app.llm.providers import get_llm, llm_available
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


def _router(state: GameState) -> GameState:
    """路由节点：判断本轮行动是否需要规则检定。"""
    action = (state.get("action") or "").strip()
    return {**state, "needs_roll": bool(action) and _match_skill(action) is not None}


def _roll(state: GameState) -> GameState:
    """检定节点：调用 COC7 规则引擎产出真实骰点（LLM 无权编造）。

    技能值取自角色卡，未列出该技能时用 COC7 基础值。
    """
    action = state.get("action") or ""
    skill = _match_skill(action) or "侦查"
    result = skill_check(_skill_value(state, skill))
    result["skill_name"] = skill
    return {**state, "roll": result, "phase": "roll"}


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

    return {**state, "kp_reply": reply, "phase": "narrate"}


_game_graph = None


def build_game_graph():
    """构建并缓存 KP 主图。"""
    global _game_graph
    if _game_graph is None:
        graph = StateGraph(GameState)
        graph.add_node("router", _router)
        graph.add_node("roll", _roll)
        graph.add_node("narrate", _narrate)

        graph.set_entry_point("router")
        graph.add_conditional_edges(
            "router",
            lambda s: "roll" if s.get("needs_roll") else "narrate",
            {"roll": "roll", "narrate": "narrate"},
        )
        graph.add_edge("roll", "narrate")
        graph.add_edge("narrate", END)
        _game_graph = graph.compile()
    return _game_graph
