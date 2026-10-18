"""连射第三枚惩罚改为升难度。对照 keeper/06 全自动射击的攻击检定。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.combat import resolve_shot  # noqa: E402
from app.rules.dice import cap_penalty_escalate_difficulty, skill_check  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def person(**overrides) -> dict:
    base = {
        "id": "shooter",
        "shoot": 50,
        "hp": 10,
        "max_hp": 10,
        "damage": "1D3",
        "armor": 0,
        "con": 50,
        "auto": True,
        "impaling": False,
    }
    base.update(overrides)
    return base


def main() -> None:
    stay = cap_penalty_escalate_difficulty("常规", 0, 2)
    expect(stay["difficulty"] == "常规" and stay["penalty_dice"] == 2 and stay["escalations"] == 0, stay)
    one = cap_penalty_escalate_difficulty("常规", 0, 3)
    expect(one["difficulty"] == "困难" and one["penalty_dice"] == 2 and one["escalations"] == 1 and one["net"] == -2, one)
    two = cap_penalty_escalate_difficulty("常规", 0, 4)
    expect(two["difficulty"] == "极难" and two["escalations"] == 2, two)
    three = cap_penalty_escalate_difficulty("常规", 0, 5)
    expect(three["difficulty"] == "大成功" and three["escalations"] == 3, three)
    four = cap_penalty_escalate_difficulty("常规", 0, 6)
    expect(four["difficulty"] == "不可能" and four["penalty_dice"] == 2 and four["escalations"] == 4, four)
    saturated = cap_penalty_escalate_difficulty("不可能", 0, 5)
    expect(saturated["difficulty"] == "不可能" and saturated["penalty_dice"] == 2 and saturated["escalations"] == 0, saturated)
    cancelled = cap_penalty_escalate_difficulty("困难", 1, 1)
    expect(cancelled["difficulty"] == "困难" and cancelled["bonus_dice"] == 0 and cancelled["penalty_dice"] == 0, cancelled)
    bonus_left = cap_penalty_escalate_difficulty("常规", 2, 0)
    expect(bonus_left["bonus_dice"] == 2 and bonus_left["net"] == 2 and bonus_left["escalations"] == 0, bonus_left)
    mixed = cap_penalty_escalate_difficulty("常规", 1, 4)
    expect(mixed["difficulty"] == "困难" and mixed["penalty_dice"] == 2 and mixed["escalations"] == 1, mixed)

    only_crit = skill_check(50, 1, "大成功")
    expect(only_crit["success"] is True and only_crit["required"] == 1 and only_crit["level"] == "大成功", only_crit)
    miss_crit = skill_check(50, 2, "大成功")
    expect(miss_crit["success"] is False and miss_crit["level"] != "大失败", miss_crit)
    impossible = skill_check(50, 1, "不可能")
    expect(impossible["success"] is False and impossible["level"] == "大成功" and impossible["required"] == 0, impossible)
    impossible_fumble = skill_check(80, 96, "不可能")
    expect(impossible_fumble["success"] is False and impossible_fumble["level"] == "大失败", impossible_fumble)

    plain = resolve_shot(person(), person(id="target"), "常规", roll=40)
    expect(plain["hit"] is True and plain["difficulty"] == "常规" and plain["escalations"] == 0 and plain["net"] == 0, plain)
    raised = resolve_shot(person(), person(id="target", hp=10), "常规", roll=40, accumulated_penalty=3)
    expect(
        raised["difficulty"] == "困难" and raised["penalty_dice"] == 2 and raised["escalations"] == 1 and raised["hit"] is False,
        raised,
    )
    expect(raised["defender"]["hp"] == 10, raised["defender"])
    waiting = resolve_shot(person(auto=False), person(id="target"), roll=None, bonus_dice=1, penalty_dice=0)
    expect(waiting["pending"]["kind"] == "射击" and waiting["pending"]["net"] == 1 and waiting["pending"]["difficulty"] == "常规", waiting)

    client = TestClient(app)
    shot = client.post(
        "/api/rules/combat/shot",
        json={
            "attacker": person(auto=False),
            "target": person(id="target"),
            "bonus_dice": 0,
            "penalty_dice": 1,
            "accumulated_penalty": 2,
            "half_hidden": False,
        },
    )
    body = shot.json()
    expect(shot.status_code == 200 and body["pending"]["penalty_dice"] == 2 and body["pending"]["difficulty"] == "困难", shot.text)
    print("autofire difficulty ok")


if __name__ == "__main__":
    main()
