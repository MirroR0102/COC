"""奖励骰与惩罚骰。对照 keeper/05 第 5.8 节：额外十位，奖励取低，惩罚取高，彼此抵消。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import random

from fastapi.testclient import TestClient

from app.graph.game import run_turn
from app.main import app
from app.rules.dice import net_dice, roll_bonus_penalty, select_bonus_penalty


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    bonus = select_bonus_penalty(4, [4, 2], bonus_dice=1)
    expect(bonus["roll"] == 24 and bonus["options"] == [44, 24], f"奖励应取 24：{bonus}")
    penalty = select_bonus_penalty(1, [2, 4], penalty_dice=1)
    expect(penalty["roll"] == 41 and penalty["options"] == [21, 41], f"惩罚应取 41：{penalty}")
    cancelled = select_bonus_penalty(4, [7], bonus_dice=1, penalty_dice=1)
    expect(cancelled["net"] == 0 and cancelled["roll"] == 74 and cancelled["net_kind"] == "none", cancelled)
    two_bonus = select_bonus_penalty(3, [8, 1, 4], bonus_dice=2)
    expect(two_bonus["roll"] == 13 and two_bonus["tens_count"] == 3, two_bonus)
    two_penalty = select_bonus_penalty(2, [1, 2, 9], penalty_dice=2)
    expect(two_penalty["roll"] == 92, two_penalty)
    low_bonus = select_bonus_penalty(0, [0, 5], bonus_dice=1)
    expect(low_bonus["options"] == [100, 50] and low_bonus["roll"] == 50, low_bonus)
    low_penalty = select_bonus_penalty(0, [0, 5], penalty_dice=1)
    expect(low_penalty["roll"] == 100, low_penalty)
    best_tens = select_bonus_penalty(5, [0, 9], bonus_dice=1)
    expect(best_tens["roll"] == 5, best_tens)
    expect(net_dice(2, 2)["tens_count"] == 1, "两枚对两枚应只剩普通十位")

    queued = roll_bonus_penalty(1, 0, queue=[4, 4, 2])
    expect(queued["roll"] == 24, queued)
    again = roll_bonus_penalty(2, 0, random.Random(5))
    same = roll_bonus_penalty(2, 0, random.Random(5))
    expect(again == same and again["roll"] == min(again["options"]), again)

    try:
        select_bonus_penalty(4, [4, 2], bonus_dice=1, penalty_dice=1)
        raise SystemExit("抵消后仍提交两个十位，应拒绝")
    except ValueError:
        pass

    client = TestClient(app)
    rolled = client.post("/api/rules/roll", json={"bonus_dice": 1, "queue": [4, 4, 2]})
    expect(rolled.status_code == 200 and rolled.json()["roll"] == 24, rolled.text)
    checked = client.post(
        "/api/rules/check",
        json={"value": 55, "bonus_dice": 1, "ones": 4, "tens_dice": [4, 2]},
    )
    expect(checked.status_code == 200 and checked.json()["roll"] == 24 and checked.json()["level"] == "困难成功", checked.text)
    plain = client.post("/api/rules/check", json={"value": 55, "roll": 11, "difficulty": "极难"})
    expect(plain.status_code == 200 and plain.json()["level"] == "极难成功", plain.text)

    pending = run_turn({"kind": "skill", "value": 55, "bonus_dice": 1, "penalty_dice": 2})
    expect(pending["pending"]["net_kind"] == "penalty" and pending["pending"]["net"] == -1, pending["pending"])
    expect([item["event"] for item in pending["events"]] == ["pending_roll", "done"], pending["events"])
    done = run_turn({"kind": "skill", "value": 55, "bonus_dice": 2, "click": True, "seed": 1})
    picked = done["resolution"]
    expect(picked["net"] == 2 and picked["roll"] == min(picked["options"]) and len(picked["options"]) == 3, picked)
    expect("narration" in [item["event"] for item in done["events"]], "掷完应有叙事")

    print("bonus penalty ok")


if __name__ == "__main__":
    main()
