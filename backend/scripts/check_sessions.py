"""会话自检：创建、读取、修改、克隆、删除，以及再次删除得到 404。不调用规则引擎。"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-sessions-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.sessions.store import apply_engine_events  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "试跑",
            "notes": "初始",
            "investigator": {
                "id": "调查员",
                "name": "试跑",
                "hp": 8,
                "max_hp": 12,
                "mp": 10,
                "san": 60,
                "stats": {"STR": 50},
            },
        },
    )
    expect(created.status_code == 200, f"create {created.status_code} {created.text}")
    session_id = created.json()["id"]
    expect(created.json()["pending_roll"] is None, "新会话不该带着待掷")

    listed = client.get("/api/sessions")
    expect(listed.status_code == 200, f"list {listed.status_code}")
    expect(any(row["id"] == session_id for row in listed.json()["sessions"]), "列表里没有刚创建的会话")

    loaded = client.get(f"/api/sessions/{session_id}")
    expect(loaded.status_code == 200 and loaded.json()["investigator"]["hp"] == 8, f"read {loaded.text}")

    healed = client.put(f"/api/sessions/{session_id}", json={"investigator": {"hp": 12}})
    expect(healed.status_code == 400, f"加血应被拒绝，得到 {healed.status_code} {healed.text}")

    renamed = client.put(f"/api/sessions/{session_id}", json={"notes": "改过备注", "name": "试跑改名"})
    expect(renamed.status_code == 200, f"update {renamed.status_code} {renamed.text}")
    expect(renamed.json()["notes"] == "改过备注" and renamed.json()["investigator"]["hp"] == 8, "备注或生命不对")

    pending = client.post("/api/game/act", json={"kind": "skill", "value": 55, "session_id": session_id})
    expect(pending.status_code == 200 and "pending_roll" in pending.text, f"act pending {pending.status_code}")
    after_pending = client.get(f"/api/sessions/{session_id}").json()
    expect(after_pending["pending_roll"], "待掷没有写回会话")

    apply_engine_events(
        session_id,
        [{"event": "vitals", "data": {"people": [{"id": "调查员", "hp": 9}], "san": 55}}, {"event": "done", "data": {}}],
    )
    after_rules = client.get(f"/api/sessions/{session_id}").json()
    expect(after_rules["investigator"]["hp"] == 9, f"规则体征没有写回：{after_rules['investigator']}")
    expect(after_rules["investigator"]["san"] == 55, "理智没有按引擎结果写回")
    expect(after_rules["pending_roll"] is None, "结束后仍留着待掷")

    cloned = client.post(f"/api/sessions/{session_id}/clone", json={"scope": "full"})
    expect(cloned.status_code == 200, f"clone {cloned.status_code} {cloned.text}")
    copy = cloned.json()
    expect(copy["id"] != session_id and copy["investigator"]["hp"] == 9, "整场克隆没有带走当前生命")

    client.put(f"/api/sessions/{session_id}", json={"pending_roll": {"kind": "skill", "value": 55}})
    sheet = client.post(f"/api/sessions/{session_id}/clone", json={"scope": "investigator"})
    expect(sheet.status_code == 200, f"sheet clone {sheet.status_code} {sheet.text}")
    fresh = sheet.json()
    expect(fresh["pending_roll"] is None and fresh["log"] == [], "角色克隆应清掉进行中的回合")
    expect(fresh["investigator"]["stats"]["STR"] == 50 and fresh["investigator"]["hp"] == 9, "角色快照丢了属性或生命")

    missing = client.get("/api/sessions/no-such-id")
    expect(missing.status_code == 404, f"非法 id 应是 404，得到 {missing.status_code}")

    removed = client.delete(f"/api/sessions/{session_id}")
    expect(removed.status_code == 204, f"delete {removed.status_code}")
    again = client.delete(f"/api/sessions/{session_id}")
    expect(again.status_code == 404, f"再删应是 404，得到 {again.status_code}")
    gone = client.get(f"/api/sessions/{session_id}")
    expect(gone.status_code == 404, "删掉之后仍能读到")

    client.delete(f"/api/sessions/{copy['id']}")
    client.delete(f"/api/sessions/{fresh['id']}")
    print("sessions ok")


if __name__ == "__main__":
    main()
