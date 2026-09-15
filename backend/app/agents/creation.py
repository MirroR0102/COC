"""调查员创建智能体：问答 / 随机生成 / 按描述生成。

架构约定（与项目一致）：
- LLM 只负责「理解意图 + 组织语言」，**一切数值由规则引擎生成**；
- 规则类问题先经 `app.kb.search_rules` 词法检索，再让模型基于检索结果回答；
- 工具调用只做一次（单步），足够覆盖三类场景，稳定且省 token。
"""
from __future__ import annotations

import json
import random
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.kb import search_rules
from app.llm.providers import get_llm, llm_available
from app.rules import creation as C
from app.rules import rulebook

# ── 随机姓名池（纯本地生成，不消耗模型）──
SURNAMES = ["林", "沈", "陆", "苏", "程", "顾", "谢", "江", "温", "裴", "宋", "许"]
GIVEN_NAMES = ["砚秋", "伯言", "怀瑾", "望舒", "青临", "惟安", "书澜", "照野", "以宁", "叙白"]

_TRAITS = ["沉默寡言", "好奇心旺盛", "过分谨慎", "古道热肠", "玩世不恭", "一丝不苟", "疑心很重", "外冷内热"]

# 风格关键词 → 内置职业名（random_character 的风格提示命中）
_STYLE_OCCUPATION = {
    "侦探": "私家侦探", "记者": "记者", "医生": "医生", "教授": "教授", "学者": "教授",
    "警探": "警探", "警察": "警官", "警官": "警官", "士兵": "士兵", "军人": "士兵",
    "罪犯": "罪犯", "黑帮": "罪犯", "流浪": "流浪者", "工程": "工程师", "图书": "图书管理员",
    "作家": "作家", "小说家": "作家", "神秘": "神秘学家", "考古": "教授", "研究员": "教授",
}

_SKILL_LIST = "、".join(C.SKILL_KEYS)
_OCC_LIST = "、".join(o["name"] for o in C.OCCUPATIONS)


def _rand_name() -> str:
    return f"{random.choice(SURNAMES)}{random.choice(GIVEN_NAMES)}"


TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "draft_character",
            "description": (
                "根据玩家描述生成一份完整角色卡初稿。数值（属性/技能/派生值）由规则引擎生成，"
                "你只需要提供角色概念信息。玩家要求调整已有角色时也调用此工具（合并之前的概念重新生成）。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {"type": "string", "description": "角色的描述（身份、经历、气质等）"},
                    "name": {"type": "string", "description": "角色姓名（可选，没有则引擎随机生成）"},
                    "occupation": {"type": "string", "description": f"职业名，优先从内置职业中选择：{_OCC_LIST}"},
                    "age": {"type": "integer", "description": "年龄（15–89，可选）"},
                    "gender": {"type": "string", "description": "性别（可选）"},
                    "priority_skills": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": f"希望突出的技能（最多 6 个，从技能表中选：{_SKILL_LIST}）",
                    },
                    "personality": {"type": "string", "description": "性格/背景要点（可选，会写入背景故事）"},
                },
                "required": ["description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "random_character",
            "description": "完全随机生成一名调查员（玩家说“随机来一个”“帮我随机”时使用）",
            "parameters": {
                "type": "object",
                "properties": {
                    "style": {"type": "string", "description": "风格提示（可选，如：硬汉、学者、怪人、记者）"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_rules",
            "description": "查询跑团规则原文摘要（建卡、属性、年龄、检定、幸运、职业等问题先查再答）",
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string", "description": "要查询的规则问题"}},
                "required": ["question"],
            },
        },
    },
]


def _content_str(msg: Any) -> str:
    content = getattr(msg, "content", "")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):  # 部分提供商会返回分块内容
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        ).strip()
    return str(content or "").strip()


def _slim_draft(draft: dict[str, Any] | None) -> dict[str, Any]:
    """给模型看的精简草稿（避免把 54 项技能全塞进上下文）。"""
    if not draft:
        return {}
    skills = draft.get("skills") or {}
    top = sorted(skills.items(), key=lambda kv: kv[1], reverse=True)[:8]
    derived = draft.get("derived") or {}
    return {
        "name": draft.get("name"),
        "occupation": draft.get("occupation"),
        "age": draft.get("age"),
        "gender": draft.get("gender"),
        "attrs": draft.get("attrs"),
        "突出技能": dict(top),
        "HP": derived.get("hp"),
        "SAN": derived.get("san"),
        "MP": derived.get("mp"),
    }


def _system_prompt(draft: dict[str, Any] | None) -> str:
    draft_json = json.dumps(_slim_draft(draft), ensure_ascii=False) if draft else "（尚未创建）"
    rules_snip = rulebook.for_creation()
    rules_block = (
        f"\n规则书摘录（必须遵守；无内容时以引擎口径为准）：\n{rules_snip}\n"
        if rules_snip
        else "\n（规则书知识库尚未导入完整官方条文；数值一律以规则引擎为准。）\n"
    )
    return f"""你是《克苏鲁的呼唤 7e》跑团网站的「调查员创建助手」，帮助玩家完成角色卡。

你的职责：
1. 回答建卡与规则问题——先调用 lookup_rules 检索规则依据，再依据检索结果回答；
2. 玩家描述了一个角色（或要求修改现有角色）→ 调用 draft_character；
3. 玩家说“随机” → 调用 random_character；
4. 其他情况自然对话（介绍规则、给灵感、解释加点思路）。

铁律：
- 你**绝不**凭空给出属性数值、技能点或骰子结果——所有数字由规则引擎生成；
- {rulebook.prompt_contract()}
- 回答使用简体中文，冷静、友好、专业，一般 2–4 句，不要长篇大论；
- 生成成功后，用两三句话介绍这份初稿，并提示哪些地方可以调整（属性/技能/背景/头像）。
{rules_block}
当前角色草稿（可能为空）：
{draft_json}"""


