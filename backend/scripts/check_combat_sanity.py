"""战斗与理智自检。

对照 keeper/06 与 keeper/08。玩家检定缺出目时必须暂停；
伤害骰、敌人攻击骰、濒死体质检定由引擎掷。
"""
import random
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.combat import (  # noqa: E402
    apply_damage,
    end_round,
    finish_helpless,
    resolve_first_aid,
    resolve_medicine,
    resolve_melee,
    resolve_seek_cover,
    resolve_shot,
    turn_order,
)
from app.rules.sanity import resolve_insanity_insight, resolve_sanity  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def person(**overrides) -> dict:
    base = {
        "id": "x",
        "dex": 50,
        "hp": 15,
        "max_hp": 15,
        "con": 50,
        "fight": 25,
        "dodge": 27,
        "shoot": 40,
        "first_aid": 40,
        "medicine": 40,
        "damage": "1D3",
        "db": {"dice": 0, "sides": 0, "flat": 0},
        "armor": 0,
        "impaling": False,
        "auto": False,
        "firearm_ready": False,
        "major_wound": False,
        "dying": False,
        "unconscious": False,
        "dead": False,
        "prone": False,
        "stabilized": False,
        "first_aid_used": False,
    }
    base.update(overrides)
    return base


def check_order() -> None:
    bill = person(id="bill", dex=60, fight=40)
    harvey = person(id="harvey", dex=55, fight=25)
    cultist = person(id="cultist", dex=55, fight=70)
    gun = person(id="gun", dex=55, fight=25, firearm_ready=True)
    order = turn_order([harvey, cultist, bill, gun])
    expect(order == ["gun", "bill", "cultist", "harvey"], f"行动顺序不对: {order}")


def check_billch_examples() -> None:
    bill = person(id="bill", dex=60, fight=40, dodge=30, damage="1D3", db={"dice": 1, "sides": 4, "flat": 0}, auto=True, hp=12)
    harvey = person(id="harvey", dex=55, fight=25, dodge=27, damage="1D3", hp=15, max_hp=15)
    pending = resolve_melee(bill, harvey, "闪避", attacker_roll=4, defender_roll=None, queue=[])
    expect(pending["pending"]["side"] == "defender" and pending["pending"]["kind"] == "闪避", f"玩家闪避应暂停: {pending}")
    struck = resolve_melee(bill, harvey, "闪避", attacker_roll=4, defender_roll=25, queue=[])
    expect(struck["hit"] is True and struck["damage"] == 7, f"极难拳击应造成 7 点: {struck}")
    expect(struck["defender"]["hp"] == 8 and struck["defender"]["major_wound"] is False, "7 点对 15 点生命是轻伤")
    punch = resolve_melee(
        harvey,
        bill,
        "反击",
        attacker_roll=25,
        defender_roll=23,
        queue=[2],
    )
    expect(punch["winner"] == "attacker" and punch["damage"] == 2, f"反击平手应算攻击方命中: {punch}")
    expect(punch["maximized"] is False, "常规成功不应取最大伤害")


def check_opposed_edges() -> None:
    attacker = person(id="a", fight=40, damage="1D3", db={"dice": 1, "sides": 4, "flat": 0})
    defender = person(id="d", fight=40, dodge=40, hp=20, max_hp=20)
    tie_dodge = resolve_melee(attacker, defender, "闪避", attacker_roll=40, defender_roll=40, queue=[1, 1])
    expect(tie_dodge["hit"] is False, "闪避平手应躲开")
    both_fail = resolve_melee(attacker, defender, "反击", attacker_roll=96, defender_roll=96, queue=[1])
    expect(both_fail["hit"] is False, "双方失败不应造成伤害")
    counter = resolve_melee(
        attacker,
        person(id="d2", fight=50, damage="1D3", db={"dice": 1, "sides": 4, "flat": 0}, auto=True),
        "反击",
        attacker_roll=80,
        defender_roll=5,
        queue=[1, 1],
    )
    expect(counter["winner"] == "defender" and counter["maximized"] is False and counter["damage"] == 2, f"反击的极难成功不取最大伤害: {counter}")
    plain = person(id="plain", fight=40, damage="1D3")
    surprise_miss = resolve_melee(plain, defender, "无", attacker_roll=100, queue=[])
    expect(surprise_miss["hit"] is False, "无法防御时只有大失败失手")
    surprise_hit = resolve_melee(plain, defender, "无", attacker_roll=90, queue=[2])
    expect(surprise_hit["hit"] is True and surprise_hit["damage"] == 2, f"无法防御时失败仍然命中: {surprise_hit}")
    knife = person(id="k", fight=40, damage="1D4", db={"dice": 1, "sides": 4, "flat": 0}, impaling=True)
    impale = resolve_melee(knife, defender, "无", attacker_roll=1, queue=[1])
    expect(impale["damage"] == 9 and impale["maximized"] is True, f"贯穿极限伤害应为 1D4+8: {impale}")


