"""规则引擎最小闭环自检。

对照 keeper/05 的六级成败，以及 keeper/03 的属性骰与派生值。
战斗和理智见 check_combat_sanity.py。
"""
import random
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.creation import (  # noqa: E402
    age_adjustment,
    apply_age,
    derive,
    improve_education,
    roll_characteristics,
)
from app.rules.dice import percentile, roll_d100, skill_check  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def expect_level(value: int, roll: int, level: str, *, difficulty: str = "常规", success: bool) -> None:
    result = skill_check(value, roll, difficulty)
    expect(
        result["level"] == level and result["success"] is success,
        f"value={value} roll={roll} {difficulty}: {result}，期望 {level} success={success}",
    )


def check_percentile() -> None:
    expect(percentile(0, 0) == 100, "00 应读作 100")
    expect(percentile(0, 1) == 1, "01 应读作 1")
    expect(percentile(9, 9) == 99, "99 应读作 99")
    expect(percentile(5, 0) == 50, "50 应读作 50")
    for _ in range(200):
        rolled = roll_d100(random.Random())
        expect(1 <= rolled["roll"] <= 100, f"d100 越界: {rolled}")
        expect(rolled["roll"] == percentile(rolled["tens"], rolled["ones"]), f"点数不一致: {rolled}")


def check_skill_levels() -> None:
    # 技能 55：半值 27，五分之一 11。常规难度下只有 100 是大失败。
    expect_level(55, 1, "大成功", success=True)
    expect_level(55, 11, "极难成功", success=True)
    expect_level(55, 12, "困难成功", success=True)
    expect_level(55, 27, "困难成功", success=True)
    expect_level(55, 28, "常规成功", success=True)
    expect_level(55, 55, "常规成功", success=True)
    expect_level(55, 56, "失败", success=False)
    expect_level(55, 96, "失败", success=False)
    expect_level(55, 100, "大失败", success=False)
    # 困难难度把「需要骰出的上限」降到 27，96–100 都是大失败。
    expect_level(55, 27, "困难成功", difficulty="困难", success=True)
    expect_level(55, 28, "常规成功", difficulty="困难", success=False)
    expect_level(55, 96, "大失败", difficulty="困难", success=False)
    expect_level(55, 1, "大成功", difficulty="极难", success=True)
    expect_level(55, 11, "极难成功", difficulty="极难", success=True)
    expect_level(55, 12, "困难成功", difficulty="极难", success=False)
    # 上限 >= 50 时只有 100 是大失败；低于 50 时 96–100 都是。
    expect_level(50, 100, "大失败", success=False)
    expect_level(50, 96, "失败", success=False)
    expect_level(49, 96, "大失败", success=False)
    expect_level(100, 100, "大失败", success=False)
    expect_level(100, 99, "常规成功", success=True)
    expect_level(0, 1, "大成功", success=True)
    expect_level(0, 50, "失败", success=False)
    expect_level(0, 96, "大失败", success=False)
    try:
        skill_check(55, 0)
    except ValueError:
        pass
    else:
        raise SystemExit("roll=0 应拒绝")


def check_harvey() -> None:
    raw = {
        "STR": 20,
        "CON": 70,
        "SIZ": 80,
        "DEX": 60,
        "APP": 85,
        "INT": 85,
        "POW": 45,
        "EDU": 80,
        "LUCK": 45,
    }
    aged = apply_age(raw, 42, {"DEX": 5}, [(86, 4), (82, 9)])
    expect(aged["EDU"] == 84, f"教育增强后应为 84，得到 {aged['EDU']}")
    expect(aged["DEX"] == 55, f"敏捷应减到 55，得到 {aged['DEX']}")
    expect(aged["APP"] == 80, f"外貌应减到 80，得到 {aged['APP']}")
    expect(aged["STR"] == 20 and aged["CON"] == 70 and aged["SIZ"] == 80, "未分配的属性被改动")
    sheet = derive(aged, age=42)
    expect(sheet["half"]["EDU"] == 42, "84 的半值按向下取整是 42")
    expect(sheet["fifth"]["EDU"] == 16, "84 的五分之一应为 16")
    expect(sheet["hp"] == 15, f"生命值应为 15，得到 {sheet['hp']}")
    expect(sheet["mp"] == 9, f"魔法值应为 9，得到 {sheet['mp']}")
    expect(sheet["sanity"] == 45, "初始理智等于意志")
    expect(sheet["damage_bonus"]["text"] == "0", f"20+80 的伤害加值应为 0，得到 {sheet['damage_bonus']}")
    expect(sheet["build"] == 0, "20+80 的体格应为 0")
    expect(sheet["mov"] == 6, f"移动应为 6，得到 {sheet['mov']}")
    expect(sheet["interest_points"] == 170, "兴趣技能点应为智力×2")
    expect(sheet["own_language"] == 84, "母语初始值等于教育")
    expect(improve_education(84, 84, 5) == 84, "骰点等于教育时不增强")
    expect(improve_education(95, 100, 10) == 99, "教育不能超过 99")


