"""头像文件管理：校验、落盘、删除、公开 URL。

文件存放在 backend/uploads/avatars/ 下（.gitignore 已排除），数据库只存相对路径。
"""
from __future__ import annotations

import uuid
from pathlib import Path

from app.config import get_settings

AVATAR_SUBDIR = "avatars"


def avatar_dir() -> Path:
    d = get_settings().uploads_path / AVATAR_SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def sniff_ext(data: bytes) -> str | None:
    """按魔术字节识别图片类型，只接受 png / jpg / webp。"""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def check_size(data: bytes) -> None:
    limit = int(get_settings().avatar_max_mb * 1024 * 1024)
    if len(data) > limit:
        raise ValueError(f"图片超过大小限制（{get_settings().avatar_max_mb} MB）")
    if len(data) == 0:
        raise ValueError("空文件")


def save_avatar(data: bytes, ext: str) -> str:
    """保存头像，返回相对路径（如 avatars/xxxx.png）。"""
    rel = f"{AVATAR_SUBDIR}/{uuid.uuid4().hex}.{ext}"
    path = get_settings().uploads_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return rel


def delete_avatar(rel: str) -> None:
    if not rel:
        return
    path = (get_settings().uploads_path / rel).resolve()
    uploads_root = get_settings().uploads_path.resolve()
    # 防止路径穿越
    if uploads_root in path.parents and path.is_file():
        path.unlink(missing_ok=True)


def avatar_public_url(rel: str) -> str:
    return f"/uploads/{rel}" if rel else ""