def _concept_from_args(args: dict[str, Any]) -> dict[str, Any]:
    desc = str(args.get("description") or "").strip()
    personality = str(args.get("personality") or "").strip()
    age = args.get("age")
    background: dict[str, str] = {}
    if desc:
        background["个人描述"] = desc
    if personality:
        background["特质"] = personality
    return {
        "name": str(args.get("name") or "").strip() or _rand_name(),
        "occupation": str(args.get("occupation") or "").strip() or None,
        "age": int(age) if isinstance(age, (int, float)) and age else None,
        "gender": str(args.get("gender") or "").strip(),
        "priority_skills": [s for s in (args.get("priority_skills") or []) if isinstance(s, str)][:6],
        "description": desc,
        "background": background,
        "method": "random",
    }


def _random_concept(style: str = "") -> dict[str, Any]:
    # 风格关键词 → 内置职业（让「硬汉侦探」这类要求命中正确职业）
    occ = None
    for kw, occ_name in _STYLE_OCCUPATION.items():
        if kw in style:
            occ = C.find_occupation(occ_name)
            break
    if occ is None:
        occ = random.choice(C.OCCUPATIONS)
    trait = random.choice(_TRAITS)
    desc = f"一位{trait}的调查员。" + (f"风格：{style}。" if style else "")
    return {
        "name": _rand_name(),
        "occupation": occ["name"],
        "age": random.randint(22, 58),
        "gender": random.choice(["男", "女"]),
        "priority_skills": random.choices(occ["skills"], k=min(3, len(occ["skills"]))),
        "description": desc,
        "background": {"个人描述": desc, "特质": trait},
        "method": random.choice(["random", "quick", "roll"]),
    }


async def creation_chat(
    messages: list[dict[str, str]], draft: dict[str, Any] | None = None
) -> dict[str, Any]:
    """对话主入口。返回 {reply, draft?, logs?, tool?}。"""
    if not llm_available():
        return {
            "reply": "（智能体尚未就绪：请在 backend/.env 配置大模型 API Key）",
            "draft": None,
        }

    history: list[Any] = []
    for m in messages[-12:]:
        role, content = m.get("role"), str(m.get("content") or "").strip()
        if not content:
            continue
        history.append(HumanMessage(content=content) if role == "user" else AIMessage(content=content))
    if not history:
        return {"reply": "你好，我是调查员创建助手。描述你想要的角色，或直接说“随机来一个”。", "draft": None}

    base = [SystemMessage(content=_system_prompt(draft)), *history]
    llm = get_llm(temperature=0.6)

    try:
        first = await llm.bind_tools(TOOLS).ainvoke(base)
    except Exception:
        # 少数模型/网关不支持工具调用时退化为普通对话
        try:
            plain = await llm.ainvoke(base)
            return {"reply": _content_str(plain) or "（模型没有返回内容）", "draft": None}
        except Exception as exc:
            return {"reply": f"（智能体暂时不可用：{type(exc).__name__}）", "draft": None}

    calls = getattr(first, "tool_calls", None) or []
    if not calls:
        return {"reply": _content_str(first) or "（模型没有返回内容）", "draft": None}

    call = calls[0]
    name = call.get("name")
    args = call.get("args") or {}
    call_id = call.get("id") or "call_0"

    # ① 规则查询：检索 → 交还模型组织回答
    if name == "lookup_rules":
        question = str(args.get("question") or "").strip()
        # 优先走规则书接入层（官方 PDF 导入后自动命中更全）
        context = rulebook.for_creation(question) or rulebook.format_hits(
            rulebook.lookup(question, top_k=4, min_score=2.0)
        )
        if not context:
            hits = search_rules(question, top_k=4)
            context = (
                "\n\n".join(f"【{h['section']}】\n{h['text']}" for h in hits)
                if hits
                else "（规则库中没有检索到相关内容，请基于常识谨慎回答并注明不确定）"
            )
        try:
            followup = await llm.ainvoke(
                [*base, first, ToolMessage(content=context, tool_call_id=call_id)]
            )
            reply = _content_str(followup)
        except Exception as exc:
            reply = f"（规则检索完成但模型调用失败：{type(exc).__name__}）"
        return {"reply": reply or "（未检索到相关规则）", "draft": None, "tool": name}

    # ② 角色生成：概念 → 规则引擎 → 初稿
    concept = _random_concept(str(args.get("style") or "")) if name == "random_character" else _concept_from_args(args)
    result = C.build_from_concept(concept)
    char = result["character"]

    tool_payload = json.dumps(
        {
            "ok": True,
            "character": _slim_draft(char),
            "提示": "数值均由规则引擎生成；请向玩家简短介绍，并提示可修改处。",
        },
        ensure_ascii=False,
    )
    try:
        followup = await llm.ainvoke(
            [*base, first, ToolMessage(content=tool_payload, tool_call_id=call_id)]
        )
        reply = _content_str(followup)
    except Exception:
        reply = ""
    if not reply:
        reply = f"已为你们准备好《{char['name']}》的初稿（{char['occupation']}，{char['age']} 岁），可以在右侧预览并微调。"

    return {
        "reply": reply,
        "draft": char,
        "logs": result["logs"],
        "tool": name,
    }
