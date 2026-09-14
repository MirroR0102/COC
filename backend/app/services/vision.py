"""视觉大模型服务：图片内容审核 + 角色卡照片识别。

提供商（按配置与 Key 可用性选择）：
- zhipu    ：智谱 glm-4v-flash（免费档）
- dashscope：通义千问 qwen-vl 系列
- ollama   ：本地视觉模型（如 llava / qwen2.5vl，需要本机 ollama）

未配置任何可用提供商时，`vision_available()` 返回 False，调用方应给出友好提示。
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings

ZHIPU_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"

DEFAULT_MODELS = {
    "zhipu": "glm-4v-flash",
    "dashscope": "qwen-vl-plus",
    "ollama": "llava",
}


def vision_provider() -> str:
    """选用哪个提供商：显式配置优先，其次是任意配了 Key 的在线服务。"""
    s = get_settings()
    p = (s.vision_provider or "none").strip().lower()
    if p == "zhipu" and s.zhipu_api_key:
        return "zhipu"
    if p == "dashscope" and s.dashscope_api_key:
        return "dashscope"
    if p == "ollama":
        return "ollama"
    if s.zhipu_api_key:
        return "zhipu"
    if s.dashscope_api_key:
        return "dashscope"
    return "none"


def vision_available() -> bool:
    return vision_provider() != "none"


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def _mime(ext: str) -> str:
    return {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")


def describe_image(image_path: Path, prompt: str, max_tokens: int = 1500) -> str:
    """把图片 + 提示词发给视觉模型，返回文本回复（不解析）。"""
    provider = vision_provider()
    if provider == "none":
        raise RuntimeError("未配置视觉模型（ZHIPU_API_KEY 或 DASHSCOPE_API_KEY）")

    s = get_settings()
    model = s.vision_model or DEFAULT_MODELS[provider]

    if provider == "ollama":
        url = f"{s.ollama_base_url.rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt, "images": [_b64(image_path)]}],
            "stream": False,
            "options": {"temperature": 0.2},
        }
        resp = httpx.post(url, json=payload, timeout=120)
        resp.raise_for_status()
        return str(resp.json().get("message", {}).get("content", ""))

    url = ZHIPU_URL if provider == "zhipu" else DASHSCOPE_URL
    key = s.zhipu_api_key if provider == "zhipu" else s.dashscope_api_key
    mime = _mime(image_path.suffix.lstrip(".").lower())
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{_b64(image_path)}"},
                    },
                ],
            }
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    resp = httpx.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {key}"},
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    return str(data["choices"][0]["message"]["content"])


def extract_json(text: str) -> dict[str, Any] | None:
    """从模型回复里抠出第一个 JSON 对象（容忍 ```json 围栏和前后废话）。"""
    if not text:
        return None
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.S)
    if fence:
        cleaned = fence.group(1)
    else:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            return None
        cleaned = cleaned[start : end + 1]
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


_MODERATION_PROMPT = """你是游戏平台的图片内容审核员。请判断这张图片是否可以作为「克苏鲁跑团游戏」的角色头像。
允许：人物肖像、怪物、风景、动物、物品、抽象/艺术图案、AI 插画。
拒绝：色情或裸露、暴力血腥、仇恨/纳粹符号、真人隐私证件照、二维码、纯广告。
只输出一个 JSON 对象，不要任何其他文字：{"ok": true 或 false, "reason": "简要理由"}"""


def moderate_avatar(image_path: Path) -> dict[str, str]:
    """头像内容审核，返回 {status: pass|reject|skipped, reason}。"""
    try:
        reply = describe_image(image_path, _MODERATION_PROMPT, max_tokens=200)
    except Exception as exc:  # 服务不可用不阻塞上传
        return {"status": "skipped", "reason": f"审核服务调用失败：{exc}"}
    data = extract_json(reply)
    if data is None or "ok" not in data:
        return {"status": "skipped", "reason": "审核结果无法解析"}
    if bool(data.get("ok")):
        return {"status": "pass", "reason": ""}
    return {"status": "reject", "reason": str(data.get("reason") or "图片不符合平台要求")}
