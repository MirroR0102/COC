"""轻量登录：本地文件账号，会话按主人隔离。不连接 MySQL。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

USERS = tempfile.mkdtemp(prefix="coc-users-")
os.environ["COC_USERS_DIR"] = USERS
os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-sessions-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def expect(condition: bool, message) -> None:
    if not condition:
        raise SystemExit(message)


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def main() -> None:
    client = TestClient(app)
    health = client.get("/api/health")
    body = health.json()
    expect(health.status_code == 200, health.text)
    expect(body.get("auth") == "file", body)
    expect(body.get("mysql") == "unwired" and body.get("chroma") == "unwired", body)
    expect(body.get("stage") == "skeleton", body)

    rolled = client.post("/api/rules/characteristics", json={})
    expect(rolled.status_code == 200 and "STR" in rolled.text, rolled.text)

    weak = client.post("/api/auth/register", json={"username": "keeper-a", "password": "short"})
    expect(weak.status_code == 400, weak.text)

    created = client.post("/api/auth/register", json={"username": "keeper-a", "password": "correct-horse"})
    expect(created.status_code == 200, created.text)
    user_a = created.json()["user"]
    expect(user_a["username"] == "keeper-a" and "password" not in created.text and "salt" not in created.text, created.text)

    stored = json.loads((Path(USERS) / "accounts.json").read_text(encoding="utf-8"))
    raw = json.dumps(stored, ensure_ascii=False)
    expect("correct-horse" not in raw and stored["users"][0]["password_hash"], raw)

    duplicate = client.post("/api/auth/register", json={"username": "keeper-a", "password": "correct-horse"})
    expect(duplicate.status_code == 400, duplicate.text)

    wrong = client.post("/api/auth/login", json={"username": "keeper-a", "password": "wrong-password"})
    expect(wrong.status_code == 401, wrong.text)

    logged = client.post("/api/auth/login", json={"username": "keeper-a", "password": "correct-horse"})
    expect(logged.status_code == 200 and logged.json()["token"], logged.text)
    token_a = logged.json()["token"]
    me = client.get("/api/auth/me", headers=auth(token_a))
    expect(me.status_code == 200 and me.json()["user"]["id"] == user_a["id"], me.text)

    missing = client.get("/api/auth/me")
    expect(missing.status_code == 401, missing.text)
    bad = client.get("/api/auth/me", headers=auth("not-a-token"))
    expect(bad.status_code == 401, bad.text)

    other = client.post("/api/auth/register", json={"username": "keeper-b", "password": "another-horse"})
    expect(other.status_code == 200, other.text)
    token_b = client.post("/api/auth/login", json={"username": "keeper-b", "password": "another-horse"}).json()["token"]

    sheet = {
        "name": "甲的会话",
        "investigator": {"id": "甲", "name": "甲", "hp": 8, "max_hp": 12, "mp": 10, "san": 40},
    }
    owned = client.post("/api/sessions", json=sheet, headers=auth(token_a))
    expect(owned.status_code == 200 and owned.json()["owner_id"] == user_a["id"], owned.text)
    session_id = owned.json()["id"]

    hidden = client.get("/api/sessions")
    expect(hidden.status_code == 200 and all(row["id"] != session_id for row in hidden.json()["sessions"]), hidden.text)
    only_b = client.get("/api/sessions", headers=auth(token_b))
    expect(all(row["id"] != session_id for row in only_b.json()["sessions"]), only_b.text)
    mine = client.get("/api/sessions", headers=auth(token_a))
    expect(any(row["id"] == session_id for row in mine.json()["sessions"]), mine.text)

    stolen = client.get(f"/api/sessions/{session_id}", headers=auth(token_b))
    expect(stolen.status_code == 403, stolen.text)
    anonymous = client.get(f"/api/sessions/{session_id}")
    expect(anonymous.status_code == 401, anonymous.text)
    edited = client.put(f"/api/sessions/{session_id}", json={"notes": "越权"}, headers=auth(token_b))
    expect(edited.status_code == 403, edited.text)
    removed = client.delete(f"/api/sessions/{session_id}", headers=auth(token_b))
    expect(removed.status_code == 403, removed.text)
    still = client.get(f"/api/sessions/{session_id}", headers=auth(token_a))
    expect(still.status_code == 200 and still.json()["notes"] == "", still.text)

    blocked = client.post(
        "/api/game/act",
        json={"kind": "skill", "value": 40, "session_id": session_id},
        headers=auth(token_b),
    )
    expect(blocked.status_code == 403, blocked.text)
    untouched = client.get(f"/api/sessions/{session_id}", headers=auth(token_a)).json()
    expect(untouched["pending_roll"] is None and untouched["investigator"]["hp"] == 8, untouched)

    loose = client.post(
        "/api/sessions",
        json={"name": "无主", "investigator": {"id": "乙", "name": "乙", "hp": 5, "max_hp": 10, "mp": 1, "san": 1}},
    )
    expect(loose.status_code == 200 and "owner_id" not in loose.json(), loose.text)
    loose_id = loose.json()["id"]
    expect(all(row["id"] != loose_id for row in client.get("/api/sessions", headers=auth(token_a)).json()["sessions"]), "登录列表不该出现无主会话")
    expect(any(row["id"] == loose_id for row in client.get("/api/sessions").json()["sessions"]), "未登录应看见无主会话")

    client.post("/api/auth/logout", headers=auth(token_a))
    expired = client.get("/api/auth/me", headers=auth(token_a))
    expect(expired.status_code == 401, expired.text)
    expect("mysql" not in sys.modules and "chromadb" not in sys.modules, "不该连上 MySQL 或 Chroma")
    print("auth ok")


if __name__ == "__main__":
    main()
