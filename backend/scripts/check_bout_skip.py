"""发作轮与战技回写。

被拒绝的近战、射击、战技不扣轮数。kind 为 wait 的「跳过本轮」才把正整数 bout_rounds 减 1。
bout_rounds 为 None（表Ⅷ）不是发作，不拦截，也不递减。
页面不掷骰；这里的出目都由请求给出，或在缺目时停在 pending。
"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-bout-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-bout-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import run_turn  # noqa: E402
from app.main import app  # noqa: E402

BLOCKED = "临时疯狂发作中，本轮无法主动攻击或使用战技"


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def sheet(bout: int | None | object = "omit") -> dict:
    investigator: dict = {
        "id": "调查员",
        "name": "调查员",
        "hp": 12,
        "max_hp": 12,
        "mp": 10,
        "san": 60,
        "stats": {"STR": 40, "CON": 50, "POW": 50, "DEX": 50, "APP": 50},
    }
    if bout != "omit":
        investigator["bout_rounds"] = bout
    return investigator


def create(client: TestClient, bout: int | None | object = "omit") -> str:
    created = client.post("/api/sessions", json={"name": "发作", "investigator": sheet(bout)})
    expect(created.status_code == 200, created.text)
    return created.json()["id"]


def load(client: TestClient, session_id: str) -> dict:
    found = client.get(f"/api/sessions/{session_id}")
    expect(found.status_code == 200, found.text)
    return found.json()


def person(name: str, fight: int) -> dict:
    return {
        "id": name,
        "fight": fight,
        "dodge": 25,
        "build": 0,
        "hp": 12,
        "max_hp": 12,
        "con": 50,
        "str": 40,
        "pow": 50,
        "dex": 50,
        "app": 50,
        "first_aid": 30,
        "shoot": 40,
        "damage": "1D3",
        "db": {"dice": 0, "sides": 0, "flat": 0},
        "auto": False,
    }


def act(client: TestClient, session_id: str, body: dict):
    return client.post("/api/game/act", json={"session_id": session_id, "llm": False, **body})


def main() -> None:
    try:
        run_turn({"kind": "melee", "bout_rounds": 2, "attacker": person("你", 50), "defender": person("对方", 40)})
    except ValueError as exc:
        expect(str(exc) == BLOCKED, str(exc))
    else:
        raise SystemExit("发作中的近战应直接拒绝，不能停在 pending")

    quiet = run_turn({"kind": "talk", "text": "我先不动。", "bout_rounds": None})
    expect(quiet["pending"] is None, "表Ⅷ 的 None 不应拦截交谈")
    expect(quiet["events"][-1]["event"] == "done", quiet["events"])

    client = TestClient(app)
    session_id = create(client, 2)
    before = load(client, session_id)
    expect(before["investigator"]["bout_rounds"] == 2, before["investigator"])
    expect("disadvantaged" not in before["investigator"], "旧档和新档在生效前都没有战技状态")

    for kind in ("melee", "shot", "maneuver"):
        refused = act(
            client,
            session_id,
            {
                "kind": kind,
                "bout_rounds": 0,
                "attacker": person("调查员", 50),
                "defender": person("对方", 40),
                "effect": "持续劣势",
                "response": "反击",
            },
        )
        expect(refused.status_code == 400, refused.text)
        expect(refused.json()["detail"] == BLOCKED, refused.text)
        expect("pending" not in refused.text, "拒绝不能伪装成待掷")
    stayed = load(client, session_id)
    expect(stayed["investigator"]["bout_rounds"] == 2, stayed["investigator"])
    expect(len(stayed["log"]) == len(before["log"]), "被拒绝的出手不应写入会话")

    skilled = act(client, session_id, {"kind": "skill", "value": 40})
    expect(skilled.status_code == 200, skilled.text)
    talked = act(client, session_id, {"kind": "talk", "text": "我还能说话。"})
    expect(talked.status_code == 200, talked.text)
    treated = act(
        client,
        session_id,
        {"kind": "first_aid", "actor": person("调查员", 30), "target": person("对方", 30)},
    )
    expect(treated.status_code == 200, treated.text)
    expect(load(client, session_id)["investigator"]["bout_rounds"] == 2, "非攻击行动不扣轮数")

    first = act(client, session_id, {"kind": "wait"})
    expect(first.status_code == 200, first.text)
    expect(load(client, session_id)["investigator"]["bout_rounds"] == 1, "跳过本轮减 1")
    second = act(client, session_id, {"kind": "wait"})
    expect(second.status_code == 200, second.text)
    cleared = load(client, session_id)
    expect(cleared["investigator"]["bout_rounds"] == 0, cleared["investigator"])
    opened = act(client, session_id, {"kind": "melee", "attacker": person("调查员", 50), "defender": person("对方", 40), "response": "反击"})
    expect(opened.status_code == 200, opened.text)
    expect(load(client, session_id)["investigator"]["bout_rounds"] == 0, "待掷不是被拒绝，也不再扣轮")

    empty = create(client, None)
    expect(load(client, empty)["investigator"]["bout_rounds"] is None, "表Ⅷ 记成空")
    free = act(
        client,
        empty,
        {"kind": "melee", "attacker": person("调查员", 40), "defender": person("对方", 40), "response": "反击"},
    )
    expect(free.status_code == 200, free.text)
    shot = act(
        client,
        empty,
        {"kind": "shot", "attacker": person("调查员", 40), "target": person("对方", 40), "difficulty": "常规"},
    )
    expect(shot.status_code == 200, shot.text)
    expect(load(client, empty)["investigator"]["bout_rounds"] is None, "空发作轮不被跳过改掉")

    learned = create(client)
    insight = act(client, learned, {"kind": "insight", "intelligence": 80, "roll": 1, "queue": [7, 4, 1]})
    expect(insight.status_code == 200, insight.text)
    expect(load(client, learned)["investigator"]["bout_rounds"] == 4, "表Ⅶ 成功后写入战斗轮")
    failed = act(client, learned, {"kind": "insight", "intelligence": 80, "roll": 99})
    expect(failed.status_code == 200, failed.text)
    expect(load(client, learned)["investigator"]["bout_rounds"] == 4, "失败的智力检定不清除发作轮")

    marked = create(client)
    disadvantage = act(
        client,
        marked,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "attacker_roll": 10,
            "defender_roll": 90,
            "response": "反击",
            "effect": "持续劣势",
            "disadvantage_mode": "penalty_on_target",
        },
    )
    expect(disadvantage.status_code == 200, disadvantage.text)
    saved = load(client, marked)
    expect(saved["investigator"].get("disadvantaged") is True, saved["investigator"])
    expect(saved["investigator"].get("disadvantage_mode") == "penalty_on_target", saved["investigator"])
    expect(saved["investigator"]["hp"] == 12, "持续劣势不扣生命")
    expect(saved["combat_status"]["调查员"]["disadvantaged"] is True, saved.get("combat_status"))

    drained = act(
        client,
        marked,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "attacker_roll": 10,
            "defender_roll": 90,
            "response": "反击",
            "effect": "吸取属性",
            "drain_characteristic": "STR",
            "drain_formula": "1D10",
            "drain_permanent": True,
            "queue": [6],
        },
    )
    expect(drained.status_code == 200, drained.text)
    after_drain = load(client, marked)
    expect(after_drain["investigator"]["stats"]["STR"] == 34, after_drain["investigator"]["stats"])
    expect(after_drain["investigator"]["hp"] == 12, "吸取不改生命")

    fell = create(client)
    status_only = act(
        client,
        fell,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "attacker_roll": 10,
            "defender_roll": 90,
            "response": "反击",
            "effect": "撞落",
        },
    )
    expect(status_only.status_code == 200, status_only.text)
    only = load(client, fell)
    expect(only["investigator"].get("knocked_off") is True, only["investigator"])
    expect(only["investigator"]["hp"] == 12, "没给高度和材质时不扣坠落伤害")

    window = act(
        client,
        fell,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "attacker_roll": 10,
            "defender_roll": 90,
            "response": "反击",
            "effect": "推出窗外",
            "fall_feet": 25,
            "fall_surface": "水泥",
            "queue": [3, 4],
        },
    )
    expect(window.status_code == 200, window.text)
    broken = load(client, fell)
    expect(broken["investigator"].get("through_window") is True, broken["investigator"])
    expect(broken["investigator"]["hp"] == 5, broken["investigator"])

    waiting = create(client)
    pending = act(
        client,
        waiting,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "response": "反击",
            "effect": "持续劣势",
        },
    )
    expect(pending.status_code == 200, pending.text)
    held = load(client, waiting)
    expect(held["investigator"].get("disadvantaged") is not True, "缺出目时不能先记状态")
    expect(held.get("pending_roll"), "缺出目应停在待掷")

    missing = act(
        client,
        waiting,
        {
            "kind": "maneuver",
            "attacker": person("对方", 80),
            "defender": person("调查员", 40),
            "attacker_roll": 10,
            "defender_roll": 90,
            "response": "反击",
            "effect": "吸取属性",
        },
    )
    expect(missing.status_code == 400, missing.text)
    expect("吸取属性" in missing.json()["detail"], missing.text)

    healed = client.put(
        f"/api/sessions/{marked}",
        json={"notes": "备注", "investigator": {"name": "调查员", "hp": 12, "stats": {"STR": 80}}},
    )
    expect(healed.status_code == 400, healed.text)
    reloaded = load(client, marked)
    expect(reloaded["investigator"]["hp"] == 12, reloaded["investigator"])
    expect(reloaded["investigator"]["stats"]["STR"] == 34, "保存不能把吸取加回去")
    expect(reloaded["investigator"].get("disadvantaged") is True, "保存不能清掉战技状态")
    print("bout skip ok")


if __name__ == "__main__":
    main()
