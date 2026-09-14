"""建卡接口：规则元数据、属性生成、年龄调整、智能体、照片识别、头像。

设计约定：
- 一切随机数由服务端规则引擎生成（前端不掷骰）；
- 视觉/生图是可选服务，未配置 Key 时返回明确的「未配置」状态而非报错。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.agents.creation import creation_chat
from app.config import get_settings
from app.kb import search_rules
from app.rules import creation as C
from app.services import avatars, imagegen, vision

router = APIRouter(prefix="/creation", tags=["creation"])


# ── 请求模型 ──
class GenerateRequest(BaseModel):
    method: str = "random"  # roll | points | quick | random
    age: int = 30


class AgeAdjustRequest(BaseModel):
    attrs: dict[str, Any] = Field(default_factory=dict)
    age: int = 30
    deduct_split: dict[str, int] | None = None


class RollOneRequest(BaseModel):
    attr: str


class DeriveRequest(BaseModel):
    attrs: dict[str, Any] = Field(default_factory=dict)
    age: int = 30


class AllocateRequest(BaseModel):
    attrs: dict[str, Any] = Field(default_factory=dict)
    occupation: str | dict[str, Any] | None = None
    priorities: list[str] = Field(default_factory=list)
    cap: int = 99


class AgentMessage(BaseModel):
    role: str
    content: str


class AgentRequest(BaseModel):
    messages: list[AgentMessage] = Field(default_factory=list)
    draft: dict[str, Any] | None = None


class AvatarGenRequest(BaseModel):
    prompt: str


# ── 元数据 ──
@router.get("/meta")
def meta() -> dict:
    """建卡页所需的全部静态数据（技能基础值表、职业模板、年龄表说明等）。"""
    return {
        **C.creation_meta(),
        "services": {
            "vision_ready": vision.vision_available(),
            "vision_provider": vision.vision_provider(),
            "imagegen": imagegen.imagegen_status(),
            "avatar_max_mb": get_settings().avatar_max_mb,
        },
    }


# ── 属性生成 ──
@router.post("/generate")
def generate(req: GenerateRequest) -> dict:
    """按指定方式生成八项属性与幸运（不含年龄调整，调整走 /age-adjust）。"""
    method = req.method if req.method in ("roll", "points", "quick", "random") else "random"
    gen = C.generate_attributes(method, req.age)
    attrs = {**gen["attrs"], C.LUCK: gen["luck"]}
    return {
        "attrs": attrs,
        "logs": gen["logs"],
        "method": method,
        "spec": C.age_spec(req.age),
    }


@router.post("/age-adjust")
def age_adjust(req: AgeAdjustRequest) -> dict:
    """应用年龄调整（自动减值分配 + 教育成长检定 + 幸运重掷）。"""
    attrs: dict[str, int] = {}
    for k, v in req.attrs.items():
        try:
            attrs[k] = int(v)
        except (TypeError, ValueError):
            continue
    for k in C.ATTR_ORDER:
        attrs.setdefault(k, 50)
    attrs.setdefault(C.LUCK, 50)

    result = C.apply_age_adjustments(attrs, req.age, req.deduct_split)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return {
        "attrs": result["attrs"],
        "logs": result["logs"],
        "spec": result["spec"],
        "derived": C.derive(result["attrs"], req.age),
    }


@router.post("/roll-one")
def roll_one(req: RollOneRequest) -> dict:
    """单属性重掷（掷骰模式下的「重掷」按钮）。"""
    if req.attr not in C.ATTR_FORMULA:
        raise HTTPException(status_code=400, detail=f"未知属性：{req.attr}")
    value, log = C.roll_attr_value(req.attr)
    return {"attr": req.attr, "value": value, "log": log}


@router.post("/derive")
def derive(req: DeriveRequest) -> dict:
    """由属性 + 年龄推导派生值（HP/MP/SAN/MOV/DB/Build/半值）。"""
    attrs: dict[str, int] = {}
    for key, raw in req.attrs.items():
        try:
            attrs[key] = int(raw)
        except (TypeError, ValueError):
            continue
    return {"derived": C.derive(attrs, req.age)}


@router.post("/allocate-skills")
def allocate_skills(req: AllocateRequest) -> dict:
    """按职业公式自动分配职业技能点与兴趣点（前端「自动分配」按钮）。"""
    attrs: dict[str, int] = {}
    for key, raw in req.attrs.items():
        try:
            attrs[key] = int(raw)
        except (TypeError, ValueError):
            continue
    occ = req.occupation if isinstance(req.occupation, dict) else C.find_occupation(req.occupation)
    priorities = [s for s in req.priorities if isinstance(s, str)]
    result = C.allocate_skill_points(
        attrs, occ, priorities=priorities, cap=max(1, min(C.SKILL_MAX, req.cap))
    )
    return result


# ── 规则检索 ──
@router.get("/rules/search")
def rules_search(q: str, top_k: int = 4) -> dict:
    """直接检索自写规则摘要（供调试与前端「规则速查」使用）。"""
    return {"items": search_rules(q, top_k)}


# ── 创建智能体 ──
@router.post("/agent")
async def agent(req: AgentRequest) -> dict:
    """调查员创建助手：问答 / 随机生成 / 按描述生成（数值由规则引擎产出）。"""
    try:
        return await creation_chat([m.model_dump() for m in req.messages], req.draft)
    except Exception as exc:  # 智能体故障不阻塞页面，返回可读提示
        return {"reply": f"（智能体暂时不可用：{type(exc).__name__}）", "draft": None}


# ── 头像 ──
@router.post("/avatar")
async def upload_avatar(file: UploadFile = File(...)) -> dict:
    """上传头像：格式/大小校验 → 保存 → 视觉模型内容审核（可选服务）。"""
    data = await file.read()
    try:
        avatars.check_size(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    ext = avatars.sniff_ext(data)
    if ext is None:
        raise HTTPException(status_code=400, detail="只支持 PNG / JPG / WebP 图片")

    rel = avatars.save_avatar(data, ext)
    moderation = {"status": "skipped", "reason": "未配置视觉审核模型"}
    if vision.vision_available():
        moderation = vision.moderate_avatar(get_settings().uploads_path / rel)
        if moderation.get("status") == "reject":
            avatars.delete_avatar(rel)
            raise HTTPException(status_code=400, detail=f"图片未通过审核：{moderation.get('reason')}")
    return {
        "avatar": rel,
        "url": avatars.avatar_public_url(rel),
        "moderation": moderation,
    }


@router.post("/avatar/generate")
def generate_avatar(req: AvatarGenRequest) -> dict:
    """AI 生成头像（智谱 CogView / 通义万相；未配置 Key 时返回 not_configured）。"""
    prompt = (req.prompt or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="请先描述想要的形象")
    status = imagegen.imagegen_status()
    if not status["available"]:
        return {
            "status": "not_configured",
            "provider": status["provider"],
            "message": (
                "尚未配置 AI 生图服务：在 backend/.env 配置 ZHIPU_API_KEY（智谱 CogView-3-Flash，免费档）"
                "或 DASHSCOPE_API_KEY（通义万相）后即可启用。"
            ),
        }
    try:
        data, ext = imagegen.generate_image(prompt)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"生图失败：{exc}")

    rel = avatars.save_avatar(data, ext)
    moderation = {"status": "skipped", "reason": ""}
    if vision.vision_available():
        moderation = vision.moderate_avatar(get_settings().uploads_path / rel)
        if moderation.get("status") == "reject":
            avatars.delete_avatar(rel)
            raise HTTPException(status_code=400, detail=f"生成结果未通过审核：{moderation.get('reason')}")
    return {
        "status": "ok",
        "avatar": rel,
        "url": avatars.avatar_public_url(rel),
        "provider": status["provider"],
        "moderation": moderation,
    }


# ── 照片读卡 ──
PARSE_PROMPT = f"""你是一个 OCR + 信息提取助手。这张图片可能是一张手写或打印的《克苏鲁的呼唤 7e》角色卡。
请提取其中的信息，输出**严格的 JSON**（不要输出任何解释文字、不要用代码围栏）：
{{
  "name": "姓名", "occupation": "职业", "age": 32, "gender": "男/女", "player": "玩家名",
  "attrs": {{"力量": 50, "体质": 50, "体型": 50, "敏捷": 50, "外貌": 50, "智力": 50, "意志": 50, "教育": 50, "幸运": 50}},
  "skills": {{"侦查": 50, "聆听": 40}},
  "background": {{"个人描述": "…", "思想与信念": "…", "重要之人": "…", "意义非凡之地": "…", "宝贵之物": "…", "特质": "…", "伤口与疤痕": "…", "恐惧症与狂躁症": "…", "神话典籍": "…"}}
}}
要求：
- 只填写图片中真实出现的数值；无法辨认的属性填 null，技能直接省略；
- 属性是 0–99 的整数；技能只可能是 0–99 的整数；
- 技能名尽量使用标准名称（节选：{"、".join(C.SKILL_KEYS[:20])} 等 54 项）；
- 若图片明显不是角色卡，输出 {{"error": "不是角色卡图片"}}。"""


def _normalize_photo_draft(parsed: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """把视觉模型输出规整为角色卡初稿（越界修正、缺省补 50 并给提示）。"""
    warnings: list[str] = []

    attrs: dict[str, int] = {}
    src_attrs = parsed.get("attrs") or {}
    for key in C.ATTR_ORDER + [C.LUCK]:
        raw = src_attrs.get(key)
        try:
            value = int(raw) if raw is not None else None
        except (TypeError, ValueError):
            value = None
        if value is None:
            attrs[key] = 50
            warnings.append(f"未识别到「{key}」，已暂填 50，请核对")
        elif not (1 <= value <= 99):
            attrs[key] = max(1, min(99, value))
            warnings.append(f"「{key}」识别值 {value} 超出 1–99，已修正为 {attrs[key]}")
        else:
            attrs[key] = value

    skills = C.fresh_skills(attrs)
    for name, raw in (parsed.get("skills") or {}).items():
        if name not in C.SKILL_BASES:
            continue
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        skills[name] = max(0, min(C.SKILL_MAX, value))

    try:
        age = int(parsed.get("age") or 0)
        if not (15 <= age <= 89):
            age = 30
            warnings.append("年龄缺失或超出 15–89，已暂填 30")
    except (TypeError, ValueError):
        age = 30
        warnings.append("年龄无法解析，已暂填 30")

    background = {
        field: str((parsed.get("background") or {}).get(field) or "")
        for field in C.BACKGROUND_FIELDS
    }

    draft = {
        "name": str(parsed.get("name") or "无名调查员"),
        "occupation": str(parsed.get("occupation") or ""),
        "age": age,
        "gender": str(parsed.get("gender") or ""),
        "player": str(parsed.get("player") or ""),
        "attrs": attrs,
        "skills": skills,
        "background": background,
        "origin": "photo",
    }
    return draft, warnings


@router.post("/parse-photo")
async def parse_photo(file: UploadFile = File(...)) -> dict:
    """上传角色卡照片 → 视觉模型直读 → 结构化初稿（需配置视觉模型）。"""
    if not vision.vision_available():
        return {
            "status": "not_configured",
            "message": (
                "尚未配置视觉模型：在 backend/.env 配置 ZHIPU_API_KEY（智谱 glm-4v-flash，免费档）"
                "或 DASHSCOPE_API_KEY（通义 qwen-vl），或使用本地 ollama 视觉模型后即可启用。"
            ),
        }

    data = await file.read()
    try:
        avatars.check_size(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    ext = avatars.sniff_ext(data) or "png"
    rel = avatars.save_avatar(data, ext)
    path = get_settings().uploads_path / rel

    try:
        reply = vision.describe_image(path, PARSE_PROMPT, max_tokens=2000)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"视觉模型调用失败：{exc}")
    finally:
        avatars.delete_avatar(rel)  # 识别完即删，不保留用户照片

    parsed = vision.extract_json(reply)
    if parsed is None:
        return {"status": "parse_failed", "message": "未能从图片中解析出角色卡数据", "raw_text": reply[:1200]}
    if parsed.get("error"):
        return {"status": "not_a_sheet", "message": str(parsed["error"])}

    draft, warnings = _normalize_photo_draft(parsed)
    return {"status": "ok", "draft": draft, "warnings": warnings}
