"""MySQL 连通性检查（不指定具体库，便于建库前诊断）。

    .venv\\Scripts\\python.exe scripts\\check_mysql.py
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pymysql  # noqa: E402

from app.config import get_settings  # noqa: E402


def main() -> None:
    s = get_settings()
    print(f"host={s.mysql_host}:{s.mysql_port}  user={s.mysql_user}  目标库={s.mysql_db}")
    print(f"password: {'已配置' if s.mysql_password else '未配置（空）'}")

    try:
        conn = pymysql.connect(
            host=s.mysql_host,
            port=s.mysql_port,
            user=s.mysql_user,
            password=s.mysql_password,
            charset="utf8mb4",
            connect_timeout=5,
        )
    except Exception as exc:
        print(f"❌ 连接失败：{type(exc).__name__}: {exc}")
        return

    with conn.cursor() as cur:
        cur.execute("SELECT VERSION()")
        version = cur.fetchone()[0]
        cur.execute("SHOW DATABASES")
        dbs = [row[0] for row in cur.fetchall()]
    conn.close()

    print(f"✅ 连接成功，MySQL 版本 {version}")
    print(f"现有数据库（{len(dbs)}）：{', '.join(dbs)}")
    print(f"目标库 `{s.mysql_db}` {'已存在' if s.mysql_db in dbs else '不存在，需要创建'}")


if __name__ == "__main__":
    main()
