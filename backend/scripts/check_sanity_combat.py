"""SAN 与战斗引擎自检（纯 Python，不依赖数据库/网络）。"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:  # GBK 控制台兜底
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.rules import combat as C  # noqa: E402
from app.rules import sanity as S  # noqa: E402
from app.rules.dice import max_expr, roll_expr  # noqa: E402

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}{(' | ' + detail) if detail and not cond else ''}")
    if not cond:
        FAILED.append(name)


# ── 骰表达式 ──
check("roll_expr 1D6 ∈ [1,6]", 1 <= roll_expr("1D6") <= 6)
check("roll_expr -1 == -1", roll_expr("-1") == -1)
check("roll_expr 1D4+1 ∈ [2,5]", 2 <= roll_expr("1D4+1") <= 5)
check("max_expr 2D6+1 == 13", max_expr("2D6+1") == 13)
check("max_expr 1D10 == 10", max_expr("1D10") == 10)

# ── 损失规格 ──
check("1/1D4 拆分", S.split_loss_spec("1/1D4") == ("1", "1D4"))
check("单表达式两侧相同", S.split_loss_spec("1D3") == ("1D3", "1D3"))
check("日阈值 floor(SAN/5)：50→10", S.daily_limit(50) == 10)
check("日阈值 floor(SAN/5)：49→9", S.daily_limit(49) == 9)

# ── 理智检定不变量（200 次）──
random.seed(7)
inv_ok = True
for _ in range(200):
    r = S.sanity_check(55, "1/1D4")
    inv_ok = inv_ok and r["san_after"] == max(0, 55 - r["loss"])
    inv_ok = inv_ok and r["loss"] >= 0
    inv_ok = inv_ok and r["bout_trigger"] == (r["loss"] >= 5)
check("SAN 检定不变量 ×200", inv_ok)
check("forced_roll 注入出目", S.sanity_check(50, "1/1D4", forced_roll=1)["roll"] == 1)
check("forced_roll 大成功", S.sanity_check(50, "1/1D4", forced_roll=1)["success"] is True)

ev = S.evaluate_sanity_event(50, "1/1D4", int_value=60, daily_loss_so_far=0)
check("事件：阈值 10", ev["daily"]["limit"] == 10)
check("事件：累计 = 损失", ev["daily"]["after"] == ev["loss"])
check("事件：日志非空", len(ev["logs"]) >= 1)
check("事件：bout 与 loss 一致性", ("bout" in ev) == (ev["loss"] >= 5))

random.seed(11)
ev2 = S.evaluate_sanity_event(50, "1D20/2D20", int_value=80, daily_loss_so_far=100)
check("大损失必然触发不定性疯狂", ev2["daily"]["indefinite"] is True, str(ev2["daily"]))

# ── 成功等级 ──
check("level(1,50)=5", C.success_level(1, 50) == 5)
check("level(10,50)=4", C.success_level(10, 50) == 4)
check("level(25,50)=3", C.success_level(25, 50) == 3)
check("level(50,50)=2", C.success_level(50, 50) == 2)
check("level(51,50)=1", C.success_level(51, 50) == 1)
check("level(96,30)=0", C.success_level(96, 30) == 0)

# ── 伤害 ──
d1 = C.roll_damage("1D4", "1D4")
check("伤害=武器+DB", 2 <= d1["total"] <= 8, d1["breakdown"])
d2 = C.roll_damage("2D6", "0", critical=True)
check("大成功=满伤 12", d2["total"] == 12, str(d2))
d3 = C.roll_damage("1D6", "-1")
check("负 DB 不减爆(?)，钳制 ≥0", d3["total"] >= 0, str(d3))

# ── 近战对抗不变量 ──
random.seed(3)
melee_ok = True
for _ in range(200):
    r = C.resolve_melee(50, {"dodge": 30, "fight": 40}, C.WEAPONS["小刀"], "1D4")
    if r["hit"]:
        melee_ok = melee_ok and "damage" in r and r["damage"]["total"] > 0
    else:
        melee_ok = melee_ok and "damage" not in r
check("近战不变量 ×200", melee_ok)

# ── 射击 ──
F = C.resolve_firearm(60, "长射程", C.WEAPONS[".38 左轮"])
check("长射程目标减半=30", F["target"] == 30)
check("出界不可攻击", C.resolve_firearm(60, "出界", C.WEAPONS[".38 左轮"]).get("out_of_range") is True)

# ── 重伤 / 护甲 / 先攻 / 体质 ──
check("重伤 6/12 = True", C.is_major_wound(6, 12))
check("重伤 5/12 = False", not C.is_major_wound(5, 12))
ad = C.apply_damage(12, 5, armor=1)
check("护甲：5−1=4 → HP 8", ad["damage"] == 4 and ad["hp_after"] == 8)
check("先攻 DEX50+持枪=100", C.initiative(50, True) == 100 and C.initiative(50) == 50)
cc = C.con_check(60)
check("体质检定结构完整", {"roll", "target", "success", "level"} <= set(cc))

print()
print(f"共 {len(FAILED)} 项失败" if FAILED else "全部通过 ✔")
sys.exit(1 if FAILED else 0)
