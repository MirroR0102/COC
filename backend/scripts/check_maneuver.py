"""战技。对照 keeper/06 第 6.3 节与附录战技摘要。成功不另造伤害。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient

from app.graph.game import run_turn
from app.main import app
from app.rules.combat import fall_damage_formula, maneuver_dice_budget, outnumbered_bonus, resolve_maneuver, resolve_melee, resolve_shot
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

    knocked = resolve_maneuver(person("甲", 80, 1), person("乙", 20, 1), "无", "撞落", attacker_roll=10)
    expect(knocked["attacker_level"] == "极难成功" and knocked["maneuver_result"]["applied"] is True, knocked)
    expect(knocked["defender"]["knocked_off"] is True and knocked["damage"] == 0 and knocked["defender"]["hp"] == 12, knocked)
    expect(knocked["maneuver_result"]["unsupported"] == [], knocked["maneuver_result"]["unsupported"])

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

    expect(outnumbered_bonus(1, 1, False) == 1, "已闪避一次应给近战奖励")
    expect(outnumbered_bonus(0, 1, False) == 0 and outnumbered_bonus(2, 3, False) == 0, "防御次数不够不加")
    expect(outnumbered_bonus(3, 3, False) == 1 and outnumbered_bonus(5, 1, True) == 0, "多攻达标才加，免疫不加")
    rewarded = resolve_melee(person("甲", 40, 0), person("乙", 40, 0), "无", attacker_roll=50, defenses_used_this_round=1)
    expect(rewarded["outnumbered_bonus"] == 1 and rewarded["net"] == 1 and rewarded["net_kind"] == "bonus", rewarded)
    untouched = resolve_melee(person("甲", 40, 0), person("乙", 40, 0), "无", attacker_roll=50)
    expect(untouched["outnumbered_bonus"] == 0 and untouched["net"] == 0, untouched)
    immune = resolve_melee(
        person("甲", 40, 0),
        person("乙", 40, 0),
        "无",
        attacker_roll=50,
        defenses_used_this_round=4,
        immune_outnumbered=True,
    )
    expect(immune["outnumbered_bonus"] == 0 and immune["net"] == 0, immune)
    maneuver_bonus = resolve_maneuver(
        person("甲", 50, 0),
        person("乙", 20, 0),
        "无",
        "缴械",
        attacker_roll=40,
        defenses_used_this_round=1,
    )
    expect(maneuver_bonus["maneuver_result"]["outnumbered_bonus"] == 1 and maneuver_bonus["maneuver_result"]["net"] == 1, maneuver_bonus)
    expect("寡不敌众" not in maneuver_bonus["maneuver_result"]["unsupported"], maneuver_bonus["maneuver_result"]["unsupported"])
    shot = resolve_shot(
        {"id": "枪", "shoot": 40, "damage": "1D3", "hp": 10, "max_hp": 10, "auto": True, "impaling": False},
        {"id": "靶", "hp": 10, "max_hp": 10, "armor": 0, "con": 50},
        roll=80,
    )
    expect(shot["net"] == 0 and "outnumbered_bonus" not in shot, shot)

    expect(fall_damage_formula(10, "淤泥") == "1D3", fall_damage_formula(10, "淤泥"))
    expect(fall_damage_formula(20, "草地") == "2D6", fall_damage_formula(20, "草地"))
    expect(fall_damage_formula(10, "水泥") == "1D10" and fall_damage_formula(20, "concrete") == "2D10", "水泥段落不对")
    expect(fall_damage_formula(25, "水泥") == "2D10" and fall_damage_formula(9, "水泥") == "0", "不足 10 英尺或 25 英尺合成不对")

    marked = resolve_maneuver(person("甲", 60, 0), person("乙", 30, 0), "无", "持续劣势", attacker_roll=30)
    expect(marked["maneuver_result"]["applied"] is True and marked["damage"] == 0 and marked["defender"]["hp"] == 12, marked)
    expect(marked["defender"]["disadvantaged"] is True and marked["maneuver_result"]["disadvantage_mode"] == "penalty_on_target", marked)
    allied = resolve_maneuver(
        person("甲", 60, 0),
        person("乙", 30, 0),
        "无",
        "持续劣势",
        attacker_roll=30,
        disadvantage_mode="bonus_vs_target",
    )
    expect(allied["defender"]["disadvantage_mode"] == "bonus_vs_target" and allied["defender"]["hp"] == 12, allied)
    legacy = resolve_maneuver(person("甲", 60, 0), person("乙", 30, 0), "无", "持续伤害", attacker_roll=30)
    expect(legacy["maneuver_result"]["effect"] == "持续劣势" and "旧名" in legacy["maneuver_result"]["reason"], legacy["maneuver_result"])
    expect("持续伤害" not in legacy["maneuver_result"]["unsupported"] and legacy["defender"]["hp"] == 12, legacy)

    fallen = resolve_maneuver(
        person("甲", 60, 0),
        person("乙", 30, 0, hp=12),
        "无",
        "撞落",
        attacker_roll=30,
        fall_feet=20,
        fall_surface="水泥",
        queue=[3, 4],
    )
    expect(fallen["maneuver_result"]["fall_formula"] == "2D10" and fallen["damage"] == 7, fallen)
    expect(fallen["defender"]["hp"] == 5 and fallen["defender"]["knocked_off"] is True, fallen["defender"])
    window = resolve_maneuver(
        person("甲", 60, 0),
        person("乙", 30, 0, hp=12),
        "无",
        "推出窗外",
        attacker_roll=30,
        fall_feet=10,
        fall_surface="草地",
        queue=[4],
    )
    expect(window["maneuver_result"]["effect"] == "推出窗外" and window["maneuver_result"]["fall_formula"] == "1D6", window["maneuver_result"])
    expect(window["damage"] == 4 and window["defender"]["hp"] == 8 and window["defender"]["through_window"] is True, window["defender"])

    victim = person("乙", 30, 0)
    victim["str"] = 40
    drained = resolve_maneuver(
        person("甲", 60, 0),
        victim,
        "无",
        "吸取属性",
        attacker_roll=30,
        drain_characteristic="STR",
        drain_formula="1D10",
        queue=[6],
    )
    expect(drained["maneuver_result"]["applied"] is True and drained["maneuver_result"]["drained"] == 6, drained["maneuver_result"])
    expect(drained["defender"]["str"] == 34 and drained["defender"]["hp"] == 12 and drained["damage"] == 0, drained["defender"])
    waiting_drain = resolve_maneuver(
        person("甲", 60, 0),
        person("乙", 30, 0),
        "无",
        "吸取属性",
        drain_characteristic="CON",
        drain_formula="1D3",
    )
    expect(waiting_drain["pending"]["kind"] == "战技" and waiting_drain.get("narration", "") == "", waiting_drain)

    attacker = person("甲", 60, 0)
    attacker["pow"] = 50
    resistant = person("乙", 30, 0)
    resistant["pow"] = 50
    resistant["str"] = 40
    resisted = resolve_maneuver(
        attacker,
        resistant,
        "无",
        "吸取属性",
        attacker_roll=30,
        drain_characteristic="STR",
        drain_formula="1D10",
        opposed_pow=True,
        attacker_pow_roll=80,
        defender_pow_roll=30,
        queue=[6],
    )
    expect(resisted["maneuver_result"]["applied"] is False and resisted["defender"]["str"] == 40, resisted["maneuver_result"])
    expect(resisted["defender"]["hp"] == 12, resisted["defender"])

    client_effect = client.post(
        "/api/rules/combat/maneuver",
        json={
            "attacker": person("甲", 60, 0),
            "defender": person("乙", 30, 0),
            "response": "无",
            "effect": "持续劣势",
            "attacker_roll": 30,
            "disadvantage_mode": "bonus_vs_target",
        },
    )
    posted = client_effect.json()
    expect(client_effect.status_code == 200 and posted["maneuver_result"]["applied"] is True, client_effect.text)
    expect(posted["defender"]["disadvantaged"] is True and posted["damage"] == 0, posted)

    print("maneuver ok")


if __name__ == "__main__":
    main()
