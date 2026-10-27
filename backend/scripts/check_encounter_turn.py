"""遭遇回合状态机自检：开始、推进、跨轮、跳过已死者。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-enc-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-enc-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


client = TestClient(app)


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def parse_sse(body: str) -> list[dict]:
    events: list[dict] = []
    name: str | None = None
    for line in body.splitlines():
        if line.startswith("event:"):
            name = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and name:
            payload = line.split(":", 1)[1].strip()
            try:
                events.append({"event": name, "data": json.loads(payload)})
            except json.JSONDecodeError:
                events.append({"event": name, "data": {}})
    return events


def create_session_with_foe() -> tuple[str, dict]:
    response = client.post(
        "/api/sessions",
        json={
            "name": "遭遇测试",
            "investigator": {
                "id": "哈维",
                "name": "哈维",
                "hp": 12,
                "max_hp": 12,
                "san": 50,
                "stats": {"DEX": 50, "STR": 60, "CON": 60, "SIZ": 70, "INT": 70, "POW": 60, "APP": 60, "EDU": 70, "LUCK": 50},
                "skills": [{"name": "格斗", "label": "格斗", "total": 40}],
            },
            "encounter": {"foes": [{"id": "食尸鬼", "template": "ghoul", "hp": 13, "max_hp": 13, "dex": 40, "fight": 40}]},
        },
    )
    expect(response.status_code == 200, response.text)
    document = response.json()
    return document["id"], document


def start_encounter(session_id: str) -> dict:
    response = client.post("/api/game/act", json={"kind": "encounter_start", "session_id": session_id, "llm": False})
    expect(response.status_code == 200, response.text)
    events = parse_sse(response.text)
    expect(any(event["event"] == "narration" for event in events), f"开始遭遇应有叙事: {events}")
    return client.get(f"/api/sessions/{session_id}").json()["encounter"]


def next_actor(session_id: str) -> dict:
    response = client.post("/api/game/act", json={"kind": "encounter_next", "session_id": session_id, "llm": False})
    expect(response.status_code == 200, response.text)
    return client.get(f"/api/sessions/{session_id}").json()["encounter"]


def test_start_encounter() -> None:
    session_id, _ = create_session_with_foe()
    enc = start_encounter(session_id)
    expect(enc["round"] == 1, f"round 应从 1 开始: {enc}")
    expect(len(enc["order"]) == 2, f"应有 2 名行动者: {enc}")
    expect(enc["active_index"] == 0, f"active_index 应为 0: {enc}")
    # 哈维 DEX 50 > 食尸鬼 40
    expect(enc["order"][0] == "哈维", f"敏捷高者应先动: {enc}")


def test_advance_cross_round() -> None:
    session_id, _ = create_session_with_foe()
    start_encounter(session_id)
    enc1 = next_actor(session_id)
    expect(enc1["round"] == 1 and enc1["active_index"] == 1, f"推进到第二名: {enc1}")
    enc2 = next_actor(session_id)
    expect(enc2["round"] == 2 and enc2["active_index"] == 0, f"应进入第 2 轮并重排: {enc2}")


def test_skip_dead() -> None:
    session_id, _ = create_session_with_foe()
    start_encounter(session_id)
    # 把当前行动者（哈维）标记死亡，并修改 combatants
    document = client.get(f"/api/sessions/{session_id}").json()
    combatants = document["encounter"]["combatants"]
    for row in combatants:
        if row["id"] == "哈维":
            row["dead"] = True
            row["hp"] = 0
    put = client.put(f"/api/sessions/{session_id}", json={"encounter": {"combatants": combatants}})
    expect(put.status_code == 200, put.text)
    enc = next_actor(session_id)
    expect(enc["active_index"] == 0 and enc["order"][0] == "食尸鬼", f"应跳过死者: {enc}")


def test_rules_preview() -> None:
    start_body = client.post(
        "/api/rules/combat/encounter/start",
        json={
            "combatants": [
                {"id": "A", "dex": 60, "fight": 40, "hp": 10, "max_hp": 10},
                {"id": "B", "dex": 50, "fight": 45, "hp": 10, "max_hp": 10},
            ]
        },
    )
    expect(start_body.status_code == 200, start_body.text)
    enc = start_body.json()
    expect(enc["round"] == 1 and enc["order"] == ["A", "B"], f"规则预览开始失败: {enc}")
    next_body = client.post("/api/rules/combat/encounter/next", json={"encounter": enc})
    expect(next_body.status_code == 200, next_body.text)
    expect(next_body.json()["active_index"] == 1, f"规则预览推进失败: {next_body.json()}")


if __name__ == "__main__":
    test_start_encounter()
    test_advance_cross_round()
    test_skip_dead()
    test_rules_preview()
    print("encounter turn ok")
