"""战斗遭遇深化 C：枪械减半、咬住、妖鬼与拜亚基。"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-foes-c-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import run_turn  # noqa: E402
from app.main import app  # noqa: E402
from app.rules.combat import apply_damage, resolve_maneuver, resolve_melee, resolve_shot  # noqa: E402
from app.rules.foes import list_foes, spawn_foe  # noqa: E402
from app.rules.weapons import apply_weapon  # noqa: E402
from app.sessions.store import apply_engine_events  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def victim(**extra: object) -> dict:
    body = {
        "id": "哈维",
        "hp": 12,
        "max_hp": 12,
        "str": 50,
        "con": 50,
        "dex": 50,
        "pow": 50,
        "fight": 50,
        "dodge": 25,
        "shoot": 70,
        "damage": "1D3",
        "build": 0,
        "armor": 0,
        "auto": False,
        "db": {"dice": 0, "sides": 0, "flat": 0},
    }
    body.update(extra)
    return body


def main() -> None:
    ids = [row["id"] for row in list_foes()]
    expect(ids == ["cultist", "ghoul", "deep_one", "ghast", "byakhee"], f"敌人名单不对：{ids}")
    ghoul = spawn_foe("ghoul")
    expect(ghoul["firearm_damage_half"] is True and ghoul["armor"] == 0, "食尸鬼应带火器减半")
    expect(any("已自动结算" in line for line in ghoul["specials"]), "食尸鬼特殊文案应写已结算")
    expect("本包不" not in " ".join(ghoul["specials"]), "食尸鬼不应再写本包不结算")
    ghast = spawn_foe("ghast")
    expect(ghast["hp"] == 20 and ghast["fight"] == 45 and ghast["dodge"] == 35 and ghast["build"] == 3, "妖鬼数值不对")
    expect(ghast["db"] == {"dice": 2, "sides": 6, "flat": 0} and ghast["armor"] == 0 and ghast["mov"] == 10, "妖鬼加值或移动不对")
    expect(ghast["san_loss"] == "0/1D8" and ghast["attacks_per_round"] == 2, "妖鬼攻击或理智不对")
    byakhee = spawn_foe("byakhee")
    expect(byakhee["hp"] == 14 and byakhee["fight"] == 55 and byakhee["dodge"] == 33 and byakhee["build"] == 2, "拜亚基数值不对")
    expect(byakhee["armor"] == 2 and byakhee["db"] == {"dice": 1, "sides": 6, "flat": 0} and byakhee["mov"] == 5, "拜亚基护甲或移动不对")
    expect(byakhee["san_loss"] == "1/1D6" and any("3D10" in line for line in byakhee["specials"]), "拜亚基理智或吸血文案不对")

    shooter = apply_weapon(victim(shoot=100, damage="1D10", impaling=True), "revolver_38")
    even = resolve_shot(shooter, spawn_foe("ghoul"), roll=30, queue=[8])
    expect(even["raw_damage"] == 8 and even["after_half"] == 4 and even["defender"]["hp"] == 9, f"偶数伤应减半：{even}")
    expect(even["note"] == "枪械伤害先减半再减护甲", even.get("note"))
    odd = resolve_shot(shooter, spawn_foe("ghoul"), roll=30, queue=[5])
    expect(odd["raw_damage"] == 5 and odd["after_half"] == 2 and odd["defender"]["hp"] == 11, f"奇数伤应向下：{odd}")
    melee = resolve_melee(
        apply_weapon(victim(fight=50), "unarmed"),
        spawn_foe("ghoul"),
        "无",
        30,
        None,
        queue=[2],
    )
    expect(melee["defender"]["hp"] == 11 and melee.get("after_half") is None, f"近战不减半：{melee}")
    deep = resolve_shot(shooter, spawn_foe("deep_one"), roll=30, queue=[5])
    expect(deep.get("after_half") is None and deep["defender"]["hp"] == 9, f"深潜者只减护甲：{deep}")
    halved = apply_damage({"id": "g", "hp": 13, "max_hp": 13, "armor": 0, "firearm_damage_half": True, "con": 65}, 7, firearm=True)
    expect(halved["last_damage"] == 3 and halved["after_half"] == 3, halved)

    bite = resolve_maneuver(spawn_foe("ghoul"), victim(), "无", "bite_hold", attacker_roll=20, queue=[2])
    expect(bite["maneuver_result"]["applied"] is True and bite["maneuver_result"]["effect"] == "咬住", bite["maneuver_result"])
    expect(bite["defender"]["bite_held"] is True and bite["defender"]["hp"] == 10, f"咬住当回合应扣 1D4：{bite}")
    expect(bite["attacker"]["bite_holding"] is True and bite["damage"] == 2, bite)
    expect("剩余爪击" in (bite["maneuver_result"].get("kp_note") or ""), bite["maneuver_result"])

    held = victim(bite_held=True, bite_holder_id="ghoul", bite_kind="ghoul", hp=10)
    escaped = resolve_maneuver(held, spawn_foe("ghoul"), "无", "escape_bite", attacker_roll=20, defender_roll=80)
    expect(escaped["maneuver_result"]["applied"] is True and escaped["maneuver_result"]["bite_cleared"] is True, escaped["maneuver_result"])
    expect(escaped["attacker"].get("bite_held") is not True and escaped["damage"] == 0, "挣脱成功应清标记且不再受伤")

    stuck = victim(bite_held=True, bite_holder_id="ghoul", bite_kind="ghoul", hp=10)
    failed = resolve_maneuver(stuck, spawn_foe("ghoul"), "无", "escape_bite", attacker_roll=80, defender_roll=20, queue=[3])
    expect(failed["maneuver_result"]["applied"] is False and failed["attacker"]["hp"] == 7, f"挣脱失败应再扣 1D4：{failed}")
    expect(failed["attacker"].get("bite_held") is True, "失败后仍被咬住")

    waiting = resolve_maneuver(victim(bite_held=True, bite_kind="ghoul"), spawn_foe("ghoul"), "无", "挣脱咬住")
    expect(isinstance(waiting.get("pending"), dict) and waiting["pending"]["kind"] == "挣脱" and waiting["pending"]["value"] == 50, waiting)

    drained = resolve_maneuver(spawn_foe("byakhee"), victim(str=40), "无", "blood_drain_hold", attacker_roll=10, queue=[4, 5, 6])
    expect(drained["maneuver_result"]["applied"] is True and drained["maneuver_result"]["effect"] == "紧咬吸血", drained["maneuver_result"])
    expect(drained["defender"]["str"] == 25 and drained["defender"]["bite_kind"] == "byakhee", f"吸血应扣 3D10：{drained}")
    expect(drained["defender"]["hp"] == 12, "吸血不改生命")
    killed = resolve_maneuver(spawn_foe("byakhee"), victim(str=8), "无", "blood_drain_hold", attacker_roll=10, queue=[10, 10, 10])
    expect(killed["defender"]["str"] == 0 and killed["defender"]["dead"] is True and killed["defender"]["hp"] == 0, f"力量归零应死亡：{killed}")
    try:
        resolve_maneuver(victim(), spawn_foe("ghoul"), "无", "escape_bite", attacker_roll=20, defender_roll=40)
    except ValueError as exc:
        expect("没有被咬住" in str(exc), str(exc))
    else:
        raise SystemExit("没被咬住应拒绝")
    fresh = resolve_maneuver(spawn_foe("ghoul"), victim(), "无", "咬住", attacker_roll=20, queue=[3])
    cleared = resolve_maneuver(fresh["defender"], fresh["attacker"], "无", "挣脱咬住", attacker_roll=1, defender_roll=50, queue=[9])
    expect(cleared["attacker"]["hp"] == 9 and cleared["maneuver_result"]["bite_cleared"] is True, f"挣脱成功不应再掷伤害：{cleared}")

    client = TestClient(app)
    listed = client.get("/api/rules/foes")
    listed_ids = [row["id"] for row in listed.json()["foes"]]
    expect(listed.status_code == 200 and "ghast" in listed_ids and "byakhee" in listed_ids, listed.text)
    spawned = client.post("/api/rules/foes/spawn", json={"id": "ghast"})
    expect(spawned.status_code == 200 and spawned.json()["hp"] == 20 and spawned.json()["firearm_damage_half"] is False, spawned.text)
    ghoul_spawn = client.post("/api/rules/foes/spawn", json={"id": "ghoul"})
    expect(ghoul_spawn.status_code == 200 and ghoul_spawn.json()["firearm_damage_half"] is True, ghoul_spawn.text)

    shot = run_turn(
        {
            "kind": "shot",
            "attacker": shooter,
            "target": spawn_foe("ghoul"),
            "difficulty": "常规",
            "roll": 30,
            "bonus_dice": 0,
            "penalty_dice": 0,
            "queue": [6],
            "click": False,
        }
    )
    expect(shot["pending"] is None and shot["resolution"]["after_half"] == 3, shot)
    expect("减半" in shot["narration"], shot["narration"])

    created = client.post(
        "/api/sessions",
        json={"name": "咬住", "investigator": {"id": "哈维", "name": "哈维", "hp": 12, "max_hp": 12, "mp": 10, "san": 60, "stats": {"STR": 50}, "skills": []}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    bitten = run_turn(
        {
            "kind": "maneuver",
            "attacker": spawn_foe("ghoul"),
            "defender": victim(),
            "response": "无",
            "effect": "咬住",
            "attacker_roll": 20,
            "queue": [2],
            "click": False,
        }
    )
    written = apply_engine_events(session_id, bitten["events"])
    expect(written["investigator"]["hp"] == 10 and written["investigator"].get("bite_held") is True, written["investigator"])
    freed = run_turn(
        {
            "kind": "maneuver",
            "attacker": victim(bite_held=True, bite_kind="ghoul", bite_holder_id="食尸鬼", hp=10),
            "defender": spawn_foe("ghoul"),
            "response": "无",
            "effect": "挣脱咬住",
            "attacker_roll": 1,
            "defender_roll": 50,
            "queue": [9],
            "click": False,
        }
    )
    cleared_sheet = apply_engine_events(session_id, freed["events"])
    expect(cleared_sheet["investigator"]["hp"] == 10 and cleared_sheet["investigator"].get("bite_held") is not True, cleared_sheet["investigator"])
    print("foes c ok")


if __name__ == "__main__":
    main()
