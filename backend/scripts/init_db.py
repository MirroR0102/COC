"""建库建表脚本。

    .venv\\Scripts\\python.exe scripts\\init_db.py

先 CREATE DATABASE IF NOT EXISTS，再按 ORM 模型 create_all 建表（幂等，可重复执行）。
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pymysql  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

import app.models  # noqa: E402,F401  确保模型注册到 Base.metadata
from app.config import get_settings  # noqa: E402
from app.db.session import Base, get_engine  # noqa: E402


def main() -> None:
    s = get_settings()

    # 1) 建库（连接时不指定 database）
    conn = pymysql.connect(
        host=s.mysql_host,
        port=s.mysql_port,
        user=s.mysql_user,
        password=s.mysql_password,
        charset="utf8mb4",
        connect_timeout=5,
    )
    with conn.cursor() as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{s.mysql_db}` "
            "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
    conn.close()
    print(f"[1/2] 数据库 `{s.mysql_db}` 就绪")

    # 2) 建表
    Base.metadata.create_all(bind=get_engine())
    tables = sorted(inspect(get_engine()).get_table_names())
    print(f"[2/3] 建表完成（{len(tables)} 张）：{', '.join(tables)}")

    # 3) 补列：create_all 不会给已存在的表添加新字段
    columns = {c["name"] for c in inspect(get_engine()).get_columns("game_sessions")}
    if "scenario_id" not in columns:
        with get_engine().begin() as conn:
            conn.execute(
                text("ALTER TABLE game_sessions ADD COLUMN scenario_id VARCHAR(64) NULL")
            )
            conn.execute(
                text(
                    "CREATE INDEX ix_game_sessions_scenario_id "
                    "ON game_sessions (scenario_id)"
                )
            )
        print("[3/3] game_sessions 已补充 scenario_id 字段")
    else:
        print("[3/3] 字段检查通过")


if __name__ == "__main__":
    main()
