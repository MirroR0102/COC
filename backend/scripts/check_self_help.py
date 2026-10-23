"""幕间自救：玩家理智检定，成功由引擎加 1D6，失败减 1。不改技能成长。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-self-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-self-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.self_help import resolve_self_help  # noqa: E402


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
    pending = resolve_self_help(anchor="教堂", current_san=50, use_key_connection=True, key_connection="母亲", queue=[4])
    expect(pending["pending"]["kind"] == "自救" and pending["pending"]["bonus_dice"] == 1, pending)
    expect(pending["queue"] if "queue" in pending else [4] == [4], "待掷不能消耗 1D6")

    gained = resolve_self_help(anchor="教堂", current_san=50, roll=40, queue=[4])
    expect(gained["success"] is True and gained["san"] == 54 and gained["san_delta"] == 4, gained)
    expect(gained["pending"] is None, gained)

    failed = resolve_self_help(anchor="教堂", current_san=50, roll=80, key_connection="母亲", use_key_connection=True)
    expect(failed["success"] is False and failed["san"] == 49 and failed["key_connection"] is None, failed)
    expect(failed["key_connection_lost"] is True and "背景" in failed["background_note"], failed)

    cleared = resolve_self_help(
        anchor="教堂",
        current_san=50,
        roll=20,
        queue=[3],
        use_key_connection=True,
        key_connection="母亲",
        underlying=True,
    )
    expect(cleared["san"] == 53 and cleared["cleared_underlying"] is True and cleared["key_connection"] == "母亲", cleared)

    crit = resolve_self_help(anchor="教堂", current_san=40, roll=1, queue=[2], new_key_connection="新教堂")
    expect(crit["level"] == "大成功" and crit["key_connection"] == "新教堂" and crit["san"] == 42, crit)

    capped = resolve_self_help(anchor="教堂", current_san=97, roll=10, queue=[6], san_max=99)
    expect(capped["san"] == 99 and capped["san_delta"] == 2, capped)

    myth = resolve_self_help(anchor="教堂", current_san=80, roll=10, queue=[6], mythos=20)
    expect(myth["san"] == 80 and myth["san_delta"] == 0, myth)

    promoted = resolve_self_help(anchor="爱人", current_san=40, roll=30, queue=[1], promote_to_key_connection=True)
    expect(promoted["key_connection"] == "爱人", promoted)

    for label in ("幽闭恐惧症", "躁狂症", "创伤", "克苏鲁神话"):
        try:
            resolve_self_help(anchor=label, current_san=40, roll=10, queue=[1])
        except ValueError:
            continue
        raise SystemExit(f"应拒绝支柱 {label}")


def test_act_and_put() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "自救",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 50,
                "underlying_insanity": True,
                "key_connection": "母亲",
                "skills": [{"name": "克苏鲁神话", "label": "克苏鲁神话", "total": 0}],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    pending = client.post(
        "/api/game/act",
        json={"kind": "self_help", "anchor": "教堂", "use_key_connection": True, "session_id": session_id, "llm": False, "queue": [4]},
    )
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], events)
    expect(events[0][1].get("kind") == "自救" and events[0][1].get("bonus_dice") == 1, events[0][1])
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["san"] == 50, "待掷不能改理智")

    done = client.post(
        "/api/game/act",
        json={
            "kind": "self_help",
            "anchor": "教堂",
            "use_key_connection": True,
            "roll": 20,
            "queue": [3],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(done.status_code == 200, done.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["san"] == 53 and sheet["underlying_insanity"] is False and sheet["key_connection"] == "母亲", sheet)

    lost = client.post(
        "/api/sessions",
        json={"name": "断连", "investigator": {"id": "调查员", "hp": 12, "max_hp": 12, "san": 50, "key_connection": "母亲"}},
    )
    lost_id = lost.json()["id"]
    failed = client.post(
        "/api/game/act",
        json={"kind": "self_help", "anchor": "教堂", "use_key_connection": True, "roll": 90, "session_id": lost_id, "llm": False},
    )
    expect(failed.status_code == 200, failed.text)
    after = client.get(f"/api/sessions/{lost_id}").json()["investigator"]
    expect(after["san"] == 49 and after.get("key_connection") is None, after)

    blocked = client.post(
        "/api/game/act",
        json={"kind": "self_help", "anchor": "幽闭恐惧症", "roll": 10, "queue": [1], "llm": False, "current": 40},
    )
    expect(blocked.status_code == 400, blocked.text)

    raised = client.put(f"/api/sessions/{session_id}", json={"investigator": {"san": 99}})
    expect(raised.status_code == 400, raised.text)

    direct = client.post("/api/rules/self-help", json={"anchor": "教堂", "current": 50, "roll": 40, "queue": [4]})
    expect(direct.status_code == 200 and direct.json()["san"] == 54, direct.text)


if __name__ == "__main__":
    test_rules()
    test_act_and_put()
    print("self help ok")
