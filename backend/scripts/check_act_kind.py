"""Act kind 必须是字面量。非法值在进图之前被拒绝，合法值仍能进图。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-kind-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-kind-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.api.game import ActKind  # noqa: E402
from app.main import app  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def parse_sse(body: str) -> list[str]:
    return [line.split(":", 1)[1].strip() for line in body.splitlines() if line.startswith("event:")]


EXPECTED = {
    "skill",
    "melee",
    "maneuver",
    "shot",
    "reload",
    "semiauto",
    "autofire",
    "seek_cover",
    "first_aid",
    "medicine",
    "sanity",
    "insight",
    "talk",
    "wait",
    "treatment",
    "development",
    "self_help",
    "psycho_cure",
    "luck_recover",
    "habit_fear",
    "training",
    "economy",
    "background",
    "tome_skim",
    "tome_study",
    "learn_spell",
    "phobia",
    "mania",
    "encounter_start",
    "encounter_next",
}


def test_literal_matches_graph() -> None:
    expect(set(ActKind.__args__) == EXPECTED, f"ActKind 与图不一致: {ActKind.__args__}")


def test_unknown_kind_rejected() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={"name": "种类", "investigator": {"id": "调查员", "hp": 12, "max_hp": 12, "san": 40}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    response = client.post("/api/game/act", json={"kind": "not-a-kind", "session_id": session_id, "llm": False})
    expect(response.status_code == 422, response.text)
    stored = client.get(f"/api/sessions/{session_id}").json()
    expect(stored.get("pending_roll") in (None, {}), stored)
    expect(stored["investigator"]["hp"] == 12, stored["investigator"])


def test_known_kinds_enter() -> None:
    client = TestClient(app)
    skill = client.post("/api/game/act", json={"kind": "skill", "value": 55, "llm": False})
    expect(skill.status_code == 200, skill.text)
    expect(parse_sse(skill.text) == ["pending_roll", "done"], skill.text)
    talk = client.post("/api/game/act", json={"kind": "talk", "text": "你好", "llm": False})
    expect(talk.status_code == 200 and "narration" in parse_sse(talk.text), talk.text)
    cover = client.post(
        "/api/game/act",
        json={"kind": "seek_cover", "actor": {"id": "调查员", "dodge": 40, "hp": 12, "max_hp": 12}, "llm": False},
    )
    expect(cover.status_code == 200 and parse_sse(cover.text) == ["pending_roll", "done"], cover.text)


if __name__ == "__main__":
    test_literal_matches_graph()
    test_unknown_kind_rejected()
    test_known_kinds_enter()
    print("act kind ok")
