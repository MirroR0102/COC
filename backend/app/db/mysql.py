"""可选 MySQL。开关关闭或连不上时，调用方退回文件。密码不写进错误文本。

本机 coc_trpg.users 已是另一套账号表（整数 id，没有密码列）。
本项目的账号只写入 coc_users，不改那张表，也不动同库里的角色和旧会话。
"""
from __future__ import annotations

import json
from typing import Any

from app.config import get_settings

_LOCK_STATE = {"state": "unwired", "error": ""}


def reset_mysql_probe() -> None:
    _LOCK_STATE["state"] = "unwired"
    _LOCK_STATE["error"] = ""


def mysql_health() -> tuple[str, str]:
    state, error = _probe()
    return state, error


def using_mysql() -> bool:
    state, _error = _probe()
    return state == "ok"


def auth_backend_name() -> str:
    return "mysql" if using_mysql() else "file"


def register_account(username: str, password: str) -> dict:
    from app.auth.store import AuthError, _hash_password, _password, _public, _username
    import secrets

    name = _username(username)
    secret = _password(password)
    salt = secrets.token_bytes(16)
    user_id = __import__("uuid").uuid4().hex
    created = _now()
    digest = _hash_password(secret, salt)
    try:
        with _cursor() as cur:
            cur.execute(
                """
                INSERT INTO coc_users (id, username, salt, password_hash, created_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, name, salt.hex(), digest, created),
            )
    except AuthError:
        raise
    except Exception as exc:
        if _is_duplicate(exc):
            raise AuthError(400, "这个用户名已经有人用了") from exc
        _remember_failure(exc)
        raise
    return _public({"id": user_id, "username": name})


def login_account(username: str, password: str) -> dict:
    import secrets

    from app.auth.store import AuthError, _password_matches, _public

    name = str(username or "").strip()
    secret = str(password or "")
    try:
        with _cursor() as cur:
            cur.execute(
                "SELECT id, username, salt, password_hash FROM coc_users WHERE username = %s",
                (name,),
            )
            found = cur.fetchone()
        if found is None or not _password_matches(secret, found):
            raise AuthError(401, "用户名或密码不正确")
        token = secrets.token_urlsafe(32)
        with _cursor() as cur:
            cur.execute(
                "INSERT INTO tokens (token, user_id, created_at) VALUES (%s, %s, %s)",
                (token, found["id"], _now()),
            )
    except AuthError:
        raise
    except Exception as exc:
        _remember_failure(exc)
        raise
    return {"token": token, "user": _public(found)}


def user_by_token(token: str) -> dict | None:
    from app.auth.store import _public

    text = str(token or "").strip()
    if not text:
        return None
    try:
        with _cursor() as cur:
            cur.execute(
                """
                SELECT coc_users.id, coc_users.username
                FROM tokens
                JOIN coc_users ON coc_users.id = tokens.user_id
                WHERE tokens.token = %s
                """,
                (text,),
            )
            found = cur.fetchone()
    except Exception as exc:
        _remember_failure(exc)
        raise
    if found is None:
        return None
    return _public(found)


def revoke_account_token(token: str) -> None:
    from app.auth.store import AuthError

    text = str(token or "").strip()
    if not text:
        raise AuthError(401, "需要登录")
    try:
        with _cursor() as cur:
            cur.execute("DELETE FROM tokens WHERE token = %s", (text,))
            removed = cur.rowcount
    except Exception as exc:
        _remember_failure(exc)
        raise
    if not removed:
        raise AuthError(401, "登录已失效")


def save_session(document: dict) -> None:
    owner = document.get("owner_id")
    if not isinstance(owner, str) or not owner.strip():
        owner = None
    payload = json.dumps(document, ensure_ascii=False)
    try:
        with _cursor() as cur:
            cur.execute(
                """
                INSERT INTO sessions (id, owner_id, name, updated_at, payload)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    owner_id = VALUES(owner_id),
                    name = VALUES(name),
                    updated_at = VALUES(updated_at),
                    payload = VALUES(payload)
                """,
                (
                    document["id"],
                    owner,
                    str(document.get("name") or "")[:80],
                    str(document.get("updated_at") or ""),
                    payload,
                ),
            )
    except Exception as exc:
        _remember_failure(exc)
        raise


def load_session(session_id: str) -> dict | None:
    try:
        with _cursor() as cur:
            cur.execute("SELECT payload FROM sessions WHERE id = %s", (session_id,))
            row = cur.fetchone()
    except Exception as exc:
        _remember_failure(exc)
        raise
    if row is None:
        return None
    return _payload(row["payload"])


def load_all_sessions() -> list[dict]:
    try:
        with _cursor() as cur:
            cur.execute("SELECT payload FROM sessions")
            rows = cur.fetchall()
    except Exception as exc:
        _remember_failure(exc)
        raise
    documents = []
    for row in rows:
        document = _payload(row["payload"])
        if document and document.get("id"):
            documents.append(document)
    return documents


def delete_session_row(session_id: str) -> bool:
    try:
        with _cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE id = %s", (session_id,))
            return bool(cur.rowcount)
    except Exception as exc:
        _remember_failure(exc)
        raise


def import_user_row(user: dict) -> None:
    with _cursor() as cur:
        cur.execute(
            """
            INSERT INTO coc_users (id, username, salt, password_hash, created_at)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                username = VALUES(username),
                salt = VALUES(salt),
                password_hash = VALUES(password_hash)
            """,
            (
                user["id"],
                user["username"],
                user["salt"],
                user["password_hash"],
                user.get("created_at") or "",
            ),
        )


def import_token_row(token: str, user_id: str, created_at: str) -> None:
    with _cursor() as cur:
        cur.execute(
            """
            INSERT INTO tokens (token, user_id, created_at)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE user_id = VALUES(user_id)
            """,
            (token, user_id, created_at),
        )


def _probe() -> tuple[str, str]:
    settings = get_settings()
    if not settings.coc_mysql_enabled:
        return "unwired", ""
    if _LOCK_STATE["state"] in {"ok", "error"}:
        return str(_LOCK_STATE["state"]), str(_LOCK_STATE["error"])
    try:
        import pymysql  # noqa: F401
    except ImportError:
        _LOCK_STATE["state"] = "error"
        _LOCK_STATE["error"] = "未安装 PyMySQL，已退回文件"
        return "error", _LOCK_STATE["error"]
    try:
        connection = _connect()
        try:
            _ensure_schema(connection)
        finally:
            connection.close()
    except Exception as exc:
        message = _safe_error(exc)
        _LOCK_STATE["state"] = "error"
        _LOCK_STATE["error"] = message
        return "error", message
    _LOCK_STATE["state"] = "ok"
    _LOCK_STATE["error"] = ""
    return "ok", ""


def _remember_failure(exc: Exception) -> None:
    _LOCK_STATE["state"] = "error"
    _LOCK_STATE["error"] = _safe_error(exc)


def _connect():
    import pymysql

    settings = get_settings()
    return pymysql.connect(
        host=settings.mysql_host,
        port=int(settings.mysql_port),
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_db,
        charset="utf8mb4",
        connect_timeout=2,
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )


def _ensure_schema(connection) -> None:
    statements = (
        """
        CREATE TABLE IF NOT EXISTS coc_users (
            id CHAR(32) NOT NULL PRIMARY KEY,
            username VARCHAR(32) NOT NULL,
            salt VARCHAR(64) NOT NULL,
            password_hash VARCHAR(128) NOT NULL,
            created_at VARCHAR(40) NOT NULL,
            UNIQUE KEY coc_users_username (username)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
        """
        CREATE TABLE IF NOT EXISTS tokens (
            token VARCHAR(128) NOT NULL PRIMARY KEY,
            user_id CHAR(32) NOT NULL,
            created_at VARCHAR(40) NOT NULL,
            KEY tokens_user (user_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id CHAR(32) NOT NULL PRIMARY KEY,
            owner_id CHAR(32) NULL,
            name VARCHAR(80) NOT NULL,
            updated_at VARCHAR(40) NOT NULL,
            payload JSON NOT NULL,
            KEY sessions_owner (owner_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    )
    with connection.cursor() as cur:
        for statement in statements:
            cur.execute(statement)


class _Cursor:
    def __enter__(self):
        self.connection = _connect()
        self.cursor = self.connection.cursor()
        return self.cursor

    def __exit__(self, exc_type, exc, tb):
        self.cursor.close()
        self.connection.close()
        return False


def _cursor():
    return _Cursor()


def _payload(value: Any) -> dict | None:
    if isinstance(value, dict):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if not isinstance(value, str) or not value:
        return None
    try:
        document = json.loads(value)
    except json.JSONDecodeError:
        return None
    return document if isinstance(document, dict) else None


def _is_duplicate(exc: Exception) -> bool:
    name = type(exc).__name__
    return "Integrity" in name or getattr(exc, "args", (None,))[0] == 1062


def _safe_error(exc: Exception) -> str:
    text = str(exc).strip() or type(exc).__name__
    password = get_settings().mysql_password
    if password:
        text = text.replace(password, "***")
    return text[:180]


def _now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()
