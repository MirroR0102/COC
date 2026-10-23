"""跑团页寻找掩体：缺出目只暂停，不改生命，发作轮拒绝。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-cover-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-cover-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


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


def investigator(bout_rounds: int | None = None) -> dict:
    body = {
        "id": "调查员",
        "name": "哈维",
        "hp": 11,
        "max_hp": 12,
        "mp": 10,
        "san": 45,
        "stats": {"DEX": 50, "CON": 50},
        "skills": [{"name": "闪避", "label": "闪避", "total": 50}],
    }
    if bout_rounds is not None:
        body["bout_rounds"] = bout_rounds
    return body


def open_session(client: TestClient, bout_rounds: int | None = None) -> str:
    created = client.post("/api/sessions", json={"name": "掩体", "investigator": investigator(bout_rounds)})
    expect(created.status_code == 200, created.text)
    return created.json()["id"]


def hp_of(client: TestClient, session_id: str) -> int:
    return client.get(f"/api/sessions/{session_id}").json()["investigator"]["hp"]


def actor() -> dict:
    return {"id": "调查员", "dodge": 50, "hp": 11, "max_hp": 12, "con": 50, "auto": False}


def test_pending_keeps_hp() -> None:
    client = TestClient(app)
    session_id = open_session(client)
    response = client.post(
        "/api/game/act",
        json={"kind": "seek_cover", "actor": actor(), "session_id": session_id, "llm": False},
    )
    expect(response.status_code == 200, response.text)
    events = parse_sse(response.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], events)
    pending = events[0][1]
    expect(pending.get("kind") == "寻找掩体" and pending.get("value") == 50, pending)
    expect(hp_of(client, session_id) == 11, "待掷不能改生命")


def test_click_success_and_failure() -> None:
    client = TestClient(app)
    session_id = open_session(client)
    success = client.post(
        "/api/game/act",
        json={"kind": "seek_cover", "actor": actor(), "click": True, "seed": 1, "session_id": session_id, "llm": False},
    )
    expect(success.status_code == 200, success.text)
    events = parse_sse(success.text)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals.get("cover_penalty_on_shooter") is True, vitals)
    expect(vitals.get("lose_next_attack") is True and vitals.get("attacks_lost") == 1, vitals)
    expect(hp_of(client, session_id) == 11, "成功也不能改生命")
    people = {person.get("id"): person.get("hp") for person in vitals.get("people") or []}
    expect(people.get("调查员") == 11, people)

    failed = client.post(
        "/api/game/act",
        json={"kind": "seek_cover", "actor": actor(), "click": True, "seed": 5, "session_id": session_id, "llm": False},
    )
    expect(failed.status_code == 200, failed.text)
    failed_vitals = next(data for name, data in parse_sse(failed.text) if name == "vitals")
    expect(failed_vitals.get("cover_penalty_on_shooter") is False, failed_vitals)
    expect(failed_vitals.get("lose_next_attack") is True, failed_vitals)
    expect(hp_of(client, session_id) == 11, "失败也不能改生命")


def test_multiple_attacks_and_bout() -> None:
    client = TestClient(app)
    session_id = open_session(client)
    many = client.post(
        "/api/game/act",
        json={
            "kind": "seek_cover",
            "actor": actor(),
            "roll": 20,
            "attacks_per_round": 2,
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(many.status_code == 200, many.text)
    vitals = next(data for name, data in parse_sse(many.text) if name == "vitals")
    expect(vitals.get("attacks_lost") == 2 and vitals.get("lose_all_attacks") is True, vitals)

    bout_id = open_session(client, 2)
    blocked = client.post(
        "/api/game/act",
        json={"kind": "seek_cover", "actor": actor(), "roll": 20, "session_id": bout_id, "llm": False},
    )
    expect(blocked.status_code == 400, blocked.text)
    expect(hp_of(client, bout_id) == 11, "发作中拒绝后生命不变")
    expect(client.get(f"/api/sessions/{bout_id}").json()["investigator"]["bout_rounds"] == 2, "拒绝不扣轮")


def test_direct_rules_still_work() -> None:
    client = TestClient(app)
    response = client.post("/api/rules/combat/seek-cover", json={"actor": actor(), "roll": 20})
    expect(response.status_code == 200, response.text)
    body = response.json()
    expect(body.get("cover_penalty_on_shooter") is True and body.get("lose_next_attack") is True, body)
    expect("hp" not in body or body.get("actor", {}).get("hp") == 11, body)


if __name__ == "__main__":
    test_pending_keeps_hp()
    test_click_success_and_failure()
    test_multiple_attacks_and_bout()
    test_direct_rules_still_work()
    print("seek cover game ok")
