"""战技。对照 keeper/06 第 6.3 节与附录战技摘要。成功不另造伤害。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient

from app.graph.game import run_turn
from app.main import app
from app.rules.combat import maneuver_dice_budget, resolve_maneuver
from app.rules.dice import select_bonus_penalty


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def person(name: str, fight: int, build: int, *, hp: int = 12, damage: str = "1D3", auto: bool = False, dodge: int = 25) -> dict:
    return {
        "id": name,
        "fight": fight,
        "dodge": dodge,
        "build": build,
        "hp": hp,
        "max_hp": 20,
        "con": 50,
        "damage": damage,
        "db": {"dice": 1, "sides": 4, "flat": 0} if damage == "1D4" else {"dice": 0, "sides": 0, "flat": 0},
        "auto": auto,
    }


def main() -> None:
    harvey = select_bonus_penalty(2, [1, 2], penalty_dice=1)
    expect(harvey["roll"] == 22, f"哈维的惩罚骰应取 22：{harvey}")
    budget = maneuver_dice_budget({"build": 0}, {"build": 1}, 0, 0)
    expect(budget["possible"] and budget["build_penalty"] == 1 and budget["net"] == -1, budget)
    cancelled = maneuver_dice_budget({"build": 0}, {"build": 1}, 1, 0)
    expect(cancelled["net"] == 0 and cancelled["net_kind"] == "none", cancelled)
    blocked = maneuver_dice_budget({"build": 0}, {"build": 3}, 0, 0)
    expect(blocked["possible"] is False, blocked)

    villain = resolve_maneuver(
        person("哈维", 25, 0),
        person("恶棍", 35, 1, damage="1D4", auto=True),
        "反击",
        "拖拽",
        attacker_roll=22,
        defender_roll=3,
        queue=[2, 4],
    )
    expect(villain["winner"] == "defender" and villain["damage"] == 6, villain)
    expect(villain["maneuver_result"]["applied"] is False, villain["maneuver_result"])
    expect(villain["attacker"]["hp"] == 6 and villain["defender"]["hp"] == 12, "反击伤害应打在发动方身上")
    expect(villain["maximized"] is False, "反击不取极限伤害")

    impossible = resolve_maneuver(person("人", 80, 0), person("巨物", 40, 3), "闪避", "击倒")
    expect(impossible["pending"] is None and impossible["possible"] is False and impossible["damage"] == 0, impossible)
    expect(impossible["defender"]["hp"] == 12 and impossible["defender"].get("prone") is not True, "体格不够时不能击倒")

    disarm = resolve_maneuver(
        person("夺刀", 60, 1),
        person("持刀", 30, 1),
        "闪避",
        "缴械",
        attacker_roll=20,
        defender_roll=80,
    )
    expect(disarm["maneuver_result"]["applied"] is True and disarm["defender"]["disarmed"] is True, disarm["maneuver_result"])
    expect(disarm["damage"] == 0 and disarm["defender"]["hp"] == 12 and disarm["attacker"]["hp"] == 12, "缴械不应改生命")

    tie = resolve_maneuver(person("甲", 50, 0), person("乙", 50, 0), "反击", "击倒", attacker_roll=40, defender_roll=40)
    expect(tie["winner"] == "attacker" and tie["defender"].get("prone") is True and tie["damage"] == 0, tie["winner"])

    dodge_tie = resolve_maneuver(
        person("甲", 50, 0),
        person("乙", 50, 0, dodge=50),
        "闪避",
        "击倒",
        attacker_roll=40,
        defender_roll=40,
    )
    expect(dodge_tie["winner"] is None and dodge_tie["defender"].get("prone") is not True, dodge_tie)

    both_fail = resolve_maneuver(person("甲", 40, 0), person("乙", 40, 0), "反击", "抱摔", attacker_roll=90, defender_roll=95)
    expect(both_fail["winner"] is None and both_fail["damage"] == 0 and both_fail["defender"].get("restrained") is not True, both_fail)

    counter = resolve_maneuver(
        person("甲", 40, 0),
        person("乙", 70, 0),
        "战技",
        "拖拽",
        attacker_roll=80,
        defender_roll=20,
        defender_effect="缴械",
    )
    expect(counter["winner"] == "defender" and counter["damage"] == 0 and counter["attacker"]["disarmed"] is True, counter)
    expect(counter["defender"].get("moved") is not True, "失败方的拖拽不应生效")

    unsupported = resolve_maneuver(person("甲", 80, 1), person("乙", 20, 1), "无", "撞落", attacker_roll=10)
    expect(unsupported["attacker_level"] == "极难成功" and unsupported["maneuver_result"]["applied"] is False, unsupported)
    expect("撞落" in unsupported["maneuver_result"]["unsupported"] and unsupported["defender"]["hp"] == 12, unsupported["maneuver_result"])

    waiting = resolve_maneuver(person("甲", 40, 0), person("乙", 40, 2), "闪避", "抱摔")
    expect(waiting["pending"]["net_kind"] == "penalty" and waiting["pending"]["build_penalty"] == 2, waiting["pending"])

    client = TestClient(app)
    api = client.post(
        "/api/rules/combat/maneuver",
        json={
            "attacker": person("夺刀", 60, 1),
            "defender": person("持刀", 30, 1),
            "response": "闪避",
            "effect": "缴械",
            "attacker_roll": 20,
            "defender_roll": 80,
        },
    )
    expect(api.status_code == 200 and api.json()["defender"]["disarmed"] is True and api.json()["damage"] == 0, api.text)
    missing = client.get("/api/rules/combat/maneuver")
    expect(missing.status_code == 405, missing.status_code)

    pending = run_turn(
        {"kind": "maneuver", "effect": "击倒", "response": "闪避", "attacker": person("甲", 40, 0), "defender": person("乙", 40, 1, auto=True)}
    )
    expect(pending["pending"]["kind"] == "战技" and pending["pending"]["net"] == -1, pending["pending"])
    expect("narration" not in [item["event"] for item in pending["events"]], pending["events"])
    finished = run_turn(
        {
            "kind": "maneuver",
            "effect": "击倒",
            "response": "闪避",
            "attacker": person("甲", 40, 0),
            "defender": person("乙", 40, 0, auto=True),
            "click": True,
            "seed": 4,
        }
    )
    expect(finished["resolution"]["pending"] is None, finished)
    expect("narration" in [item["event"] for item in finished["events"]] or finished["resolution"].get("possible") is False, finished["events"])

    print("maneuver ok")


if __name__ == "__main__":
    main()
