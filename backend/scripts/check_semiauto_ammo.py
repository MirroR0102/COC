"""半自动连射与弹匣。

第 1/2/3 发的累计惩罚是 0/1/2，再交给现有的惩罚封顶。
缺一发出目就停在这一发。弹匣不够就截断。magazine 为空的旧射击不扣弹。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-semiauto-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-semiauto-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import run_turn  # noqa: E402
from app.main import app  # noqa: E402
from app.rules.combat import resolve_semiauto, resolve_shot  # noqa: E402

FEAR = [{"id": "洗澡恐惧症", "summary": "洗澡恐惧症"}]


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def person(name: str, shoot: int = 50) -> dict:
    return {
        "id": name,
        "hp": 12,
        "max_hp": 12,
        "shoot": shoot,
        "damage": "1D3",
        "armor": 0,
        "db": {"dice": 0, "sides": 0, "flat": 0},
        "auto": False,
    }


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    name = ""
    for line in text.splitlines():
        if line.startswith("event: "):
            name = line[7:]
        elif line.startswith("data: ") and name:
            events.append((name, json.loads(line[6:])))
            name = ""
    return events


def check_penalties() -> None:
    done = resolve_semiauto(person("你"), person("对方"), 3, rolls=[90, 90, 90])
    expect(done["pending"] is None and done["shot_count"] == 3, done)
    penalties = [shot["accumulated_penalty"] for shot in done["shots"]]
    expect(penalties == [0, 1, 2], penalties)
    expect(done["shots"][0]["penalty_dice"] == 0 and done["shots"][0]["escalations"] == 0, done["shots"][0])
    expect(done["shots"][1]["penalty_dice"] == 1 and done["shots"][1]["net"] == -1, done["shots"][1])
    expect(done["shots"][2]["penalty_dice"] == 2 and done["shots"][2]["escalations"] == 0, done["shots"][2])
    expect("magazine_left" not in done, "没给弹匣时不应写剩余")
    raised = resolve_semiauto(person("你"), person("对方"), 3, rolls=[90, 90, 90], penalty_dice=1)
    expect(raised["shots"][2]["accumulated_penalty"] == 2 and raised["shots"][2]["escalations"] == 1, raised["shots"][2])
    expect(raised["shots"][2]["penalty_dice"] == 2, raised["shots"][2])


def check_pending() -> None:
    held = resolve_semiauto(person("你"), person("对方"), 3, rolls=[90, None, 90])
    expect(isinstance(held["pending"], dict) and held["pending"]["shot_index"] == 1, held)
    expect(len(held["shots"]) == 1 and held["shots"][0]["accumulated_penalty"] == 0, held)
    expect(held["pending"]["accumulated_penalty"] == 1, held["pending"])
    expect("magazine_left" not in held, "待掷时还不能结清弹匣")
    first = run_turn({"kind": "semiauto", "shots": 3, "attacker": person("你"), "target": person("对方"), "seed": 1})
    expect(first["pending"]["shot_index"] == 0 and first["narration"] == "", first)
    expect([item["event"] for item in first["events"]] == ["pending_roll", "done"], first["events"])
    second = run_turn(
        {
            "kind": "semiauto",
            "shots": 3,
            "attacker": person("你"),
            "target": person("对方"),
            "click": True,
            "rolls": first["pending"]["rolls"],
            "seed": 2,
        }
    )
    expect(second["pending"]["shot_index"] == 1 and second["pending"]["accumulated_penalty"] == 1, second["pending"])
    expect(second["pending"]["penalty_dice"] == 1, second["pending"])
    third = run_turn(
        {
            "kind": "semiauto",
            "shots": 3,
            "attacker": person("你"),
            "target": person("对方"),
            "click": True,
            "rolls": second["pending"]["rolls"],
            "seed": 3,
        }
    )
    expect(third["pending"]["shot_index"] == 2 and third["pending"]["penalty_dice"] == 2, third["pending"])
    fourth = run_turn(
        {
            "kind": "semiauto",
            "shots": 3,
            "attacker": person("你"),
            "target": person("对方"),
            "click": True,
            "rolls": third["pending"]["rolls"],
            "seed": 4,
        }
    )
    expect(fourth["pending"] is None, fourth)
    expect([shot["accumulated_penalty"] for shot in fourth["resolution"]["shots"]] == [0, 1, 2], fourth["resolution"])
    names = [item["event"] for item in fourth["events"]]
    expect(names == ["roll", "vitals", "narration", "done"], names)


def check_truncate() -> None:
    short = resolve_semiauto(person("你"), person("对方"), 3, rolls=[90, 90, 90], magazine=2)
    expect(short["pending"] is None and short["shot_count"] == 2, short)
    expect(short["ammo_spent"] == 2 and short["magazine_left"] == 0 and short["truncated"] is True, short)
    expect(len(short["shots"]) == 2, short)
    empty = resolve_semiauto(person("你"), person("对方"), 2, magazine=0)
    expect(empty["pending"] is None and empty["shot_count"] == 0 and empty["ammo_spent"] == 0 and empty["magazine_left"] == 0, empty)


def check_session() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={"name": "弹匣", "investigator": {"id": "调查员", "name": "调查员", "hp": 12, "max_hp": 12, "san": 60, "magazine": 5}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    waiting = client.post(
        "/api/game/act",
        json={
            "session_id": session_id,
            "llm": False,
            "kind": "semiauto",
            "shots": 2,
            "attacker": person("调查员"),
            "target": person("对方"),
        },
    )
    expect(waiting.status_code == 200, waiting.text)
    held = parse_sse(waiting.text)
    expect([name for name, _ in held] == ["pending_roll", "done"], held)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 5, "待掷不能先扣弹")
    fired = client.post(
        "/api/game/act",
        json={
            "session_id": session_id,
            "llm": False,
            "kind": "semiauto",
            "shots": 3,
            "rolls": [90, 90, 90],
            "attacker": person("调查员"),
            "target": person("对方"),
        },
    )
    expect(fired.status_code == 200, fired.text)
    events = parse_sse(fired.text)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals["ammo_spent"] == 3 and vitals["magazine_left"] == 2, vitals)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 2, "结算后弹匣应减少")
    reloaded = client.put(f"/api/sessions/{session_id}", json={"magazine": 6})
    expect(reloaded.status_code == 200 and reloaded.json()["investigator"]["magazine"] == 6, reloaded.text)
    raised = client.put(f"/api/sessions/{session_id}", json={"investigator": {"hp": 99}})
    expect(raised.status_code == 400, raised.text)
    one = client.post(
        "/api/game/act",
        json={
            "session_id": session_id,
            "llm": False,
            "kind": "shot",
            "roll": 90,
            "attacker": person("调查员"),
            "target": person("对方"),
        },
    )
    expect(one.status_code == 200, one.text)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["magazine"] == 5, "单发应再减 1")
    plain = client.post(
        "/api/sessions",
        json={"name": "旧档", "investigator": {"id": "调查员", "name": "调查员", "hp": 12, "max_hp": 12, "san": 60}},
    )
    plain_id = plain.json()["id"]
    untouched = client.post(
        "/api/game/act",
        json={
            "session_id": plain_id,
            "llm": False,
            "kind": "shot",
            "roll": 90,
            "magazine": 1,
            "attacker": person("调查员"),
            "target": person("对方"),
        },
    )
    expect(untouched.status_code == 200 and "magazine_left" not in untouched.text, untouched.text)
    stored = client.get(f"/api/sessions/{plain_id}").json()["investigator"]
    expect("magazine" not in stored, stored)
    legacy = run_turn({"kind": "shot", "roll": 90, "attacker": person("你"), "target": person("对方")})
    legacy_vitals = next(item["data"] for item in legacy["events"] if item["event"] == "vitals")
    expect("magazine_left" not in legacy_vitals and "ammo_spent" not in legacy_vitals, legacy_vitals)
    same = resolve_shot(person("你"), person("对方"), roll=90)
    expect("magazine_left" not in same and "ammo_spent" not in same, same)


def check_route_and_bout() -> None:
    client = TestClient(app)
    routed = client.post(
        "/api/rules/combat/semiauto",
        json={"attacker": person("你"), "target": person("对方"), "shots": 3, "rolls": [90, 90, 90], "magazine": 2},
    )
    expect(routed.status_code == 200, routed.text)
    body = routed.json()
    expect(body["shot_count"] == 2 and body["ammo_spent"] == 2 and body["magazine_left"] == 0, body)
    try:
        run_turn({"kind": "semiauto", "shots": 2, "bout_rounds": 2, "attacker": person("你"), "target": person("对方")})
    except ValueError as exc:
        expect("无法主动攻击" in str(exc), str(exc))
    else:
        raise SystemExit("发作中的半自动应直接拒绝")
    feared = run_turn(
        {
            "kind": "semiauto",
            "shots": 2,
            "attacker": person("你"),
            "target": person("对方"),
            "phobias": FEAR,
            "underlying_insanity": True,
            "facing_phobia_trigger": True,
        }
    )
    expect(feared["pending"]["shot_index"] == 0 and feared["pending"]["accumulated_penalty"] == 0, feared["pending"])
    expect(feared["pending"]["penalty_dice"] == 1 and feared["pending"]["symptom_penalty"] == 1, feared["pending"])


if __name__ == "__main__":
    check_penalties()
    check_pending()
    check_truncate()
    check_session()
    check_route_and_bout()
    print("semiauto ammo ok")
