"""建卡规则引擎自检（不依赖数据库/网络）。

运行：backend 目录下 `python scripts/check_creation.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:  # GBK 控制台下打印 Unicode 字符不要崩
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.rules import creation as C  # noqa: E402

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}{(' | ' + detail) if detail and not cond else ''}")
    if not cond:
        FAILED.append(name)


# ── 技能基础值 ──
attrs_a = {"力量": 50, "体质": 60, "体型": 55, "敏捷": 65, "外貌": 45, "智力": 70, "意志": 60, "教育": 65}
check("闪避 = 敏捷//2", C.skill_base("闪避", attrs_a) == 32, str(C.skill_base("闪避", attrs_a)))
check("母语 = 教育", C.skill_base("母语", attrs_a) == 65)
check("侦查基础值 25", C.skill_base("侦查", attrs_a) == 25)
check("技能共 54 项", len(C.SKILL_KEYS) == 54, str(len(C.SKILL_KEYS)))

# ── 派生值（官方示例口径）──
d = C.derive({"力量": 75, "体质": 60, "体型": 80, "敏捷": 70, "外貌": 60, "智力": 80, "意志": 50, "教育": 85}, age=27)
check("HP=(60+80)/10=14", d["hp"] == 14, str(d["hp"]))
check("MP=POW/5=10", d["mp"] == 10)
check("SAN=POW=50", d["san"] == 50)
check("DB=1D4 (140)", d["db"] == "1D4", d["db"])
check("Build=1", d["build"] == 1)
check("MOV=7 (STR/DEX<SIZ)", d["mov"] == 7, str(d["mov"]))

d2 = C.derive({"力量": 50, "体质": 50, "体型": 50, "敏捷": 50, "外貌": 50, "智力": 50, "意志": 50, "教育": 50}, age=50)
check("DB=0 (100)", d2["db"] == "0")
d2y = C.derive({"力量": 50, "体质": 50, "体型": 50, "敏捷": 50, "外貌": 50, "智力": 50, "意志": 50, "教育": 50}, age=30)
check("MOV=8 (STR=DEX=SIZ)", d2y["mov"] == 8, str(d2y["mov"]))
check("MOV 50 岁 −2 → 6", d2["mov"] == 6, str(d2["mov"]))

d3 = C.derive({"力量": 90, "体质": 50, "体型": 60, "敏捷": 80, "外貌": 50, "智力": 50, "意志": 50, "教育": 50}, age=30)
check("DB/Build 150 → +1D4 / B1", d3["db"] == "1D4" and d3["build"] == 1, f"{d3['db']}/{d3['build']}")
check("MOV=9 (STR/DEX>SIZ)", d3["mov"] == 9, str(d3["mov"]))

d4 = C.derive({"力量": 90, "体质": 50, "体型": 80, "敏捷": 90, "外貌": 50, "智力": 50, "意志": 50, "教育": 50}, age=30)
check("DB/Build 170 → +1D6 / B2", d4["db"] == "1D6" and d4["build"] == 2, f"{d4['db']}/{d4['build']}")

# ── 年龄表 ──
s30 = C.age_spec(30)
check("30 岁：1 次教育检定", s30.get("edu_checks") == 1 and "deduct" not in s30)
s45 = C.age_spec(45)
check("45 岁：−5 / APP −5 / 2 检", s45["deduct"]["total"] == 5 and s45["reduce"]["total"] == 5 and s45["edu_checks"] == 2)
s55, s65, s75, s85 = C.age_spec(55), C.age_spec(65), C.age_spec(75), C.age_spec(85)
check("55 岁：−10 / APP −10 / 3 检", (s55["deduct"]["total"], s55["reduce"]["total"], s55["edu_checks"]) == (10, 10, 3))
check("65 岁：−20 / APP −15 / 4 检", (s65["deduct"]["total"], s65["reduce"]["total"], s65["edu_checks"]) == (20, 15, 4))
check("75 岁：−40 / APP −20 / 4 检", (s75["deduct"]["total"], s75["reduce"]["total"], s75["edu_checks"]) == (40, 20, 4))
check("85 岁：−80 / APP −25 / 4 检", (s85["deduct"]["total"], s85["reduce"]["total"], s85["edu_checks"]) == (80, 25, 4))
s17 = C.age_spec(17)
check("17 岁：幸运重掷 + 教育 −5", s17["luck_reroll"] and s17["reduce"] == {"total": 5, "from": "教育"})

# 手动减值分配校验
r_bad = C.apply_age_adjustments({**attrs_a, "幸运": 50}, 45, deduct_split={"力量": 2, "体质": 2})
check("减值不足时拒绝", "error" in r_bad)
r_ok = C.apply_age_adjustments({**attrs_a, "幸运": 50}, 45, deduct_split={"力量": 2, "体质": 2, "敏捷": 1})
check("手动分配 OK：外貌 −5", r_ok["attrs"]["外貌"] == 40 and "error" not in r_ok)
check("手动分配 OK：合计 −5", (r_ok["attrs"]["力量"], r_ok["attrs"]["体质"], r_ok["attrs"]["敏捷"]) == (48, 58, 64))

# ── 四种生成方式 ──
g_roll = C.generate_attributes("roll")
check("掷骰：三项为 (2D6+6)×5 范围 40–90", all(40 <= g_roll["attrs"][k] <= 90 for k in ("体型", "智力", "教育")))
check("掷骰：五项 3D6×5 范围 15–90", all(15 <= g_roll["attrs"][k] <= 90 for k in ("力量", "体质", "敏捷", "外貌", "意志")))
g_pts = C.generate_attributes("points")
check("点数：起点全 40", set(g_pts["attrs"].values()) == {40})
check("点数：剩余 140", C.points_left(g_pts["attrs"]) == 140)
g_quick = C.generate_attributes("quick")
check("快速数组：是官方数组的一个排列", sorted(g_quick["attrs"].values()) == sorted(C.QUICK_VALUES))
g_rand = C.generate_attributes("random")
check("随机：总和 460", C.sum_attrs(g_rand["attrs"]) == 460, str(C.sum_attrs(g_rand["attrs"])))
check("随机：单项 40–90", all(40 <= v <= 90 for v in g_rand["attrs"].values()))

# ── 技能点分配 ──
occ = C.find_occupation("私家侦探")
check("职业公式 45 岁 EDU65 DEX65：EDU×2+DEX×2=260", C.occupation_points(occ, {"教育": 65, "力量": 50, "敏捷": 65}) == 260)
al = C.allocate_skill_points(attrs_a, occ, priorities=["侦查", "心理学"], cap=70)
check("技能分配：信用评级 ≥ 9", al["skills"]["信用评级"] >= 9, str(al["skills"]["信用评级"]))
check("技能分配：侦查 ≥ 基础", al["skills"]["侦查"] >= 25)
check("技能分配：上限 70", all(v <= 70 for v in al["skills"].values()))
check("分配合计 = 职业点（其余溢出保留）", sum(v["职业"] for v in al["alloc"].values()) <= 260)

# ── 概念 → 初稿 ──
draft = C.build_from_concept({
    "name": "林墨", "age": 38, "gender": "女", "occupation": "记者",
    "priority_skills": ["侦查", "心理学"], "description": "追查失踪案的地方记者",
})
char = draft["character"]
v = C.validate_character(char)
check("初稿：无错误", v["errors"] == [], str(v["errors"]))
check("初稿：属性完整（含幸运）", all(k in char["attrs"] for k in C.ALL_ATTRS))
check("初稿：背景 9 格", all(k in char["background"] for k in C.BACKGROUND_FIELDS))
check("初稿：派生值一致", char["derived"]["hp"] == (char["attrs"]["体质"] + char["attrs"]["体型"]) // 10)

print()
print(f"共 {len(FAILED)} 项失败" if FAILED else "全部通过 ✔")
sys.exit(1 if FAILED else 0)