def check_damage_and_movement() -> None:
    samples = {
        64: ("-2", -2),
        65: ("-1", -1),
        84: ("-1", -1),
        85: ("0", 0),
        124: ("0", 0),
        125: ("+1D4", 1),
        164: ("+1D4", 1),
        165: ("+1D6", 2),
        204: ("+1D6", 2),
        205: ("+2D6", 3),
        284: ("+2D6", 3),
        524: ("+5D6", 6),
        525: ("+6D6", 7),
        604: ("+6D6", 7),
        605: ("+7D6", 8),
    }
    for total, (text, build) in samples.items():
        sheet = derive(_stats(total), age=None)
        expect(
            sheet["damage_bonus"]["text"] == text and sheet["build"] == build,
            f"STR+SIZ={total}: {sheet['damage_bonus']} build={sheet['build']}，期望 {text}/{build}",
        )
    young = derive(_stats(100, dex=40, strength=40, size=80), age=25)
    expect(young["mov"] == 7, "力量和敏捷都小于体型时移动为 7")
    even = derive(_stats(100, dex=80, strength=40, size=80), age=25)
    expect(even["mov"] == 8, "敏捷等于体型时移动为 8")
    swift = derive(_stats(100, dex=90, strength=90, size=80), age=25)
    expect(swift["mov"] == 9, "力量和敏捷都大于体型时移动为 9")
    older = derive(_stats(100, dex=40, strength=40, size=80), age=82)
    expect(older["mov"] == 2, "80–89 岁在移动 7 上再减 5")


def check_age_table() -> None:
    teen = age_adjustment(18)
    expect(teen["edu_penalty"] == 5 and teen["physical_pool"] == 5, "15–19 的教育与体能池")
    expect(teen["physical_stats"] == ("STR", "SIZ") and teen["luck_rolls"] == 2, "15–19 减力量体型，幸运骰两次")
    prime = age_adjustment(30)
    expect(prime["edu_checks"] == 1 and prime["physical_pool"] == 0 and prime["mov_penalty"] == 0, "20–39")
    mid = age_adjustment(42)
    expect(mid["edu_checks"] == 2 and mid["app_penalty"] == 5 and mid["mov_penalty"] == 1, "40–49")
    expect(age_adjustment(85)["physical_pool"] == 80 and age_adjustment(85)["mov_penalty"] == 5, "80–89")
    try:
        age_adjustment(14)
    except ValueError:
        pass
    else:
        raise SystemExit("14 岁应拒绝")
    try:
        apply_age(
            {"STR": 50, "CON": 50, "SIZ": 50, "DEX": 50, "APP": 50, "INT": 50, "POW": 50, "EDU": 50},
            42,
            {"DEX": 4},
            [(90, 1), (10, 1)],
        )
    except ValueError:
        pass
    else:
        raise SystemExit("体能池分配不足应拒绝")


def check_characteristic_dice() -> None:
    rolled = roll_characteristics(random.Random(7), luck_rolls=2)
    specs = {
        "STR": (3, 0),
        "CON": (3, 0),
        "DEX": (3, 0),
        "APP": (3, 0),
        "POW": (3, 0),
        "SIZ": (2, 6),
        "INT": (2, 6),
        "EDU": (2, 6),
    }
    for key, (count, flat) in specs.items():
        info = rolled["detail"][key]
        expect(len(info["dice"]) == count, f"{key} 骰数不对")
        expect(all(1 <= die <= 6 for die in info["dice"]), f"{key} 骰面不对")
        expect(info["value"] == (sum(info["dice"]) + flat) * 5, f"{key} 未按合计乘 5")
        expect(rolled["characteristics"][key] == info["value"], f"{key} 汇总不一致")
    expect(len(rolled["luck"]["rolls"]) == 2, "幸运应骰两次")
    expect(
        rolled["characteristics"]["LUCK"] == max(item["value"] for item in rolled["luck"]["rolls"]),
        "两次幸运应取较高",
    )


def check_api() -> None:
    client = TestClient(app)
    checked = client.post("/api/rules/check", json={"value": 55, "roll": 11, "difficulty": "极难"})
    expect(checked.status_code == 200, checked.text)
    body = checked.json()
    expect(body["level"] == "极难成功" and body["success"] is True, f"检定 API: {body}")
    rolled = client.post("/api/rules/roll", json={"seed": 3})
    expect(rolled.status_code == 200 and 1 <= rolled.json()["roll"] <= 100, rolled.text)
    derived = client.post(
        "/api/rules/derive",
        json={"STR": 20, "CON": 70, "SIZ": 80, "DEX": 55, "APP": 80, "INT": 85, "POW": 45, "EDU": 84, "age": 42},
    )
    expect(derived.status_code == 200 and derived.json()["hp"] == 15 and derived.json()["mov"] == 6, derived.text)
    made = client.post("/api/rules/characteristics", json={"seed": 7, "luck_rolls": 1})
    expect(made.status_code == 200 and made.json()["characteristics"]["STR"] % 5 == 0, made.text)


def _stats(total: int, *, dex: int = 50, strength: int | None = None, size: int | None = None) -> dict:
    strength = total // 2 if strength is None else strength
    size = total - strength if size is None else size
    return {
        "STR": strength,
        "CON": 50,
        "SIZ": size,
        "DEX": dex,
        "APP": 50,
        "INT": 50,
        "POW": 50,
        "EDU": 50,
    }


def main() -> None:
    check_percentile()
    check_skill_levels()
    check_harvey()
    check_damage_and_movement()
    check_age_table()
    check_characteristic_dice()
    check_api()
    print("rules core ok")


if __name__ == "__main__":
    main()
