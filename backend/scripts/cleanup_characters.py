"""一次性清理：把挂在存档上的角色标成 session，删掉无主副本。

    .venv\\Scripts\\python.exe scripts\\cleanup_characters.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.db import crud  # noqa: E402
from app.db.session import get_session  # noqa: E402

db = get_session()
try:
    user = crud.ensure_demo_user(db)
    stats = crud.reconcile_character_origins(db, user.id)
    library = crud.list_characters(db, user.id)
    print("清理完成：", stats)
    print(f"建卡库现可见 {len(library)} 张：")
    for c in library:
        print(f"  #{c.id}  {c.name} · {c.occupation or '调查员'}  ({c.origin})")
finally:
    db.close()
