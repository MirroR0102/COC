"""给已存在的数据库补列/补表（幂等，可重复执行）。

    .venv\\Scripts\\python.exe scripts\\upgrade_db.py

SQLAlchemy 的 create_all 只建新表、不会给已存在的表加字段；本脚本检查
information_schema 后按需 ALTER。新增字段不影响旧数据（都有默认值）。
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from sqlalchemy import inspect, text  # noqa: E402

import app.models  # noqa: E402,F401  确保模型注册
from app.db.session import Base, get_engine  # noqa: E402

# characters 表：建卡页全量字段（列名, DDL）
CHARACTER_COLUMNS: list[tuple[str, str]] = [
    ("player_name", "VARCHAR(64) NOT NULL DEFAULT ''"),
    ("gender", "VARCHAR(16) NOT NULL DEFAULT ''"),
    ("residence", "VARCHAR(128) NOT NULL DEFAULT ''"),
    ("birthplace", "VARCHAR(128) NOT NULL DEFAULT ''"),
    ("era", "VARCHAR(64) NOT NULL DEFAULT ''"),
    ("education_org", "VARCHAR(128) NOT NULL DEFAULT ''"),
    ("notes", "VARCHAR(512) NOT NULL DEFAULT ''"),
    ("skill_alloc", "JSON NULL"),
    ("background", "JSON NULL"),
    ("weapons", "JSON NULL"),
    ("equipment", "TEXT NULL"),
    ("assets", "TEXT NULL"),
    ("growth", "TEXT NULL"),
    ("companions", "TEXT NULL"),
    ("avatar", "VARCHAR(255) NOT NULL DEFAULT ''"),
    ("origin", "VARCHAR(32) NOT NULL DEFAULT 'manual'"),
]


def main() -> None:
    engine = get_engine()

    # 1) 建缺失的表（幂等）
    Base.metadata.create_all(bind=engine)

    # 2) characters 补列
    cols = {c["name"] for c in inspect(engine).get_columns("characters")}
    added: list[str] = []
    for name, ddl in CHARACTER_COLUMNS:
        if name in cols:
            continue
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE `characters` ADD COLUMN `{name}` {ddl}"))
        added.append(name)

    print("characters 新增列：" + (", ".join(added) if added else "（无，已是最新）"))
    tables = sorted(inspect(engine).get_table_names())
    print(f"现有表（{len(tables)} 张）：" + ", ".join(tables))


if __name__ == "__main__":
    main()
