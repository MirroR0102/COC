"""账号门面。默认写本地 JSON。只有 MySQL 开关打开并且连得上时才写库。"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import BACKEND_DIR

_LOCK = threading.Lock()
_NAME = re.compile(r"^[\w\u4e00-\u9fff][\w\u4e00-\u9fff-]{1,31}$")
_ITERATIONS = 120_000


class AuthError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        self.status = status
        self.detail = detail
        super().__init__(detail)


def _mysql_on() -> bool:
    from app.db.mysql import using_mysql

    return using_mysql()


def users_dir() -> Path:
    override = os.environ.get("COC_USERS_DIR", "").strip()
    if override:
        return Path(override)
    return BACKEND_DIR / "data" / "users"


def register_user(username: str, password: str) -> dict:
    if _mysql_on():
        from app.db.mysql import register_account

        try:
            return register_account(username, password)
        except AuthError:
            raise
        except Exception:
            pass
    name = _username(username)
    secret = _password(password)
    with _LOCK:
        accounts = _read("accounts.json")
        users = _users(accounts)
        if any(row.get("username") == name for row in users):
            raise AuthError(400, "这个用户名已经有人用了")
        salt = secrets.token_bytes(16)
        user = {
            "id": uuid.uuid4().hex,
            "username": name,
            "salt": salt.hex(),
            "password_hash": _hash_password(secret, salt),
            "created_at": _now(),
        }
        users.append(user)
        accounts["users"] = users
        _write("accounts.json", accounts)
    return _public(user)


def login_user(username: str, password: str) -> dict:
    if _mysql_on():
        from app.db.mysql import login_account

        try:
            return login_account(username, password)
        except AuthError:
            raise
        except Exception:
            pass
    name = str(username or "").strip()
    secret = str(password or "")
    with _LOCK:
        users = _users(_read("accounts.json"))
        found = next((row for row in users if row.get("username") == name), None)
        if found is None or not _password_matches(secret, found):
            raise AuthError(401, "用户名或密码不正确")
        token = secrets.token_urlsafe(32)
        tokens = _read("tokens.json")
        table = tokens.get("tokens")
        if not isinstance(table, dict):
            table = {}
        table[token] = {"user_id": found["id"], "created_at": _now()}
        tokens["tokens"] = table
        _write("tokens.json", tokens)
    return {"token": token, "user": _public(found)}


def user_from_token(token: str) -> dict | None:
    if _mysql_on():
        from app.db.mysql import user_by_token

        try:
            return user_by_token(token)
        except Exception:
            pass
    text = str(token or "").strip()
    if not text:
        return None
    with _LOCK:
        table = _read("tokens.json").get("tokens")
        if not isinstance(table, dict):
            return None
        row = table.get(text)
        if not isinstance(row, dict):
            return None
        user_id = row.get("user_id")
        found = next((item for item in _users(_read("accounts.json")) if item.get("id") == user_id), None)
        if found is None:
            return None
        return _public(found)


def revoke_token(token: str) -> None:
    if _mysql_on():
        from app.db.mysql import revoke_account_token

        try:
            revoke_account_token(token)
            return
        except AuthError:
            raise
        except Exception:
            pass
    text = str(token or "").strip()
    if not text:
        raise AuthError(401, "需要登录")
    with _LOCK:
        tokens = _read("tokens.json")
        table = tokens.get("tokens")
        if not isinstance(table, dict) or text not in table:
            raise AuthError(401, "登录已失效")
        del table[text]
        tokens["tokens"] = table
        _write("tokens.json", tokens)


def _username(value: object) -> str:
    name = str(value or "").strip()
    if not _NAME.fullmatch(name):
        raise AuthError(400, "用户名需要 2 到 32 个字符，可用中文、字母、数字、下划线或连字符")
    return name


def _password(value: object) -> str:
    secret = str(value or "")
    if len(secret) < 8:
        raise AuthError(400, "密码至少 8 位")
    if len(secret) > 128:
        raise AuthError(400, "密码不能超过 128 位")
    return secret


def _password_matches(secret: str, user: dict) -> bool:
    try:
        salt = bytes.fromhex(str(user.get("salt") or ""))
        expected = str(user.get("password_hash") or "")
    except ValueError:
        return False
    if not salt or not expected:
        return False
    actual = _hash_password(secret, salt)
    return hmac.compare_digest(actual, expected)


def _hash_password(secret: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, _ITERATIONS).hex()


def _public(user: dict) -> dict:
    return {"id": user["id"], "username": user["username"]}


def _users(document: dict) -> list[dict]:
    rows = document.get("users")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _read(name: str) -> dict:
    path = users_dir() / name
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AuthError(500, "用户库无法读取") from exc
    if not isinstance(document, dict):
        raise AuthError(500, "用户库无法读取")
    return document


def _write(name: str, document: dict) -> None:
    folder = users_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