def check_armor_and_wounds() -> None:
    deep = person(id="deep", hp=11, max_hp=11, armor=1)
    hit = apply_damage(deep, 5, queue=[])
    expect(hit["hp"] == 7 and hit["last_damage"] == 4, f"护甲应先减伤害: {hit}")
    harvey = person(id="harvey", hp=15, max_hp=15, con=70)
    major = apply_damage(harvey, 8, queue=[20])
    expect(major["major_wound"] is True and major["prone"] is True and major["unconscious"] is False and major["hp"] == 7, f"重伤且体质成功应保持清醒: {major}")
    faint = apply_damage(harvey, 8, queue=[90])
    expect(faint["unconscious"] is True and faint["dying"] is False, "重伤且体质失败应昏迷")
    slain = apply_damage(harvey, 16, queue=[])
    expect(slain["dead"] is True and slain["hp"] == 0, "伤害大于最大生命值即死")
    exact = apply_damage(harvey, 15, queue=[])
    expect(exact["dead"] is False and exact["dying"] is True and exact["hp"] == 0, "恰好等于最大生命值是重伤濒死，不是即死")
    bruised = person(id="bruised", hp=15, max_hp=15)
    for amount in (4, 6, 7):
        bruised = apply_damage(bruised, amount, queue=[])
    expect(bruised["hp"] == 0 and bruised["dying"] is False and bruised["unconscious"] is True and bruised["dead"] is False, f"轻伤打到 0 只昏迷: {bruised}")


def check_dying_and_first_aid() -> None:
    harvey = person(id="harvey", hp=0, max_hp=15, con=40, major_wound=True, dying=True, unconscious=True, dying_round=1)
    still = end_round([harvey], 1, queue=[100])
    expect(still[0]["dead"] is False, "倒下的那一轮结束时还不做体质维持")
    dead = end_round(still, 2, queue=[100])
    expect(dead[0]["dead"] is True, "下一轮结束时体质失败应死亡")
    living = person(id="living", hp=0, max_hp=15, con=40, major_wound=True, dying=True, unconscious=True, dying_round=1)
    held = end_round([living], 2, queue=[20])
    expect(held[0]["dead"] is False and held[0]["dying"] is True, "体质成功应再活一轮")
    medic = person(id="medic", first_aid=40, auto=False)
    pending = resolve_first_aid(medic, held[0], roll=None, queue=[])
    expect(pending["pending"]["kind"] == "急救", "玩家急救应暂停")
    saved = resolve_first_aid(medic, held[0], roll=30, queue=[])
    expect(saved["success"] is True and saved["target"]["hp"] == 1 and saved["target"]["dying"] is False and saved["target"]["stabilized"] is True, f"急救应稳定且不反击: {saved}")
    expect("attack" not in saved, "急救成功不应生成攻击")
    blocked = resolve_medicine(medic, held[0], roll=None, queue=[])
    expect(blocked["success"] is False and blocked["pending"] is None, "未稳定的濒死不能直接医学治疗")
    healed = resolve_medicine(medic, saved["target"], roll=20, queue=[2])
    expect(healed["target"]["hp"] == 3 and healed["target"]["stabilized"] is False and healed["target"]["dying"] is False, f"稳定后医学应回复 1D3: {healed}")
    finished = finish_helpless(person(id="down", unconscious=True, hp=0))
    expect(finished["dead"] is True, "对昏迷者的致命处置应当成功")


def check_shot_waits() -> None:
    shooter = person(id="shooter", shoot=50, damage="1D10", auto=False)
    target = person(id="target", hp=12, max_hp=12, armor=0)
    pending = resolve_shot(shooter, target, "常规", roll=None, queue=[])
    expect(pending["pending"]["kind"] == "射击" and pending["pending"]["value"] == 50, f"玩家射击应暂停: {pending}")
    missed = resolve_shot(shooter, target, "常规", roll=80, queue=[8])
    expect(missed["hit"] is False and missed["defender"]["hp"] == 12, "射击失败不造成伤害")
    hit = resolve_shot(
        person(id="s2", shoot=60, damage="1D10", impaling=True, auto=True),
        target,
        "极难",
        roll=1,
        queue=[3],
    )
    expect(hit["hit"] is True and hit["damage"] == 13, f"超射程只有大成功贯穿: {hit}")
    hidden = resolve_shot(person(id="s", shoot=50, auto=False), person(id="t"), roll=None, half_hidden=True)
    expect(hidden["pending"]["penalty_dice"] == 1 and hidden["pending"]["net"] == -1 and hidden["pending"]["escalations"] == 0, hidden["pending"])


def check_cover() -> None:
    actor = person(id="diver", dodge=50, hp=12, max_hp=12)
    waiting = resolve_seek_cover(actor, roll=None)
    expect(waiting["pending"]["kind"] == "寻找掩体" and waiting["pending"]["value"] == 50, waiting)
    expect(actor["hp"] == 12, "寻找掩体不应改调用方生命")
    found = resolve_seek_cover(actor, roll=40)
    expect(found["success"] is True and found["cover_penalty_on_shooter"] is True, found)
    expect(found["lose_next_attack"] is True and found["lose_all_attacks"] is False and found["attacks_lost"] == 1, found)
    expect(found["actor"]["hp"] == 12, found["actor"])
    missed = resolve_seek_cover(actor, roll=90, already_attacked_this_round=True)
    expect(missed["success"] is False and missed["cover_penalty_on_shooter"] is False and missed["lose_next_attack"] is True, missed)
    many = resolve_seek_cover(actor, roll=40, attacks_per_round=3)
    expect(many["lose_all_attacks"] is True and many["attacks_lost"] == 3, many)
    client = TestClient(app)
    api = client.post("/api/rules/combat/seek-cover", json={"actor": actor, "roll": 40, "attacks_per_round": 2})
    body = api.json()
    expect(api.status_code == 200 and body["lose_all_attacks"] is True and body["actor"]["hp"] == 12, api.text)


