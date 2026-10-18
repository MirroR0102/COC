"""建卡顾问。默认只回固定句子；llm=true 且有密钥时，模型只能改写文案。

不调用属性掷骰、派生或技能分配。职业和剧本编号只来自已有目录。
"""
from __future__ import annotations

import re

import httpx

from app.config import get_settings
from app.knowledge.search import search_knowledge
from app.rules.occupations import list_occupations
from app.scenarios.loader import list_scenarios

_KINDS = {
    "name",
    "backstory",
    "explain",
    "occupation_tips",
    "occupation_suggest",
    "polish",
    "scenario_suggest",
}
_NAMES = ("陈望舒", "林晚棠", "顾承安", "苏纸年", "沈听澜", "周寂白")
_STATS = ("STR", "CON", "SIZ", "DEX", "APP", "INT", "POW", "EDU")
_SCENARIO_ID = re.compile(r"\b[a-z0-9]+(?:-[a-z0-9]+)+\b")
_SYSTEM = (
    "只产出中文文案或建议。"
    "不要掷骰。不要给出目、伤害或理智损失。"
    "不要声称已修改角色卡数值。不要编造职业 id 或剧本 id。"
    "职业与技能规则以用户提供的 context 和摘录为准。摘录没有的不要补规则。"
    "若 context 不足，说明缺什么，而不是编造属性。"
    "若提到点数，必须写明只是建议，提交仍以规则引擎为准。"
)


def advise_character(payload: dict, *, settings=None) -> dict:
    kind = payload.get("kind")
    if kind not in _KINDS:
        raise ValueError("顾问种类须为起名、背景、解释、点数思路、职业建议、润色或剧本建议")
    context = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    era = str(payload.get("era") or context.get("era") or "").strip()
    draft = _text(payload.get("q")) or _text(context.get("draft_text"))
    refs = _refs(kind)
    suggestion, suggestions = _template(kind, context, era, draft)
    used = False
    note = ""
    if payload.get("llm"):
        rewritten, used, note = _restate(settings or get_settings(), kind, suggestion, context, refs)
        if used and rewritten and _text_is_safe(kind, rewritten):
            suggestion = rewritten
        elif used and rewritten:
            used = False
            note = "模型文字越出文案范围，已改回固定建议。"
        elif not note:
            note = "模型没有返回可用文字，仍使用固定建议。"
    return {
        "kind": kind,
        "suggestion": suggestion,
        "suggestions": suggestions,
        "llm_used": used,
        "llm_note": note,
        "refs": refs,
    }


def _template(kind: str, context: dict, era: str, draft: str) -> tuple[str, list[str]]:
    if kind == "name":
        names = _names(era, _text(context.get("name")))
        where = era or "未写时代"
        return f"顾问未开启模型。{where}可以用这些姓名：{'、'.join(names)}。填入姓名不会改属性。", list(names)
    if kind == "backstory":
        return _backstory(context), []
    if kind == "explain":
        return _explain(context), []
    if kind == "occupation_tips":
        return _tips(context), []
    if kind == "occupation_suggest":
        jobs = _jobs(context)
        if not jobs:
            return "职业目录是空的，不能建议职业。", []
        lines = [f"{job['name']}（{job['id']}）" for job in jobs]
        return "这些职业都在现有目录里。顾问没有按新公式重算点数。建议：" + "；".join(lines) + "。", [job["id"] for job in jobs]
    if kind == "polish":
        if not draft:
            return "还没有可润色的姓名或背景。顾问不会编一份新的角色卡。", []
        return f"固定润色只保留你已经写的文字：{draft}", [draft]
    scenarios = list_scenarios()
    if not scenarios:
        return "剧本目录是空的，不能建议剧本。", []
    picked = scenarios[:2]
    lines = [f"{row['title']}（{row['id']}）" for row in picked]
    return "只能从已有短篇里选：" + "；".join(lines) + "。", [row["id"] for row in picked]


def _backstory(context: dict) -> str:
    age = context.get("age")
    job = _job_name(context)
    bits = ["这是固定背景草稿，不是模型写的。"]
    if isinstance(age, int) and not isinstance(age, bool):
        bits.append(f"人物大约 {age} 岁。")
    if job:
        bits.append(f"职业印象来自已选的{job}。")
    else:
        bits.append("还没有选定职业，草稿里不写职业。")
    bits.append("玩家可以改这段文字。它不会改属性、派生或技能点。")
    return "".join(bits)


def _explain(context: dict) -> str:
    step = _text(context.get("step")) or "attributes"
    if step == "derived":
        derived = context.get("derived") if isinstance(context.get("derived"), dict) else {}
        if not derived:
            return "还没有派生结果。请先用规则接口计算。顾问不会重算生命、魔法或理智。"
        bits = ["下面只复述已经算出的派生，顾问没有重算。"]
        for key, label in (("hp", "生命"), ("mp", "魔法"), ("sanity", "理智"), ("mov", "移动"), ("interest_points", "兴趣点")):
            value = derived.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                bits.append(f"{label}{value}。")
        return "".join(bits)
    if step == "skills":
        return _tips(context)
    stats = context.get("stats") if isinstance(context.get("stats"), dict) else {}
    if not stats:
        return "属性还没掷。力量、体质、体型、敏捷、外貌、智力、意志、教育都由规则接口掷，顾问不掷骰。"
    shown = []
    for key in _STATS:
        value = stats.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            shown.append(f"{key}{value}")
    detail = "、".join(shown) if shown else "页面上还没有可复述的属性数字"
    return f"这些属性来自已经掷出的结果：{detail}。顾问不重掷，也不改这些数字。"


