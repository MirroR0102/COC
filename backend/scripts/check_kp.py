"""KP 图自检。

未给出目时必须停在 pending_roll，并且不调用叙事。
补上出目或点掷之后，规则引擎结算，然后才允许叙事。
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.graph.game import build_graph, run_turn  # noqa: E402
from app.main import app  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


class Spy:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, resolution: dict, action: dict) -> str:
        self.calls += 1
        if resolution.get("pending"):
            raise SystemExit("暂停时不应把 pending 交给叙事")
        level = resolution.get("level") or resolution.get("attacker_level") or ""
        return f"已结算：{level}"


def person(**overrides) -> dict:
    base = {
        "id": "x",
        "dex": 50,
        "hp": 15,
        "max_hp": 15,
        "con": 50,
        "fight": 40,
        "dodge": 25,
        "shoot": 40,
        "first_aid": 40,
        "medicine": 40,
        "damage": "1D3",
        "db": {"dice": 0, "sides": 0, "flat": 0},
        "armor": 0,
        "auto": False,
    }
    base.update(overrides)
    return base


def names(events: list[dict]) -> list[str]:
    return [item["event"] for item in events]


def dumped(events: list[dict]) -> str:
    return json.dumps(events, ensure_ascii=False)


def parse_sse(body: str) -> list[tuple[str, dict]]:
    found = []
    event = None
    data = None
    for line in body.splitlines():
        if line.startswith("event:"):
            event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data = json.loads(line.split(":", 1)[1].strip())
        elif line == "" and event is not None and data is not None:
            found.append((event, data))
            event = None
            data = None
    return found


def test_graph_shape() -> None:
    nodes = set(build_graph().get_graph().nodes)
    expect("play" in nodes and "narrate" in nodes, f"图节点不对：{nodes}")


def test_skill_waits_then_continues() -> None:
    spy = Spy()
    pending = run_turn({"kind": "skill", "value": 55, "difficulty": "困难"}, spy)
    expect(pending["pending"]["kind"] == "技能", pending)
    expect(pending["narration"] == "", pending["narration"])
    expect(names(pending["events"]) == ["pending_roll", "done"], names(pending["events"]))
    expect("成功" not in dumped(pending["events"]) and "失败" not in dumped(pending["events"]), dumped(pending["events"]))
    expect(spy.calls == 0, "未掷骰就调用了叙事")
    done = run_turn({"kind": "skill", "value": 55, "difficulty": "困难", "roll": 96}, spy)
    expect(done["pending"] is None, done["pending"])
    expect(done["resolution"]["level"] == "大失败", done["resolution"])
    expect(names(done["events"]) == ["roll", "vitals", "narration", "done"], names(done["events"]))
    expect(done["narration"] == "已结算：大失败", done["narration"])
    expect(spy.calls == 1, spy.calls)


def test_click_rolls_in_the_engine() -> None:
    spy = Spy()
    done = run_turn({"kind": "skill", "value": 50, "click": True, "seed": 3}, spy)
    expect(done["pending"] is None, done)
    roll = done["events"][0]["data"]["roll"]
    expect(1 <= roll <= 100, roll)
    expect(done["resolution"]["roll"] == roll, done["resolution"])
    expect(spy.calls == 1, "点掷结算后应叙事")


def test_melee_and_dodge() -> None:
    spy = Spy()
    attacker = person(id="cultist", fight=40, auto=True)
    defender = person(id="harvey", dodge=25, auto=False)
    pending = run_turn(
        {"kind": "melee", "attacker": attacker, "defender": defender, "response": "闪避", "seed": 2},
        spy,
    )
    expect(pending["pending"]["kind"] == "闪避", pending["pending"])
    expect(pending["pending"]["attacker_roll"] == pending["events"][0]["data"]["roll"], pending)
    expect("level" not in pending["events"][0]["data"], pending["events"][0])
    expect(pending["narration"] == "" and spy.calls == 0, "防守方还没掷，不能叙述成败")
    expect("成功" not in dumped(pending["events"]) and "失败" not in dumped(pending["events"]), dumped(pending["events"]))
    attack_roll = pending["pending"]["attacker_roll"]
    done = run_turn(
        {
            "kind": "melee",
            "attacker": attacker,
            "defender": defender,
            "response": "闪避",
            "attacker_roll": attack_roll,
            "defender_roll": 25,
            "queue": [2],
        },
        spy,
    )
    expect(done["pending"] is None and spy.calls == 1, done)
    expect("vitals" in names(done["events"]) and done["narration"].startswith("已结算"), done["narration"])

    player = person(id="harvey", fight=55, auto=False)
    enemy = person(id="cultist", fight=25, auto=True, hp=10, max_hp=10)
    held = run_turn({"kind": "melee", "attacker": player, "defender": enemy, "response": "反击"}, spy)
    expect(held["pending"]["kind"] == "攻击" and spy.calls == 1, held["pending"])
    struck = run_turn(
        {
            "kind": "melee",
            "attacker": player,
            "defender": enemy,
            "response": "反击",
            "attacker_roll": 40,
            "defender_roll": 80,
            "queue": [2],
        },
        spy,
    )
    expect(struck["resolution"]["hit"] is True, struck["resolution"])
    expect(struck["resolution"]["defender"]["hp"] == 8, struck["resolution"]["defender"])
    expect(spy.calls == 2, spy.calls)


def test_sanity_pending() -> None:
    spy = Spy()
    pending = run_turn({"kind": "sanity", "current": 45, "success": "0", "failure": "1D6"}, spy)
    expect(pending["pending"]["kind"] == "理智" and pending["narration"] == "" and spy.calls == 0, pending)
    done = run_turn(
        {"kind": "sanity", "current": 45, "success": "0", "failure": "1D6", "roll": 83, "queue": [4]},
        spy,
    )
    expect(done["resolution"]["san"] == 41 and done["resolution"]["loss"] == 4, done["resolution"])
    vitals = next(item["data"] for item in done["events"] if item["event"] == "vitals")
    expect(vitals["san"] == 41 and vitals["loss"] == 4, vitals)
    expect(names(done["events"]).index("narration") > names(done["events"]).index("roll"), names(done["events"]))
    expect(spy.calls == 1, spy.calls)


def test_api_stream() -> None:
    client = TestClient(app)
    pending = client.post("/api/game/act", json={"kind": "skill", "value": 55, "difficulty": "困难"})
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    expect([name for name, _ in events] == ["pending_roll", "done"], events)
    expect(events[0][1]["kind"] == "技能" and events[1][1]["narration"] == "", events)
    expect("成功" not in pending.text and "失败" not in pending.text, pending.text)
    done = client.post(
        "/api/game/act",
        json={"kind": "skill", "value": 55, "difficulty": "困难", "roll": 96},
    )
    expect(done.status_code == 200, done.text)
    continued = parse_sse(done.text)
    expect([name for name, _ in continued] == ["roll", "vitals", "narration", "done"], continued)
    expect(continued[0][1]["level"] == "大失败", continued[0][1])
    expect(continued[-1][1]["narration"], continued)


if __name__ == "__main__":
    test_graph_shape()
    test_skill_waits_then_continues()
    test_click_rolls_in_the_engine()
    test_melee_and_dodge()
    test_sanity_pending()
    test_api_stream()
    print("kp ok")