def check_sanity() -> None:
    pending = resolve_sanity(current=45, maximum=99, success="0", failure="1D6", roll=None, auto=False, queue=[])
    expect(pending["pending"]["kind"] == "理智", "玩家理智检定应暂停")
    ghoul = resolve_sanity(current=45, maximum=99, success="0", failure="1D6", roll=83, queue=[4])
    expect(ghoul["loss"] == 4 and ghoul["san"] == 41 and ghoul["temporary_gate"] is False, f"食尸鬼例子: {ghoul}")
    fumble = resolve_sanity(current=45, maximum=99, success="0", failure="1D6", roll=100, queue=[1])
    expect(fumble["loss"] == 6 and fumble["temporary_gate"] is True and fumble["san"] == 39, f"大失败应失最大理智: {fumble}")
    success = resolve_sanity(current=60, maximum=99, success="1", failure="1D4+1", roll=20, queue=[])
    expect(success["loss"] == 1 and success["temporary_gate"] is False, "成功损失取斜线左侧")
    burst = resolve_sanity(current=60, maximum=99, success="1", failure="1D4+1", roll=90, queue=[4], day_start=50, lost_today=6)
    expect(burst["loss"] == 5 and burst["temporary_gate"] is True and burst["indefinite"] is True, f"5 点门槛与一日五分之一: {burst}")
    zero = resolve_sanity(current=3, maximum=99, success="0", failure="1D6", roll=80, queue=[6])
    expect(zero["san"] == 0 and zero["permanent"] is True, "理智归零是永久性疯狂")
    aware = resolve_insanity_insight(70, 20, queue=[7, 4, 1])
    expect(aware["temporary_insanity"] is True and aware["hours"] == 7, "智力检定成功才会临时疯狂")
    expect(aware["bout_rounds"] == 4 and aware["symptom_roll"] == 1 and aware["symptom_id"] == "失忆", aware)
    expect(aware["needs_phobia_roll"] is False and aware["needs_mania_roll"] is False, aware)
    fear = resolve_insanity_insight(70, 20, queue=[2, 3, 9])
    expect(fear["symptom_id"] == "恐惧" and fear["needs_phobia_roll"] is True and "phobia_roll" not in fear, fear)
    mania = resolve_insanity_insight(70, 20, queue=[2, 10, 10])
    expect(mania["bout_rounds"] == 10 and mania["symptom_id"] == "躁狂" and mania["needs_mania_roll"] is True, mania)
    leftover = [3]
    suppressed = resolve_insanity_insight(70, 90, queue=leftover)
    expect(suppressed["temporary_insanity"] is False and suppressed["suppressed"] is True, "智力检定失败则压抑记忆")
    expect(suppressed["hours"] is None and suppressed["bout_rounds"] is None and suppressed["symptom_id"] is None, suppressed)
    expect(leftover == [3], "失败不应消耗扣轮或症状骰")
    waiting_mind = resolve_insanity_insight(70, None)
    expect(waiting_mind["pending"]["kind"] == "智力" and waiting_mind["bout_rounds"] is None, waiting_mind)


def check_api() -> None:
    client = TestClient(app)
    melee = client.post(
        "/api/rules/combat/melee",
        json={
            "attacker": person(id="a", fight=25, damage="2"),
            "defender": person(id="d", fight=40, auto=True, hp=10),
            "response": "反击",
        },
    )
    expect(melee.status_code == 200 and melee.json()["pending"]["kind"] == "攻击", melee.text)
    done = client.post(
        "/api/rules/combat/melee",
        json={
            "attacker": person(id="a", fight=25, damage="2"),
            "defender": person(id="d", fight=40, auto=True, hp=10, armor=1),
            "response": "无",
            "attacker_roll": 40,
        },
    )
    body = done.json()
    expect(done.status_code == 200 and body["damage"] == 1 and body["defender"]["hp"] == 9, done.text)
    san = client.post(
        "/api/rules/sanity",
        json={"current": 45, "maximum": 99, "success": "0", "failure": "4", "roll": 83},
    )
    expect(san.status_code == 200 and san.json()["san"] == 41 and san.json()["loss"] == 4, san.text)


def main() -> None:
    random.Random(0)
    check_order()
    check_billch_examples()
    check_opposed_edges()
    check_armor_and_wounds()
    check_dying_and_first_aid()
    check_shot_waits()
    check_cover()
    check_sanity()
    check_api()
    print("combat sanity ok")


if __name__ == "__main__":
    main()
