"""跑团页全自动弹幕：待掷不扣弹，整轮结束才写回会话弹匣。

分组、命中和故障仍由 resolve_autofire 计算。本脚本只检查 act 接线。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-autofire-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-autofire-users-")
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


def shooter() -> dict:
    return {"id": "调查员", "shoot": 40, "hp": 12, "max_hp": 12, "damage": "1", "armor": 0, "con": 50, "auto": False}


def foe(**overrides) -> dict:
    body = {"id": "对方", "hp": 20, "max_hp": 20, "armor": 0, "con": 50, "bullets": 8}
    body.update(overrides)
    return body


def open_session(client: TestClient, magazine: int, bout_rounds: int | None = None) -> str:
    investigator = {
        "id": "调查员",
        "name": "哈维",
        "hp": 12,
        "max_hp": 12,
        "mp": 10,
        "san": 45,
        "magazine": magazine,
        "stats": {"DEX": 50},
        "skills": [{"name": "射击", "label": "射击", "total": 40}],
    }
    if bout_rounds is not None:
        investigator["bout_rounds"] = bout_rounds
    created = client.post("/api/sessions", json={"name": "弹幕", "investigator": investigator})
    expect(created.status_code == 200, created.text)
    return created.json()["id"]


def magazine_of(client: TestClient, session_id: str) -> int | None:
    return client.get(f"/api/sessions/{session_id}").json()["investigator"].get("magazine")


def test_pending_does_not_spend() -> None:
    client = TestClient(app)
    session_id = open_session(client, 12)
    pending = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "attacker": shooter(),
            "targets": [foe()],
            "mode": "full_auto",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], f"缺出目只能暂停: {events}")
    expect(events[0][1].get("kind") == "弹幕" and events[0][1].get("check_index") == 1, events[0][1])
    expect(magazine_of(client, session_id) == 12, "待掷不能扣弹匣")


def test_click_then_settle() -> None:
    client = TestClient(app)
    session_id = open_session(client, 12)
    body = {
        "kind": "autofire",
        "attacker": shooter(),
        "targets": [foe()],
        "mode": "full_auto",
        "session_id": session_id,
        "llm": False,
        "seed": 1,
    }
    first = client.post("/api/game/act", json={**body, "click": True})
    expect(first.status_code == 200, first.text)
    first_events = parse_sse(first.text)
    names = [name for name, _ in first_events]
    expect("pending_roll" in names and "narration" not in names, f"两组弹幕第一次点击还应暂停: {names}")
    expect(magazine_of(client, session_id) == 12, "还有下一组时不能扣弹")
    pending = next(data for name, data in first_events if name == "pending_roll")
    prefix = pending.get("rolls")
    expect(isinstance(prefix, list) and len(prefix) == 1, f"应带回已掷的一组: {pending}")
    second = client.post("/api/game/act", json={**body, "click": True, "rolls": prefix})
    expect(second.status_code == 200, second.text)
    settled = parse_sse(second.text)
    expect(any(name == "narration" for name, _ in settled), f"两组都掷完应叙事: {settled}")
    vitals = next(data for name, data in settled if name == "vitals")
    expect(vitals.get("ammo_spent") == 8 and vitals.get("magazine_left") == 4, vitals)
    expect(magazine_of(client, session_id) == 4, "整轮结束后弹匣应减少")
    penalties = [data.get("accumulated_penalty") for name, data in settled if name == "roll"]
    expect(penalties == [1], f"第二次只补第 2 组，累计惩罚应是 1: {penalties}")


def test_explicit_rolls_and_short_burst() -> None:
    client = TestClient(app)
    session_id = open_session(client, 20)
    full = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "attacker": {**shooter(), "shoot": 63},
            "targets": [foe(bullets=12)],
            "rolls": [40, 40],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(full.status_code == 200, full.text)
    events = parse_sse(full.text)
    penalties = [data.get("accumulated_penalty") for name, data in events if name == "roll"]
    expect(penalties == [0, 1], f"第 n 组累计惩罚应是 n-1: {penalties}")
    expect(magazine_of(client, session_id) == 8, "12 发应从 20 发弹匣扣完")

    burst_id = open_session(client, 10)
    burst = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "mode": "short_burst",
            "burst_size": 3,
            "attacker": shooter(),
            "targets": [foe()],
            "rolls": [20],
            "session_id": burst_id,
            "llm": False,
        },
    )
    expect(burst.status_code == 200, burst.text)
    vitals = next(data for name, data in parse_sse(burst.text) if name == "vitals")
    expect(vitals.get("ammo_spent") == 3 and vitals.get("magazine_left") == 7, vitals)
    expect(magazine_of(client, burst_id) == 7, "短点射只扣 3 发")


def test_empty_and_clip() -> None:
    client = TestClient(app)
    empty_id = open_session(client, 0)
    empty = client.post(
        "/api/game/act",
        json={"kind": "autofire", "attacker": shooter(), "targets": [foe()], "session_id": empty_id, "llm": False},
    )
    expect(empty.status_code == 200, empty.text)
    names = [name for name, _ in parse_sse(empty.text)]
    expect("pending_roll" not in names and "narration" in names, f"空匣应直接结束: {names}")
    expect(magazine_of(client, empty_id) == 0, "空匣仍是 0")

    clip_id = open_session(client, 3)
    clip = client.post(
        "/api/game/act",
        json={
            "kind": "autofire",
            "attacker": shooter(),
            "targets": [foe(bullets=8)],
            "rolls": [10],
            "session_id": clip_id,
            "llm": False,
        },
    )
    expect(clip.status_code == 200, clip.text)
    vitals = next(data for name, data in parse_sse(clip.text) if name == "vitals")
    expect(vitals.get("ammo_spent") == 3 and vitals.get("magazine_left") == 0 and vitals.get("truncated") is True, vitals)
    expect(magazine_of(client, clip_id) == 0, "不够的弹匣打完应为 0")


def test_bout_and_direct_api() -> None:
    client = TestClient(app)
    session_id = open_session(client, 12, bout_rounds=2)
    refused = client.post(
        "/api/game/act",
        json={"kind": "autofire", "attacker": shooter(), "targets": [foe()], "session_id": session_id, "llm": False},
    )
    expect(refused.status_code == 400, refused.text)
    expect(magazine_of(client, session_id) == 12, "发作中拒绝后弹匣不变")
    raised = client.put(f"/api/sessions/{session_id}", json={"investigator": {"hp": 99}})
    expect(raised.status_code == 400, "不能用保存抬高生命")
    tuned = client.put(f"/api/sessions/{session_id}", json={"magazine": 9})
    expect(tuned.status_code == 200 and tuned.json()["investigator"]["magazine"] == 9, tuned.text)

    direct = client.post(
        "/api/rules/combat/autofire",
        json={"attacker": shooter(), "targets": [foe(bullets=4)], "rolls": [10]},
    )
    expect(direct.status_code == 200 and direct.json().get("pending") is None, direct.text)
    expect("magazine_left" not in direct.json(), "直连接口不写会话弹匣")


def main() -> None:
    test_pending_does_not_spend()
    test_click_then_settle()
    test_explicit_rolls_and_short_burst()
    test_empty_and_clip()
    test_bout_and_direct_api()
    print("autofire game ok")


if __name__ == "__main__":
    main()
