"""把本地账号和 JSON 会话导入 MySQL。可重复执行。

默认不在服务启动时运行。COC_MYSQL_ENABLED 未打开时只打印 skip，退出码 0。
连不上库时退出码 1。不打印密码。
"""
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from app.auth.store import users_dir  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db.mysql import import_token_row, import_user_row, mysql_health, save_session, using_mysql  # noqa: E402
from app.sessions.store import sessions_dir  # noqa: E402


def main() -> None:
    settings = get_settings()
    if not settings.coc_mysql_enabled:
        print("skip: COC_MYSQL_ENABLED 未打开，没有导入")
        return
    state, error = mysql_health()
    if not using_mysql():
        raise SystemExit(f"mysql {state}: {error or '未连接'}")
    users = 0
    tokens = 0
    accounts_path = users_dir() / "accounts.json"
    if accounts_path.is_file():
        document = json.loads(accounts_path.read_text(encoding="utf-8"))
        for row in document.get("users") or []:
            if isinstance(row, dict) and row.get("id") and row.get("username"):
                import_user_row(row)
                users += 1
    tokens_path = users_dir() / "tokens.json"
    if tokens_path.is_file():
        document = json.loads(tokens_path.read_text(encoding="utf-8"))
        table = document.get("tokens") if isinstance(document.get("tokens"), dict) else {}
        for token, row in table.items():
            if isinstance(row, dict) and row.get("user_id"):
                import_token_row(str(token), str(row["user_id"]), str(row.get("created_at") or ""))
                tokens += 1
    sessions = 0
    folder = sessions_dir()
    if folder.is_dir():
        for path in folder.glob("*.json"):
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
            if isinstance(document, dict) and document.get("id"):
                save_session(document)
                sessions += 1
    print(f"mysql import ok users={users} tokens={tokens} sessions={sessions}")


if __name__ == "__main__":
    main()
