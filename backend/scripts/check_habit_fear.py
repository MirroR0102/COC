"""习惯恐惧：达上限后再遭遇不扣理智。幕间每条累计减 1。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-habit-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-habit-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.habit_fear import apply_habit_cap, tick_habit_fear  # noqa: E402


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


def ledger(events: list[tuple[str, dict]]) -> list[dict]:
    vitals = next(data for name, data in events if name == "vitals")
    rows = vitals.get("habit_fear")
    expect(isinstance(rows, list), vitals)
    return rows


def test_rules() -> None:
    full = apply_habit_cap([{"creature": "深潜者", "lost": 6, "cap": 6}], "深潜者", 4, cap=6)
    expect(full["actual"] == 0 and full["lost"] == 6, full)

    ticked = tick_habit_fear(full["habit_fear"])
    expect(ticked["habit_fear"][0]["lost"] == 5, ticked)
    again = apply_habit_cap(ticked["habit_fear"], "深潜者", 4)
    expect(again["actual"] == 1 and again["lost"] == 6, again)

    floor = tick_habit_fear([{"creature": "深潜者", "lost": 0, "cap": 6}])
    expect(floor["habit_fear"][0]["lost"] == 0, floor)

    fresh = apply_habit_cap([], "深潜者", 4, cap=6)
    expect(fresh["actual"] == 4 and fresh["lost"] == 4, fresh)


def test_act_and_put() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={"name": "习惯", "investigator": {"id": "调查员", "hp": 12, "max_hp": 12, "san": 50}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]

    first = client.post(
        "/api/game/act",
        json={
            "kind": "sanity",
            "current": 50,
            "success": "0",
            "failure": "1D6",
            "roll": 80,
            "queue": [6],
            "creature": "深潜者",
            "habit_cap": 6,
            "habit_fear": [],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(first.status_code == 200, first.text)
    events = parse_sse(first.text)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals.get("san") == 44 and vitals.get("loss") == 6, vitals)
    expect(ledger(events)[0]["lost"] == 6, ledger(events))
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["san"] == 44 and sheet["habit_fear"][0]["lost"] == 6, sheet)

    capped = client.post(
        "/api/game/act",
        json={
            "kind": "sanity",
            "current": 44,
            "success": "0",
            "failure": "1D6",
            "roll": 90,
            "queue": [4],
            "creature": "深潜者",
            "habit_cap": 99,
            "habit_fear": [{"creature": "深潜者", "lost": 0, "cap": 6}],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(capped.status_code == 200, capped.text)
    capped_vitals = next(data for name, data in parse_sse(capped.text) if name == "vitals")
    expect(capped_vitals.get("loss") == 0 and capped_vitals.get("san") == 44, capped_vitals)
    expect(capped_vitals["habit_fear"][0]["cap"] == 6 and capped_vitals["habit_fear"][0]["lost"] == 6, capped_vitals)

    tick = client.post(
        "/api/game/act",
        json={"kind": "habit_fear", "habit_fear": [{"creature": "深潜者", "lost": 0, "cap": 6}], "session_id": session_id, "llm": False},
    )
    expect(tick.status_code == 200, tick.text)
    names = [name for name, _ in parse_sse(tick.text)]
    expect("pending_roll" not in names and "narration" in names, names)
    after = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(after["habit_fear"][0]["lost"] == 5 and after["san"] == 44, after)

    one = client.post(
        "/api/game/act",
        json={
            "kind": "sanity",
            "current": 44,
            "success": "0",
            "failure": "1D6",
            "roll": 80,
            "queue": [3],
            "creature": "深潜者",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(one.status_code == 200, one.text)
    one_vitals = next(data for name, data in parse_sse(one.text) if name == "vitals")
    expect(one_vitals.get("loss") == 1 and one_vitals.get("san") == 43, one_vitals)
    expect(one_vitals["habit_fear"][0]["lost"] == 6, one_vitals)

    rejected = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"habit_fear": [{"creature": "深潜者", "lost": 0, "cap": 6}]}},
    )
    expect(rejected.status_code == 400, rejected.text)

    direct = client.post(
        "/api/rules/habit-fear/record",
        json={"entries": [{"creature": "深潜者", "lost": 6, "cap": 6}], "creature": "深潜者", "cap": 6, "loss": 4},
    )
    expect(direct.status_code == 200 and direct.json()["actual"] == 0, direct.text)
    ticked = client.post("/api/rules/habit-fear/tick", json={"entries": direct.json()["habit_fear"]})
    expect(ticked.status_code == 200 and ticked.json()["habit_fear"][0]["lost"] == 5, ticked.text)


if __name__ == "__main__":
    test_rules()
    test_act_and_put()
    print("habit fear ok")
