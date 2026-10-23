"""跑团页全自动可提交多个目标。间距只浪费弹药，短点射仍拒绝多目标。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-autofire-multi-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-autofire-multi-users-")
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


def open_session(client: TestClient, magazine: int) -> str:
    created = client.post(
        "/api/sessions",
        json={
            "name": "多目标",
            "investigator": {
                "id": "调查员",
                "name": "哈维",
                "hp": 12,
                "max_hp": 12,
                "mp": 10,
                "san": 45,
                "magazine": magazine,
                "stats": {"DEX": 50},
                "skills": [{"name": "射击", "label": "射击", "total": 40}],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    return created.json()["id"]


def test_two_targets_waste_gap() -> None:
    client = TestClient(app)
    session_id = open_session(client, 20)
    response = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "mode": "full_auto",
            "attacker": {"id": "调查员", "shoot": 40, "hp": 12, "max_hp": 12, "damage": "1", "armor": 0, "con": 50},
            "targets": [
                {"id": "甲", "hp": 20, "max_hp": 20, "armor": 0, "con": 50, "bullets": 4, "gap": 9},
                {"id": "乙", "hp": 20, "max_hp": 20, "armor": 0, "con": 50, "bullets": 4, "gap": 3},
            ],
            "rolls": [10, 10],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(response.status_code == 200, response.text)
    events = parse_sse(response.text)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals.get("wasted_ammo") == 3, f"间距 3 应浪费 3 发，第一目标的 gap 不计: {vitals}")
    expect(vitals.get("ammo_spent") == 11 and vitals.get("magazine_left") == 9, vitals)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 9, "整轮后弹匣应是 9")
    rolls = [data for name, data in events if name == "roll"]
    expect([item.get("target_id") for item in rolls] == ["甲", "乙"], f"各组应标出目标: {rolls}")
    expect([item.get("accumulated_penalty") for item in rolls] == [0, 1], rolls)
    narration = next(data for name, data in events if name == "narration")
    expect("浪费" in narration.get("text", ""), narration)
    people = {person.get("id"): person.get("hp") for person in vitals.get("people") or []}
    expect(people.get("甲") == 18 and people.get("乙") == 18, f"常规成功应各命中一半: {people}")


def test_short_burst_rejects_two_targets() -> None:
    client = TestClient(app)
    session_id = open_session(client, 10)
    response = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "mode": "short_burst",
            "burst_size": 2,
            "attacker": {"id": "调查员", "shoot": 40, "hp": 12, "max_hp": 12, "damage": "1"},
            "targets": [
                {"id": "甲", "hp": 20, "max_hp": 20, "bullets": 2},
                {"id": "乙", "hp": 20, "max_hp": 20, "gap": 1, "bullets": 2},
            ],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(response.status_code == 400, response.text)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 10, "拒绝后弹匣不变")


def test_single_target_still_pending() -> None:
    client = TestClient(app)
    session_id = open_session(client, 8)
    response = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "mode": "full_auto",
            "attacker": {"id": "调查员", "shoot": 40, "hp": 12, "max_hp": 12, "damage": "1"},
            "targets": [{"id": "对方", "hp": 20, "max_hp": 20, "bullets": 4}],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(response.status_code == 200, response.text)
    names = [name for name, _ in parse_sse(response.text)]
    expect(names == ["pending_roll", "done"], names)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 8, "单目标待掷不扣弹")


if __name__ == "__main__":
    test_two_targets_waste_gap()
    test_short_burst_rejects_two_targets()
    test_single_target_still_pending()
    print("autofire multitarget ui ok")
