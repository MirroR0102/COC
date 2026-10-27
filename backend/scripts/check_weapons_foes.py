"""武器子集、距离档、单发故障、装弹，以及敌方简表。"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-weapons-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import run_turn  # noqa: E402
from app.main import app  # noqa: E402
from app.rules.combat import note_spent_round, resolve_melee, resolve_shot  # noqa: E402
from app.rules.foes import get_foe, list_foes, spawn_foe  # noqa: E402
from app.rules.weapons import apply_weapon, get_weapon, list_weapons, reload_magazine, select_weapon_band  # noqa: E402
from app.sessions.store import apply_engine_events, get_session  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    ids = [row["id"] for row in list_weapons()]
    expect(
        ids
        == [
            "unarmed",
            "brass_knuckles",
            "small_club",
            "large_knife",
            "medium_knife",
            "revolver_38",
            "auto_38",
            "shotgun_20g",
            "rifle_3006_bolt",
            "rifle_garand_m1",
            "shotgun_12g_double",
        ],
        f"武器名单不对：{ids}",
    )
    revolver = get_weapon("revolver_38")
    expect(revolver["damage"] == "1D10" and revolver["impaling"] is True, "左轮伤害或贯穿不对")
    expect(revolver["malfunction"] == 100 and revolver["capacity"] == 6, "左轮故障或装弹不对")
    expect(revolver["uses_db"] is False, "左轮不应加伤害加值")
    knife = get_weapon("large_knife")
    expect(knife["damage"] == "1D8" and knife["impaling"] is True and "+DB" not in knife["damage"], "大型刀具不对")
    expect(get_weapon("unarmed")["damage"] == "1D3" and get_weapon("unarmed")["impaling"] is False, "徒手不对")
    expect(get_weapon("brass_knuckles")["damage"] == "1D3+1", "指虎伤害不对")
    expect(get_weapon("medium_knife")["damage"] == "1D4+2" and get_weapon("medium_knife")["impaling"] is True, "中型刀具不对")
    expect(get_weapon("small_club")["damage"] == "1D6" and get_weapon("small_club")["impaling"] is False, "警棍不对")
    auto = get_weapon("auto_38")
    expect(auto["damage"] == "1D10" and auto["capacity"] == 8 and auto["malfunction"] == 99, "自动手枪不对")
    shotgun = get_weapon("shotgun_20g")
    expect(shotgun["damage"] == "2D6" and shotgun["impaling"] is False and shotgun["capacity"] == 2 and shotgun["malfunction"] == 100, "20号霰弹不对")
    expect("2D6/1D6/1D3" in shotgun["note"], "霰弹备注没写下距离伤害")

    person = {"id": "哈维", "damage": "1D4", "impaling": False, "magazine": 3}
    armed = apply_weapon(person, "large_knife")
    expect(armed["damage"] == "1D8" and armed["impaling"] is True and armed["magazine"] == 3, "套用刀具不该改弹匣")
    expect(person["damage"] == "1D4", "套用不能改原字典")
    fists = apply_weapon(armed, "unarmed")
    expect(fists["impaling"] is False and fists["damage"] == "1D3" and "malfunction" not in fists, "徒手套用不对")
    loaded = apply_weapon(person, "revolver_38", set_magazine=True)
    expect(loaded["magazine"] == 6 and loaded["malfunction"] == 100 and loaded["impaling"] is True, "左轮套用没装弹")
    kept = apply_weapon(person, "revolver_38")
    expect(kept["magazine"] == 3 and kept["malfunction"] == 100, "默认不该覆盖弹匣")
    try:
        get_weapon("machinegun")
    except ValueError as exc:
        expect("没有这件武器" in str(exc), str(exc))
    else:
        raise SystemExit("未知武器应拒绝")

    foe_ids = [row["id"] for row in list_foes()]
    expect(foe_ids == ["cultist", "ghoul", "deep_one", "ghast", "byakhee"], f"敌人名单不对：{foe_ids}")
    cultist = spawn_foe("cultist")
    expect(cultist["source"] == "synthetic" and cultist["hp"] == 10 and cultist["max_hp"] == 10, "邪教徒生命不对")
    expect(cultist["fight"] == 50 and cultist["dodge"] == 25 and cultist["shoot"] == 40 and cultist["armor"] == 0, "邪教徒技能不对")
    expect(cultist["damage"] == "1D3" and cultist["db"] == {"dice": 0, "sides": 0, "flat": 0} and cultist["auto"] is True, "邪教徒徒手不对")
    ghoul = spawn_foe("ghoul")
    expect(ghoul["hp"] == 13 and ghoul["max_hp"] == 13 and ghoul["fight"] == 40 and ghoul["build"] == 1, "食尸鬼数值不对")
    expect(ghoul["db"] == {"dice": 1, "sides": 4, "flat": 0} and ghoul["attacks_per_round"] == 3 and ghoul["armor"] == 0, "食尸鬼加值或护甲不对")
    expect(ghoul["damage"] == "1D6" and any("减半" in line for line in ghoul["specials"]), "食尸鬼伤害或特殊文案不对")
    deep = spawn_foe("deep_one")
    expect(deep["armor"] == 1 and deep["fight"] == 45 and deep["damage"] == "1D6" and deep["dodge"] == 25, "深潜者数值不对")
    expect(get_foe("deep_one")["source"] == "keeper", "深潜者应来自规则书")
    try:
        spawn_foe("cthulhu")
    except ValueError as exc:
        expect("没有这个敌人" in str(exc), str(exc))
    else:
        raise SystemExit("未知敌人应拒绝")

    attacker = apply_weapon(
        {"id": "哈维", "hp": 12, "max_hp": 12, "dex": 60, "con": 50, "fight": 50, "dodge": 25, "auto": False, "db": {"dice": 0, "sides": 0, "flat": 0}},
        "unarmed",
    )
    deep_target = spawn_foe("deep_one")
    ghoul_target = spawn_foe("ghoul")
    hit_deep = resolve_melee(attacker, deep_target, "无", 30, None, queue=[2])
    hit_ghoul = resolve_melee(attacker, ghoul_target, "无", 30, None, queue=[2])
    expect(hit_deep["pending"] is not True and hit_deep["defender"]["hp"] == 12, f"深潜者护甲没生效：{hit_deep.get('defender', {}).get('hp')} {hit_deep.get('damage')}")
    expect(hit_ghoul["defender"]["hp"] == 11, f"食尸鬼应吃满 2 点：{hit_ghoul.get('defender', {}).get('hp')}")

    client = TestClient(app)
    listed = client.get("/api/rules/weapons")
    expect(listed.status_code == 200 and any(row["id"] == "revolver_38" for row in listed.json()["weapons"]), "武器列表接口不对")
    missing = client.get("/api/rules/weapons/machinegun")
    expect(missing.status_code == 404, "未知武器应是 404")
    spawned = client.post("/api/rules/foes/spawn", json={"id": "deep_one"})
    expect(spawned.status_code == 200 and spawned.json()["armor"] == 1, "生成深潜者接口不对")
    unknown = client.post("/api/rules/foes/spawn", json={"id": "cthulhu"})
    expect(unknown.status_code == 404, "未知敌人接口应是 404")

    created = client.post(
        "/api/sessions",
        json={"name": "遭遇", "investigator": {"id": "调查员", "name": "哈维", "hp": 11, "max_hp": 12, "mp": 10, "san": 60, "stats": {"STR": 50}, "skills": []}},
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    saved = client.put(
        f"/api/sessions/{session_id}",
        json={"encounter": {"foes": [spawn_foe("ghoul")], "notes": "墓园"}},
    )
    expect(saved.status_code == 200, saved.text)
    body = saved.json()
    expect(body["investigator"]["hp"] == 11, "遭遇名单不能改调查员生命")
    expect(body["encounter"]["foes"][0]["template"] == "ghoul" and body["encounter"]["foes"][0]["hp"] == 13, "遭遇名单没记下食尸鬼")

    bolt = get_weapon("rifle_3006_bolt")
    expect(bolt["damage"] == "2D6+4" and bolt["impaling"] is True and bolt["capacity"] == 5 and bolt["price_1920s"] == 75 and bolt["price_modern"] == 175, "栓动步枪不对")
    garand = get_weapon("rifle_garand_m1")
    expect(garand["capacity"] == 8 and garand["price_1920s"] is None and garand["price_modern"] == 400 and garand["era"] == ["postwar", "modern"], "加兰德不对")
    twelve = get_weapon("shotgun_12g_double")
    expect(twelve["damage"] == "4D6" and twelve["impaling"] is False and twelve["damage_bands"] == ["4D6", "2D6", "1D6"], "12号霰弹不对")
    expect(shotgun["damage_bands"] == ["2D6", "1D6", "1D3"] and shotgun["price_1920s"] == 35 and shotgun["price_modern"] is None, "20号价格或分档不对")
    expect(get_weapon("unarmed")["era"] == ["any"] and get_weapon("unarmed")["price_1920s"] is None, "徒手时代不对")
    expect(select_weapon_band("shotgun_20g", 1) == "1D6", "20号中档应是 1D6")
    expect(select_weapon_band("shotgun_12g_double", 0) == "4D6", "12号近档应是 4D6")
    try:
        select_weapon_band("shotgun_20g", 3)
    except ValueError:
        pass
    else:
        raise SystemExit("越界距离档应拒绝")
    twenties = [row["id"] for row in list_weapons("1920s")]
    expect("rifle_3006_bolt" in twenties and "rifle_garand_m1" not in twenties and "unarmed" in twenties and "shotgun_20g" in twenties, f"1920s 过滤不对：{twenties}")
    expect(list_weapons("bow") == [], "不认识的时代应是空列表")

    shooter = {"id": "哈维", "hp": 12, "max_hp": 12, "shoot": 100, "damage": "1D10", "impaling": True, "auto": False}
    live = spawn_foe("deep_one")
    jammed = resolve_shot(shooter, live, roll=99, malfunction=99, fault_kind="卡壳", queue=[3])
    note_spent_round(jammed, 6, 1)
    expect(jammed["malfunctioned"] is True and jammed["hit"] is False and jammed["defender"]["hp"] == 13, "故障不该扣血")
    expect(jammed["jam_rounds"] == 3 and jammed["magazine_left"] == 5, "故障应扣 1 发并记下卡壳轮数")
    waiting = resolve_shot(shooter, spawn_foe("deep_one"), roll=None, malfunction=1)
    expect(isinstance(waiting.get("pending"), dict) and waiting.get("malfunctioned") is not True, "待掷时还不能判故障")
    struck = resolve_shot(shooter, spawn_foe("deep_one"), roll=30, malfunction=100, queue=[3])
    note_spent_round(struck, 2, 1)
    expect(struck["hit"] is True and struck["defender"]["hp"] == 11 and struck["magazine_left"] == 1, "普通命中应扣护甲后的伤害，且不把弹匣填满")

    filled = reload_magazine(1, weapon_id="revolver_38", capacity=99, load="full")
    expect(filled["magazine_left"] == 6 and filled["capacity"] == 6 and filled["pending"] is None, "装满应以武器表容量为准")
    stepped = reload_magazine(5, weapon_id="revolver_38", load="one")
    expect(stepped["magazine_left"] == 6 and stepped["ammo_loaded"] == 1, "塞 1 发应停在容量")
    already = reload_magazine(6, weapon_id="revolver_38", load="full")
    expect(already["magazine_left"] == 6 and already["ammo_loaded"] == 0 and already["rounds_spent"] == 1, "满弹匣仍花一个动作")
    try:
        reload_magazine(0, weapon_id="unarmed")
    except ValueError as exc:
        expect("不能装弹" in str(exc), str(exc))
    else:
        raise SystemExit("徒手不能装弹")

    era_listed = client.get("/api/rules/weapons", params={"era": "1920s"})
    era_ids = [row["id"] for row in era_listed.json()["weapons"]]
    expect(era_listed.status_code == 200 and "rifle_3006_bolt" in era_ids and "rifle_garand_m1" not in era_ids, "时代查询不对")
    illegal = client.get("/api/rules/weapons", params={"era": "bow"})
    expect(illegal.status_code == 200 and illegal.json()["weapons"] == [], "非法时代不应 400 或 500")
    reloaded = client.post("/api/rules/weapons/reload", json={"weapon_id": "rifle_garand_m1", "magazine": 0, "capacity": 99, "load": "full"})
    expect(reloaded.status_code == 200 and reloaded.json()["magazine_left"] == 8, reloaded.text)
    faulted = client.post(
        "/api/rules/combat/shot",
        json={
            "attacker": shooter,
            "target": {"id": "目标", "hp": 10, "max_hp": 10, "armor": 0},
            "roll": 100,
            "malfunction": 100,
            "fault_kind": "哑弹",
            "magazine": 2,
            "queue": [9],
        },
    )
    expect(faulted.status_code == 200, faulted.text)
    fault_body = faulted.json()
    expect(fault_body["malfunctioned"] is True and fault_body["defender"]["hp"] == 10 and fault_body["magazine_left"] == 1, "接口故障应扣弹且不扣血")

    turned = run_turn({"kind": "reload", "weapon_id": "revolver_38", "magazine": 1, "load": "full", "click": False})
    expect(turned["pending"] is None and "装满" in turned["narration"], turned["narration"])
    expect(not any(item.get("event") == "roll" for item in turned["events"]), "装弹不应掷骰")
    vital = next(item for item in turned["events"] if item.get("event") == "vitals")
    expect(vital["data"]["magazine_left"] == 6, vital)
    written = apply_engine_events(session_id, turned["events"])
    expect(written["investigator"]["magazine"] == 6 and written["investigator"]["hp"] == 11, "装弹写回应只改弹匣")
    expect(get_session(session_id)["investigator"]["magazine"] == 6, "会话弹匣没留下")
    print("weapons foes ok")


if __name__ == "__main__":
    main()
