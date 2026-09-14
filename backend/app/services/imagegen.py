"""AI 生图服务（接口占位 + 双提供商实现）。

- zhipu    ：智谱 CogView-3-Flash（免费档，同步接口）
- dashscope：通义万相（异步任务 + 轮询）

未配置 Key 时 `imagegen_status()["available"]` 为 False，API 返回"未配置"提示，
前端先展示流程，后续在 .env 里配好 Key 即可直接启用。
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings

ZHIPU_IMAGE_URL = "https://open.bigmodel.cn/api/paas/v4/images/generations"
DASHSCOPE_SUBMIT_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
DASHSCOPE_TASK_URL = "https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}"

DEFAULT_IMAGE_MODELS = {
    "zhipu": "cogview-3-flash",
    "dashscope": "wanx2.1-t2i-turbo",
}


def _provider() -> str:
    s = get_settings()
    p = (s.image_provider or "none").strip().lower()
    if p == "zhipu" and s.zhipu_api_key:
        return "zhipu"
    if p == "dashscope" and s.dashscope_api_key:
        return "dashscope"
    if s.zhipu_api_key:
        return "zhipu"
    if s.dashscope_api_key:
        return "dashscope"
    return "none"


def imagegen_status() -> dict[str, Any]:
    provider = _provider()
    return {
        "available": provider != "none",
        "provider": provider,
        "model": (get_settings().image_model or DEFAULT_IMAGE_MODELS.get(provider, "")),
    }


def generate_image(prompt: str) -> tuple[bytes, str]:
    """生成图片，返回 (bytes, ext)。调用方负责保存与展示。"""
    provider = _provider()
    if provider == "none":
        raise RuntimeError(
            "尚未配置 AI 生图服务：请在 backend/.env 配置 ZHIPU_API_KEY（智谱）或 DASHSCOPE_API_KEY（通义）"
        )
    if provider == "zhipu":
        return _generate_zhipu(prompt)
    return _generate_dashscope(prompt)


def _download(url: str) -> bytes:
    resp = httpx.get(url, timeout=120, follow_redirects=True)
    resp.raise_for_status()
    return resp.content


def _generate_zhipu(prompt: str) -> tuple[bytes, str]:
    s = get_settings()
    model = s.image_model or DEFAULT_IMAGE_MODELS["zhipu"]
    resp = httpx.post(
        ZHIPU_IMAGE_URL,
        json={"model": model, "prompt": prompt, "size": "1024x1024"},
        headers={"Authorization": f"Bearer {s.zhipu_api_key}"},
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    url = data["data"][0]["url"]
    return _download(url), "png"


def _generate_dashscope(prompt: str) -> tuple[bytes, str]:
    """通义万相：提交异步任务并轮询结果（最多等 90 秒）。"""
    s = get_settings()
    model = s.image_model or DEFAULT_IMAGE_MODELS["dashscope"]
    headers = {
        "Authorization": f"Bearer {s.dashscope_api_key}",
        "X-DashScope-Async": "enable",
    }
    resp = httpx.post(
        DASHSCOPE_SUBMIT_URL,
        json={
            "model": model,
            "input": {"prompt": prompt},
            "parameters": {"size": "1024*1024", "n": 1},
        },
        headers=headers,
        timeout=60,
    )
    resp.raise_for_status()
    task_id = resp.json()["output"]["task_id"]

    deadline = time.time() + 90
    while time.time() < deadline:
        time.sleep(2)
        poll = httpx.get(
            DASHSCOPE_TASK_URL.format(task_id=task_id),
            headers={"Authorization": f"Bearer {s.dashscope_api_key}"},
            timeout=30,
        )
        poll.raise_for_status()
        out = poll.json().get("output", {})
        status = out.get("task_status")
        if status == "SUCCEEDED":
            url = out["results"][0]["url"]
            return _download(url), "png"
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            raise RuntimeError(f"通义万相任务失败：{out.get('message') or status}")
    raise RuntimeError("通义万相任务超时（90 秒）")
