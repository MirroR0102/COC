"""恐惧与躁狂的副作用惩罚。

症状惩罚先并入本次 penalty_dice，再走现有净骰、体格惩罚和连射封顶。
恐惧与躁狂同时触发也只加 1 枚。理智和智力不加。不掷骰来决定这枚惩罚。
"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-symptom-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-symptom-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import run_turn  # noqa: E402
from app.main import app  # noqa: E402
from app.rules.symptom_penalty import symptom_penalty_dice  # noqa: E402

FEAR = [{"id": "洗澡恐惧症", "summary": "洗澡恐惧症（Ablutophobia）"}]
MANIA = [{"id": "沐浴癖", "summary": "沐浴癖（Ablutomania）"}]


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def pending(action: dict) -> dict:
    result = run_turn(action)
    expect(result["pending"] is not None, f"应停在待掷：{result}")
    return result["events"][0]["data"]


def person(name: str, fight: int = 50) -> dict:
    return {
        "id": name,
        "fight": fight,
        "dodge": 25,
        "build": 0,
        "hp": 12,
        "max_hp": 12,
        "damage": "1D3",
        "db": {"dice": 0, "sides": 0, "flat": 0},
        "auto": False,
    }


def main() -> None:
    quiet = symptom_penalty_dice(kind="skill")
    expect(quiet["extra_penalty"] == 0 and quiet["reasons"] == [], quiet)
    fear = symptom_penalty_dice(
        kind="skill",
        phobias=FEAR,
        underlying_insanity=True,
        facing_phobia_trigger=True,
    )
    expect(fear["extra_penalty"] == 1, fear)
    exempt = symptom_penalty_dice(
        kind="melee",
        phobias=FEAR,
        underlying_insanity=True,
        facing_phobia_trigger=True,
        phobia_fight_or_flee=True,
    )
    expect(exempt["extra_penalty"] == 0, exempt)
    both = symptom_penalty_dice(
        kind="shot",
        phobias=FEAR,
        manias=MANIA,
        underlying_insanity=True,
        facing_phobia_trigger=True,
        facing_mania_trigger=True,
    )
    expect(both["extra_penalty"] == 1 and len(both["reasons"]) == 3, both)
    sane = symptom_penalty_dice(
        kind="sanity",
        phobias=FEAR,
        underlying_insanity=True,
        facing_phobia_trigger=True,
    )
    expect(sane["extra_penalty"] == 0, sane)

    base = pending({"kind": "skill", "value": 50})
    expect(base.get("penalty_dice", 0) == 0 and "symptom_penalty" not in base, base)
    marked = pending(
        {
            "kind": "skill",
            "value": 50,
            "phobias": FEAR,
            "underlying_insanity": True,
            "facing_phobia_trigger": True,
        }
    )
    expect(marked["penalty_dice"] == 1 and marked["symptom_penalty"] == 1, marked)
    fled = pending(
        {
            "kind": "skill",
            "value": 50,
            "phobias": FEAR,
            "underlying_insanity": True,
            "facing_phobia_trigger": True,
            "phobia_fight_or_flee": True,
        }
    )
    expect(fled.get("penalty_dice", 0) == 0 and "symptom_penalty" not in fled, fled)
    bout = pending(
        {
            "kind": "skill",
            "value": 50,
            "phobias": FEAR,
            "bout_rounds": 2,
            "symptom": "恐惧",
            "facing_phobia_trigger": True,
        }
    )
    expect(bout["penalty_dice"] == 1, bout)
    mania = pending(
        {
            "kind": "skill",
            "value": 50,
            "penalty_dice": 1,
            "manias": MANIA,
            "underlying_insanity": True,
            "facing_mania_trigger": True,
        }
    )
    expect(mania["penalty_dice"] == 2, mania)
    immersed = pending(
        {
            "kind": "skill",
            "value": 50,
            "manias": MANIA,
            "underlying_insanity": True,
            "facing_mania_trigger": True,
            "mania_immersed": True,
        }
    )
    expect(immersed.get("penalty_dice", 0) == 0, immersed)
    insight = run_turn(
        {
            "kind": "sanity",
            "current": 60,
            "success": "0",
            "failure": "1",
            "roll": 10,
            "phobias": FEAR,
            "underlying_insanity": True,
            "facing_phobia_trigger": True,
        }
    )
    blob = str(insight["events"])
    expect("symptom_penalty" not in blob, blob)

    client = TestClient(app)
    melee = client.post(
        "/api/rules/combat/melee",
        json={
            "attacker": person("你"),
            "defender": person("对方", 40),
            "response": "反击",
            "attacker_roll": 40,
            "defender_roll": 80,
            "phobias": FEAR,
            "underlying_insanity": True,
            "facing_phobia_trigger": True,
        },
    )
    expect(melee.status_code == 200, melee.text)
    expect(melee.json()["penalty_dice"] == 1 and melee.json()["symptom_penalty"] == 1, melee.text)
    plain = client.post(
        "/api/rules/combat/melee",
        json={
            "attacker": person("你"),
            "defender": person("对方", 40),
            "response": "反击",
            "attacker_roll": 40,
            "defender_roll": 80,
        },
    )
    expect(plain.status_code == 200 and plain.json().get("penalty_dice", 0) == 0, plain.text)
    expect("symptom_penalty" not in plain.json(), plain.text)

    created = client.post(
        "/api/sessions",
        json={"name": "症状", "investigator": {"id": "调查员", "name": "调查员", "hp": 12, "max_hp": 12, "san": 60}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    learned = client.post(
        "/api/game/act",
        json={
            "session_id": session_id,
            "kind": "insight",
            "intelligence": 80,
            "roll": 1,
            "queue": [1, 2, 9],
            "expand_tables": True,
            "phobia_entry": 1,
            "llm": False,
        },
    )
    expect(learned.status_code == 200, learned.text)
    saved = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(saved["symptom_id"] == "恐惧", saved)
    expect(saved["bout_rounds"] == 2, saved)
    expect(saved["phobias"][0]["id"] == "洗澡恐惧症", saved["phobias"])
    again = client.post(
        "/api/game/act",
        json={"session_id": session_id, "kind": "phobia", "phobia_entry": 1, "llm": False},
    )
    expect(again.status_code == 200, again.text)
    reread = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(len(reread["phobias"]) == 1, reread["phobias"])
    marked_session = client.put(f"/api/sessions/{session_id}", json={"underlying_insanity": True})
    expect(marked_session.status_code == 200, marked_session.text)
    expect(marked_session.json()["investigator"]["underlying_insanity"] is True, marked_session.text)
    expect(marked_session.json()["investigator"]["hp"] == 12, "标记不能改生命")
    print("symptom penalty ok")


if __name__ == "__main__":
    main()
