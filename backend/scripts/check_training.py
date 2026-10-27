"""四月训练：一次成长检定，加 1D10，不加跨 90 的理智。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-train-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-train-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.training import resolve_training  # noqa: E402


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
    pending = resolve_training("图书馆使用", 55, queue=[3])
    expect(pending["pending"]["kind"] == "训练" and pending["total"] == 55, pending)
    expect(pending["san_delta"] == 0, pending)

    low = resolve_training("潜行", 20, roll=8, queue=[3])
    expect(low["improved"] is False and low["total"] == 20 and low["gain"] == 0, low)

    gained = resolve_training("图书馆使用", 55, roll=68, queue=[3])
    expect(gained["improved"] is True and gained["total"] == 58 and gained["gain"] == 3, gained)
    expect(gained["san_delta"] == 0 and gained["san_gain"] == 0, gained)

    crossed = resolve_training("图书馆使用", 88, roll=96, queue=[5])
    expect(crossed["total"] == 93 and crossed["crossed_ninety"] is True and crossed["san_gain"] == 0, crossed)

    short = None
    try:
        resolve_training("图书馆使用", 55, roll=68, months=2, queue=[3])
    except ValueError as exc:
        short = str(exc)
    expect(short is not None and "四个月" in short, short)

    for label in ("克苏鲁神话", "信用评级"):
        try:
            resolve_training(label, 20, roll=90, queue=[3])
        except ValueError:
            continue
        raise SystemExit(f"应拒绝 {label}")


def test_act_and_put() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "训练",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 40,
                "skills": [
                    {"name": "图书馆使用", "label": "图书馆使用", "total": 55},
                    {"name": "潜行", "label": "潜行", "total": 20},
                    {"name": "克苏鲁神话", "label": "克苏鲁神话", "total": 0},
                ],
                "skill_marks": ["图书馆使用"],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]

    pending = client.post(
        "/api/game/act",
        json={"kind": "training", "skill_label": "图书馆使用", "skill_value": 90, "session_id": session_id, "llm": False, "queue": [3]},
    )
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], events)
    expect(events[0][1].get("kind") == "训练" and events[0][1].get("value") == 55, events[0][1])
    held = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    library = next(item for item in held["skills"] if item["label"] == "图书馆使用")
    expect(library["total"] == 55 and held["san"] == 40 and held["skill_marks"] == ["图书馆使用"], "待掷不能改技能")

    done = client.post(
        "/api/game/act",
        json={
            "kind": "training",
            "skill_label": "图书馆使用",
            "skill_value": 90,
            "roll": 68,
            "queue": [3],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(done.status_code == 200, done.text)
    settled = parse_sse(done.text)
    vitals = next(data for name, data in settled if name == "vitals")
    expect(vitals.get("san") is None and vitals["skills_patch"][0]["total"] == 58, vitals)
    text = next(data["text"] for name, data in settled if name == "narration")
    expect("58" in text and "理智" in text, text)
    after = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    library = next(item for item in after["skills"] if item["label"] == "图书馆使用")
    expect(library["total"] == 58 and after["san"] == 40 and after["skill_marks"] == ["图书馆使用"], after)

    sneak = client.post(
        "/api/game/act",
        json={"kind": "training", "skill_label": "潜行", "roll": 8, "queue": [3], "session_id": session_id, "llm": False},
    )
    expect(sneak.status_code == 200, sneak.text)
    sneak_sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    sneak_total = next(item["total"] for item in sneak_sheet["skills"] if item["label"] == "潜行")
    expect(sneak_total == 20, sneak_sheet["skills"])

    myth = client.post(
        "/api/game/act",
        json={"kind": "training", "skill_label": "克苏鲁神话", "roll": 90, "session_id": session_id, "llm": False},
    )
    expect(myth.status_code == 400, myth.text)
    credit = client.post(
        "/api/game/act",
        json={"kind": "training", "skill_label": "信用评级", "skill_value": 20, "roll": 90, "session_id": session_id, "llm": False},
    )
    expect(credit.status_code == 400, credit.text)

    rejected = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"skills": [{"name": "图书馆使用", "total": 99}]}},
    )
    expect(rejected.status_code == 400, rejected.text)

    direct = client.post("/api/rules/training", json={"skill_label": "图书馆使用", "skill_value": 55, "roll": 68, "queue": [3]})
    expect(direct.status_code == 200 and direct.json()["total"] == 58 and direct.json()["san_gain"] == 0, direct.text)


if __name__ == "__main__":
    test_rules()
    test_act_and_put()
    print("training ok")