def _tips(context: dict) -> str:
    credit = _credit(context)
    occ_pool = _int_field(context, "occupation_pool")
    interest_pool = _int_field(context, "interest_pool")
    bits = ["这是分配思路，不是已经通过的技能表。提交仍以规则引擎为准。"]
    if credit:
        bits.append(f"信用评级要落在 {credit[0]}–{credit[1]}，先满足这一档。")
    else:
        bits.append("还没选职业，信用评级范围以职业表为准。")
    if occ_pool is None or interest_pool is None:
        bits.append("本职池或兴趣池还没从页面传来，顾问不另算点数。")
    else:
        bits.append(f"页面上的本职池是 {occ_pool}，兴趣池是 {interest_pool}。优先填本职名额，兴趣点补短板。")
    return "".join(bits)


def _jobs(context: dict) -> list[dict]:
    jobs = list_occupations()
    stats = context.get("stats") if isinstance(context.get("stats"), dict) else {}
    scored = []
    for job in jobs:
        formula = str(job.get("formula") or "")
        score = 0
        for key in _STATS:
            if key in formula:
                value = stats.get(key)
                if isinstance(value, int) and not isinstance(value, bool):
                    score += value
        scored.append((score, str(job.get("id") or ""), job))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [job for _, _, job in scored[:3] if job.get("id")]


def _names(era: str, current: str) -> list[str]:
    seed = sum(ord(char) for char in (era or current or "调查员"))
    start = seed % len(_NAMES)
    return [_NAMES[(start + offset) % len(_NAMES)] for offset in range(3)]


def _refs(kind: str) -> list[dict]:
    if kind not in {"explain", "occupation_tips"}:
        return []
    query = "本职技能点 信用评级" if kind == "occupation_tips" else "属性 派生值"
    try:
        found = search_knowledge(query, limit=2, source="all")
    except (OSError, ValueError):
        return []
    refs = []
    for hit in found.get("results") or []:
        if not isinstance(hit, dict):
            continue
        excerpt = _text(hit.get("excerpt"))
        if len(excerpt) > 72:
            excerpt = excerpt[:72]
        refs.append({"heading": _text(hit.get("heading")), "excerpt": excerpt, "path": _text(hit.get("path"))})
        if len(refs) == 2:
            break
    return refs


def _restate(settings, kind: str, suggestion: str, context: dict, refs: list[dict]) -> tuple[str, bool, str]:
    key = str(getattr(settings, "openai_api_key", "") or "").strip()
    if not key:
        return "", False, "未配置密钥，未调用模型。"
    allowed = {
        "scenarios": [row["id"] for row in list_scenarios()],
        "occupations": [row["id"] for row in list_occupations()],
    }
    payload = {
        "model": settings.openai_model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": str(
                    {
                        "kind": kind,
                        "draft": suggestion,
                        "context": _public_context(context),
                        "excerpts": refs,
                        "allowed_ids": allowed,
                    }
                ),
            },
        ],
    }
    try:
        response = httpx.post(
            str(settings.openai_base_url).rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return "", False, "模型请求失败，未采用模型文字。"
    if not text:
        return "", False, "模型没有返回可用文字。"
    return text, True, ""


def _text_is_safe(kind: str, text: str) -> bool:
    if any(phrase in text for phrase in ("已替你加点", "技能分配已通过", "我掷出", "伤害为")):
        return False
    if kind == "scenario_suggest":
        allowed = {row["id"] for row in list_scenarios()}
        for token in _SCENARIO_ID.findall(text):
            if token not in allowed:
                return False
        return True
    if kind == "occupation_suggest":
        allowed = {row["id"] for row in list_occupations()}
        for token in _id_tokens(text):
            if token not in allowed:
                return False
    return True


def _id_tokens(text: str) -> list[str]:
    found = []
    for prefix in ("keeper/", "investigator/"):
        start = 0
        while True:
            at = text.find(prefix, start)
            if at < 0:
                break
            end = at + len(prefix)
            while end < len(text) and text[end] not in " \n，。；、,.)）】":
                end += 1
            found.append(text[at:end])
            start = end
    return found


def _public_context(context: dict) -> dict:
    kept = {}
    for key in ("age", "name", "bio", "stats", "derived", "occupation", "occupation_pool", "interest_pool", "step", "draft_text", "era"):
        if key in context:
            kept[key] = context[key]
    return kept


def _job_name(context: dict) -> str:
    job = context.get("occupation")
    if isinstance(job, dict):
        return _text(job.get("name"))
    return ""


def _credit(context: dict) -> list[int] | None:
    job = context.get("occupation")
    if not isinstance(job, dict):
        return None
    credit = job.get("credit")
    if not isinstance(credit, list) or len(credit) != 2:
        return None
    if any(isinstance(item, bool) or not isinstance(item, int) for item in credit):
        return None
    return [int(credit[0]), int(credit[1])]


def _int_field(context: dict, key: str) -> int | None:
    value = context.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""
