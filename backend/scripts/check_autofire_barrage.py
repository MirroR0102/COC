"""全自动弹幕分组、半中全中、换目标浪费弹和故障停火。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.combat import (  # noqa: E402
    autofire_burst_capacity,
    plan_autofire_barrages,
    resolve_autofire,
    resolve_barrage_group,
    resolve_shot,
)
from app.rules.dice import cap_penalty_escalate_difficulty  # noqa: E402


def expect(condition: bool, message) -> None:
    if not condition:
        raise SystemExit(message)


def person(**overrides) -> dict:
    base = {
        "id": "shooter",
        "shoot": 63,
        "hp": 20,
        "max_hp": 40,
        "damage": "1",
        "armor": 0,
        "con": 50,
        "auto": False,
        "impaling": True,
    }
    base.update(overrides)
    return base


def main() -> None:
    expect(autofire_burst_capacity(47) == 4, autofire_burst_capacity(47))
    expect(autofire_burst_capacity(63) == 6, autofire_burst_capacity(63))
    expect(autofire_burst_capacity(20) == 3 and autofire_burst_capacity(40) == 4, "下限或 40 不对")

    short = plan_autofire_barrages(90, [{"id": "甲"}], mode="short_burst", burst_size=2)
    expect(short["capacity"] == 9 and short["groups"][0]["bullets"] == 2 and short["ammo_spent"] == 2, short)
    expect(plan_autofire_barrages(5, [{"id": "甲"}], mode="short_burst", burst_size=3)["groups"][0]["bullets"] == 3, "短点射不看技能")

    saved = plan_autofire_barrages(63, [{"id": "甲", "bullets": 4}])
    expect(saved["capacity"] == 6 and len(saved["groups"]) == 1 and saved["groups"][0]["bullets"] == 4, saved)

    spray = plan_autofire_barrages(63, [{"id": "甲", "bullets": 24}])
    expect([group["accumulated_penalty"] for group in spray["groups"]] == [0, 1, 2, 3], spray)
    expect([group["bullets"] for group in spray["groups"]] == [6, 6, 6, 6], spray)
    expect(spray["wasted_ammo"] == 0 and spray["ammo_spent"] == 24, spray)

    trio = plan_autofire_barrages(
        40,
        [
            {"id": "哈维", "bullets": 4},
            {"id": "西塞", "bullets": 4, "gap": 3},
            {"id": "罗杰", "bullets": 4, "gap": 3},
        ],
    )
    expect([group["accumulated_penalty"] for group in trio["groups"]] == [0, 1, 2], trio)
    expect([group["bullets"] for group in trio["groups"]] == [4, 4, 4], trio)
    expect(trio["wasted_ammo"] == 6 and trio["ammo_spent"] == 18, trio)
    expect(all(group["wasted_before"] in {0, 3} for group in trio["groups"]), trio)

    clipped = plan_autofire_barrages(40, [{"id": "甲", "bullets": 12}], magazine=10)
    expect([group["bullets"] for group in clipped["groups"]] == [4, 4, 2], clipped)
    expect(clipped["ammo_spent"] == 10 and clipped["truncated"] is True and clipped["magazine_left"] == 0, clipped)

    volley = resolve_autofire(
        person(),
        [person(id="甲", hp=30, max_hp=40)],
        bullets_per_target=24,
        rolls=[40, 40, 40, 40],
    )
    expect([group["difficulty"] for group in volley["groups"]] == ["常规", "常规", "常规", "困难"], volley["groups"])
    expect([group["penalty_dice"] for group in volley["groups"]] == [0, 1, 2, 2], volley["groups"])
    expect([group["escalations"] for group in volley["groups"]] == [0, 0, 0, 1], volley["groups"])
    expect(volley["groups"][3]["accumulated_penalty"] == 3, volley["groups"][3])
    fourth = cap_penalty_escalate_difficulty("常规", 0, 3)
    expect(fourth["difficulty"] == "困难" and fourth["penalty_dice"] == 2, fourth)

    half = resolve_barrage_group(person(shoot=80), person(id="甲", hp=20, max_hp=40, armor=1), bullets=4, roll=50)
    expect(half["level"] == "常规成功" and half["hits"] == 2 and half["impales"] == 0, half)
    expect(half["damage"] == 0 and half["target"]["hp"] == 20, half)
    # 伤害式是常数 1，护甲 1，每发减完为 0。若先把两发加总再减甲，会剩 1。

    extreme = resolve_barrage_group(
        person(shoot=80, damage="1D6"),
        person(id="甲", hp=80, max_hp=80),
        bullets=4,
        roll=10,
        queue=[2, 3, 1, 2],
    )
    expect(extreme["level"] == "极难成功" and extreme["hits"] == 4 and extreme["impales"] == 2, extreme)
    expect(extreme["bullet_damage"] == [8, 9, 1, 2] and extreme["damage"] == 20, extreme)
    expect(extreme["target"]["hp"] == 60, extreme["target"])

    hard = resolve_barrage_group(person(shoot=40, damage="1D10"), person(id="甲", hp=20, max_hp=40), bullets=4, roll=12, difficulty="困难")
    expect(hard["level"] == "困难成功" and hard["hits"] == 2 and hard["impales"] == 0, hard)

    no_impale = resolve_barrage_group(
        person(shoot=50, damage="1"),
        person(id="甲", hp=20, max_hp=40),
        bullets=4,
        roll=8,
        difficulty="极难",
    )
    expect(no_impale["level"] == "极难成功" and no_impale["hits"] == 4 and no_impale["impales"] == 0 and no_impale["damage"] == 4, no_impale)

    covered = resolve_autofire(
        person(shoot=40, damage="1"),
        [
            person(id="甲", bullets=4),
            person(id="乙", bullets=4),
            person(id="丙", bullets=4, half_hidden=True),
        ],
        rolls=[90, 90, 90],
    )
    expect(covered["groups"][2]["accumulated_penalty"] == 2, covered["groups"][2])
    expect(covered["groups"][2]["difficulty"] == "困难" and covered["groups"][2]["penalty_dice"] == 2 and covered["groups"][2]["escalations"] == 1, covered["groups"][2])
    expect(covered["groups"][2]["hit"] is False and covered["targets"][2]["hp"] == 20, covered["targets"][2])

    jammed = resolve_autofire(
        person(shoot=40),
        [person(id="甲", bullets=4), person(id="乙", bullets=4, gap=3, hp=20)],
        malfunction=80,
        fault_kind="卡壳",
        rolls=[30, 90],
        queue=[4],
    )
    expect(len(jammed["groups"]) == 2 and jammed["stopped"] is True and jammed["malfunctioned"] is True, jammed)
    expect(jammed["groups"][1]["fired"] is False and jammed["groups"][1]["hits"] == 0 and jammed["jam_rounds"] == 4, jammed["groups"][1])
    expect(jammed["needs_repair"] is True and jammed["ammo_spent"] == 7 and jammed["wasted_ammo"] == 3, jammed)
    expect(jammed["targets"][1]["hp"] == 20, jammed["targets"][1])

    dud = resolve_barrage_group(person(shoot=40), person(id="甲"), bullets=3, roll=96, malfunction=96, fault_kind="哑弹", queue=[2])
    expect(dud["malfunctioned"] is True and dud["jam_rounds"] == 0 and dud["fumble"] is True and dud["fired"] is False, dud)

    both = resolve_barrage_group(person(shoot=96), person(id="甲", hp=12), bullets=3, roll=90, malfunction=90)
    expect(both["level"] == "常规成功" and both["malfunctioned"] is True and both["hits"] == 0 and both["target"]["hp"] == 12, both)

    waiting = resolve_autofire(person(auto=False), [person(id="甲", bullets=4, hp=11)], queue=[1, 1])
    expect(waiting["pending"]["kind"] == "弹幕" and waiting["groups"] == [] and waiting["ammo_spent"] == 0, waiting)
    expect(waiting["targets"][0]["hp"] == 11, waiting["targets"])

    plain = resolve_shot(person(auto=True, shoot=50), person(id="甲", hp=10, max_hp=10), "常规", roll=40)
    expect(plain["hit"] is True and plain["difficulty"] == "常规" and "malfunctioned" not in plain, plain)

    client = TestClient(app)
    posted = client.post(
        "/api/rules/combat/autofire",
        json={
            "attacker": person(shoot=40),
            "targets": [
                {"id": "哈维", "hp": 15, "max_hp": 15, "con": 50, "bullets": 4},
                {"id": "西塞", "hp": 14, "max_hp": 14, "con": 50, "bullets": 4, "gap": 3},
                {"id": "罗杰", "hp": 14, "max_hp": 14, "con": 50, "bullets": 4, "gap": 3},
            ],
            "rolls": [70, 70, 70],
        },
    )
    body = posted.json()
    expect(posted.status_code == 200 and len(body["groups"]) == 3 and body["wasted_ammo"] == 6 and body["ammo_spent"] == 18, posted.text)
    expect(body["groups"][0]["hit"] is False and body["pending"] is None, body)

    print("autofire barrage ok")


if __name__ == "__main__":
    main()
