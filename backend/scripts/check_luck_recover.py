"""幸运回复：出目大于当前幸运才加 1D10，封顶 99。不改花费幸运。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-luck-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-luck-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.luck_recover import resolve_luck_recover  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def parse_sse(body: str) -> list[tuple[str, dict]]:
    found = []
    event = None
    data = None
    for line in body.splitlines():
        if line.startswith("event:"):
            event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data = json.loads(line.split(":", 1)[1].strip())
        elif line == "" and event is not None and data is not None:
            found.append((event, data))
            event = None
            data = None
    return found


def test_rules() -> None:
    pending = resolve_luck_recover(15, queue=[6])
    expect(pending["pending"]["kind"] == "幸运回复" and pending["luck"] == 15, pending)
    expect(pending["luck_delta"] == 0, "待掷不能加幸运")

    gained = resolve_luck_recover(15, roll=37, queue=[6])
    expect(gained["luck"] == 21 and gained["luck_delta"] == 6 and gained["improved"] is True, gained)

    stayed = resolve_luck_recover(15, roll=10, queue=[6])
    expect(stayed["luck"] == 15 and stayed["luck_delta"] == 0 and stayed["improved"] is False, stayed)

    capped = resolve_luck_recover(95, roll=100, queue=[6])
    expect(capped["luck"] == 99 and capped["luck_delta"] == 4, capped)

    full = resolve_luck_recover(99, roll=100, queue=[9])
    expect(full["luck"] == 99 and full["luck_delta"] == 0, full)


def test_act_and_put() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "幸运",
            "investigator": {"id": "调查员", "hp": 12, "max_hp": 12, "san": 40, "stats": {"LUCK": 15}},
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    pending = client.post(
        "/api/game/act",
        json={"kind": "luck_recover", "luck": 5, "session_id": session_id, "llm": False, "queue": [6]},
    )
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], events)
    expect(events[0][1].get("kind") == "幸运回复" and events[0][1].get("value") == 15, events[0][1])
    stored = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(stored["stats"]["LUCK"] == 15, "待掷不能改幸运")

    done = client.post(
        "/api/game/act",
        json={"kind": "luck_recover", "luck": 5, "roll": 37, "queue": [6], "session_id": session_id, "llm": False},
    )
    expect(done.status_code == 200, done.text)
    settled = parse_sse(done.text)
    vitals = next(data for name, data in settled if name == "vitals")
    expect(vitals.get("luck") == 21 and vitals.get("luck_delta") == 6, vitals)
    after = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(after["stats"]["LUCK"] == 21, after["stats"])

    ignored = client.post(
        "/api/game/act",
        json={"kind": "luck_recover", "luck": 5, "roll": 10, "queue": [6], "session_id": session_id, "llm": False},
    )
    expect(ignored.status_code == 200, ignored.text)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["stats"]["LUCK"] == 21, "小于等于当前幸运不加")

    rejected = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"stats": {"LUCK": 80}}},
    )
    expect(rejected.status_code == 400, rejected.text)

    direct = client.post("/api/rules/luck-recover", json={"luck": 15, "roll": 37, "queue": [6]})
    expect(direct.status_code == 200 and direct.json()["luck"] == 21, direct.text)


if __name__ == "__main__":
    test_rules()
    test_act_and_put()
    print("luck recover ok")
