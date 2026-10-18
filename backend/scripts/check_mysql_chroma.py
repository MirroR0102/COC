"""可选 MySQL / Chroma。无库时必须仍走文件和关键词，退出码 0。

没有可写的测试库时，成功路径打印 skip，不失败。
失败路径用打不开的端口，不读取或打印真实密码。
"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-users-")
os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-sessions-")
os.environ["CHROMA_PERSIST_DIR"] = tempfile.mkdtemp(prefix="coc-chroma-")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.mysql import reset_mysql_probe  # noqa: E402
from app.knowledge.chroma_index import reset_chroma_state  # noqa: E402
from app.main import app  # noqa: E402


def expect(condition: bool, message) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    client = TestClient(app)
    health = client.get("/api/health")
    body = health.json()
    expect(health.status_code == 200, health.text)
    expect(body.get("mysql") == "unwired" and body.get("chroma") == "unwired", body)
    expect(body.get("auth") == "file" and body.get("stage") == "skeleton", body)
    expect("mysql_error" not in body, body)
    expect((body.get("knowledge") or {}).get("backend") == "keyword", body.get("knowledge"))

    rolled = client.post("/api/rules/characteristics", json={})
    expect(rolled.status_code == 200 and "STR" in rolled.text, rolled.text)

    created = client.post("/api/auth/register", json={"username": "file-keeper", "password": "correct-horse"})
    expect(created.status_code == 200, created.text)
    logged = client.post("/api/auth/login", json={"username": "file-keeper", "password": "correct-horse"})
    token = logged.json()["token"]
    session = client.post(
        "/api/sessions",
        json={"name": "文件会话", "investigator": {"id": "甲", "name": "甲", "hp": 8, "max_hp": 12, "mp": 5, "san": 40}},
        headers={"Authorization": f"Bearer {token}"},
    )
    expect(session.status_code == 200 and session.json().get("owner_id"), session.text)
    searched = client.get("/api/knowledge/search", params={"q": "临时疯狂", "limit": 3, "source": "keeper"})
    expect(searched.status_code == 200 and searched.json()["results"], searched.text)
    expect(searched.json().get("backend") == "keyword", searched.json().get("backend"))
    expect("keeper/08-sanity" in searched.json()["results"][0]["path"], searched.text)

    os.environ["COC_MYSQL_ENABLED"] = "true"
    os.environ["MYSQL_HOST"] = "127.0.0.1"
    os.environ["MYSQL_PORT"] = "1"
    os.environ["MYSQL_USER"] = "root"
    os.environ["MYSQL_PASSWORD"] = "super-secret-not-real"
    os.environ["MYSQL_DB"] = "coc_trpg"
    get_settings.cache_clear()
    reset_mysql_probe()
    failed = client.get("/api/health")
    failed_body = failed.json()
    expect(failed.status_code == 200, failed.text)
    expect(failed_body.get("mysql") == "error" and failed_body.get("auth") == "file", failed_body)
    expect("super-secret-not-real" not in failed.text, "健康检查回显了密码")
    again = client.post("/api/auth/register", json={"username": "file-keeper-b", "password": "correct-horse"})
    expect(again.status_code == 200, again.text)
    print("mysql connected roundtrip skipped")

    os.environ["COC_CHROMA_ENABLED"] = "true"
    get_settings.cache_clear()
    reset_chroma_state()
    chroma_search = client.get("/api/knowledge/search", params={"q": "临时疯狂", "limit": 3, "source": "keeper"})
    expect(chroma_search.status_code == 200 and chroma_search.json()["results"], chroma_search.text)
    chroma_health = client.get("/api/health").json()
    expect(chroma_health.get("chroma") in {"ok", "error", "fallback"}, chroma_health)
    expect(chroma_health.get("stage") == "skeleton", chroma_health)
    backend = (chroma_health.get("knowledge") or {}).get("backend")
    expect(backend in {"keyword", "chroma"}, chroma_health.get("knowledge"))
    if chroma_health.get("chroma") != "ok":
        print("chroma index roundtrip skipped")
        expect(backend == "keyword", chroma_health.get("knowledge"))
        expect("keeper/08-sanity" in chroma_search.json()["results"][0]["path"], chroma_search.text)
    expect("super-secret-not-real" not in client.get("/api/health").text, "健康检查回显了密码")
    print("mysql chroma ok")


if __name__ == "__main__":
    main()
