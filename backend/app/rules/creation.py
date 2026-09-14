"""COC7 调查员建卡规则引擎（纯 Python，无任何外部依赖，可独立测试）。

数据来源与口径：
- 属性掷骰公式（3D6×5 / (2D6+6)×5）、点数分配（总和 460、40–90）、快速数组
  （80/70/60/60/50/50/50/40）、年龄调整表、派生值公式：与官方授权 Foundry VTT
  CoC7 系统实现逐条核对一致；
- 技能基础值（54 项）：取自项目根目录《COC角色卡.svg》（官方 7e 角色卡）。

设计原则：
- **所有数字由本模块计算/校验**；LLM / 前端只提供意图与原始输入。
- 函数全部返回可 JSON 序列化的 dict，便于 API 直接下发。
"""
from __future__ import annotations

import random
from typing import Any

# ═══════════════ 属性 ═══════════════

ATTR_ORDER = ["力量", "体质", "体型", "敏捷", "外貌", "智力", "意志", "教育"]
LUCK = "幸运"
ALL_ATTRS = ATTR_ORDER + [LUCK]

# 掷骰方式（官方方式一）的公式，仅用于展示与日志
ATTR_FORMULA: dict[str, str] = {
    "力量": "(3D6)×5",
    "体质": "(3D6)×5",
    "体型": "(2D6+6)×5",
    "敏捷": "(3D6)×5",
    "外貌": "(3D6)×5",
    "智力": "(2D6+6)×5",
    "意志": "(3D6)×5",
    "教育": "(2D6+6)×5",
    LUCK: "(3D6)×5",
}

POINT_TOTAL = 460  # 点数分配：八项总和
POINT_MIN, POINT_MAX = 40, 90  # 建卡时单属性范围（人类上限 90）
QUICK_VALUES = [80, 70, 60, 60, 50, 50, 50, 40]  # 官方"快速数组"，合计 460

# ═══════════════ 技能基础值（54 项，来源：官方 7e 角色卡）═══════════════
# 数值：固定基础值；tuple(属性, 除数)：由属性推导（闪避 = 敏捷//2，母语 = 教育）

SKILL_BASES: dict[str, int | tuple[str, int]] = {
    # 第一栏
    "会计": 5, "人类学": 1, "估价": 5, "考古": 1, "取悦": 15, "攀爬": 20,
    "计算机使用": 5, "信用评级": 0, "克苏鲁神话": 0, "乔装": 5,
    "闪避": ("敏捷", 2), "汽车驾驶": 20, "电气维修": 10, "电子学": 1,
    "话术": 5, "格斗(斗殴)": 25, "射击(手枪)": 20, "急救": 30,
    # 第二栏
    "历史": 5, "恐吓": 15, "跳跃": 20, "母语": ("教育", 1), "外语": 0,
    "法律": 5, "图书馆使用": 20, "聆听": 20, "锁匠": 1, "机械维修": 10,
    "医学": 1, "博物学": 10, "导航": 10, "神秘学": 5, "操作重型机械": 1,
    "说服": 10, "精神分析": 1, "心理学": 10,
    # 第三栏
    "骑术": 5, "科学": 0, "妙手": 10, "侦查": 25, "潜行": 20, "生存": 10,
    "游泳": 20, "投掷": 20, "追踪": 10, "艺术与手艺": 5, "其他语言": 0,
    "射击(步枪/霰弹枪)": 25, "爆破": 1, "读唇": 1, "催眠": 1, "炮术": 1,
    "潜水": 1, "动物驯养": 5,
}

SKILL_KEYS = list(SKILL_BASES)
SKILL_MAX = 99  # 技能绝对上限
MYTHOS_SKILL = "克苏鲁神话"  # 建卡不可加点
CREDIT_SKILL = "信用评级"

# ═══════════════ 背景故事 9 格（来源：官方 7e 角色卡）═══════════════

BACKGROUND_FIELDS = [
    "个人描述", "思想与信念", "重要之人", "意义非凡之地", "宝贵之物",
    "特质", "伤口与疤痕", "恐惧症与狂躁症", "神话典籍",
]

INFO_FIELDS = ["玩家", "性别", "住地", "出生地", "时代模组", "学历组织", "备注"]

# ═══════════════ 内置职业模板 ═══════════════
# points.fixed：固定参与计算的属性与倍数
# points.choice：二选一属性组（乘数相同），玩家选择其中一项参与计算
# credit：[最低, 最高] 信用评级区间（职业技能点需覆盖最低值）

OCCUPATIONS: list[dict[str, Any]] = [
    {
        "id": "detective", "name": "私家侦探",
        "points": {"fixed": [["教育", 2]], "choice": [["力量", "敏捷", 2]]},
        "credit": [9, 30],
        "skills": ["乔装", "法律", "图书馆使用", "聆听", "心理学", "侦查", "射击(手枪)", "格斗(斗殴)"],
    },
    {
        "id": "reporter", "name": "记者",
        "points": {"fixed": [["教育", 2]], "choice": [["外貌", "敏捷", 2]]},
        "credit": [9, 30],
        "skills": ["侦查", "聆听", "图书馆使用", "话术", "说服", "心理学", "艺术与手艺", "法律"],
    },
    {
        "id": "doctor", "name": "医生",
        "points": {"fixed": [["教育", 2]], "choice": [["意志", "敏捷", 2]]},
        "credit": [30, 80],
        "skills": ["急救", "医学", "科学", "精神分析", "心理学", "说服", "外语", "博物学"],
    },
    {
        "id": "professor", "name": "教授",
        "points": {"fixed": [["教育", 2]], "choice": [["智力", "外貌", 2]]},
        "credit": [20, 70],
        "skills": ["图书馆使用", "母语", "外语", "历史", "考古", "说服", "心理学", "神秘学"],
    },
    {
        "id": "police_detective", "name": "警探",
        "points": {"fixed": [["教育", 2]], "choice": [["力量", "敏捷", 2]]},
        "credit": [20, 50],
        "skills": ["法律", "侦查", "聆听", "心理学", "说服", "射击(手枪)", "格斗(斗殴)", "汽车驾驶"],
    },
    {
        "id": "police_officer", "name": "警官",
        "points": {"fixed": [["教育", 2]], "choice": [["力量", "敏捷", 2]]},
        "credit": [9, 30],
        "skills": ["侦查", "聆听", "法律", "说服", "格斗(斗殴)", "射击(手枪)", "汽车驾驶", "急救"],
    },
    {
        "id": "librarian", "name": "图书管理员",
        "points": {"fixed": [["教育", 4]], "choice": []},
        "credit": [9, 35],
        "skills": ["图书馆使用", "母语", "外语", "历史", "会计", "侦查", "聆听", "说服"],
    },
    {
        "id": "author", "name": "作家",
        "points": {"fixed": [["教育", 2]], "choice": [["智力", "意志", 2]]},
        "credit": [9, 30],
        "skills": ["图书馆使用", "母语", "历史", "心理学", "说服", "神秘学", "侦查", "话术"],
    },
    {
        "id": "soldier", "name": "士兵",
        "points": {"fixed": [["力量", 2]], "choice": [["敏捷", "意志", 2]]},
        "credit": [9, 30],
        "skills": ["攀爬", "格斗(斗殴)", "射击(步枪/霰弹枪)", "射击(手枪)", "潜行", "生存", "急救", "投掷"],
    },
    {
        "id": "criminal", "name": "罪犯",
        "points": {"fixed": [["力量", 2]], "choice": [["敏捷", "外貌", 2]]},
        "credit": [5, 65],
        "skills": ["乔装", "格斗(斗殴)", "射击(手枪)", "锁匠", "妙手", "潜行", "恐吓", "心理学"],
    },
    {
        "id": "drifter", "name": "流浪者",
        "points": {"fixed": [["教育", 2]], "choice": [["外貌", "敏捷", 2]]},
        "credit": [0, 5],
        "skills": ["攀爬", "汽车驾驶", "乔装", "话术", "跳跃", "聆听", "潜行", "妙手"],
    },
    {
        "id": "engineer", "name": "工程师",
        "points": {"fixed": [["教育", 2]], "choice": [["敏捷", "力量", 2]]},
        "credit": [30, 60],
        "skills": ["电气维修", "机械维修", "操作重型机械", "计算机使用", "科学", "侦查", "图书馆使用", "说服"],
    },
    {
        "id": "occultist", "name": "神秘学家",
        "points": {"fixed": [["教育", 2]], "choice": [["意志", "智力", 2]]},
        "credit": [9, 65],
        "skills": ["神秘学", "图书馆使用", "历史", "考古", "心理学", "说服", "侦查", "外语"],
    },
]

# ═══════════════ 基础工具 ═══════════════


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(v)))


def _roll3d6() -> tuple[int, str]:
    parts = [random.randint(1, 6) for _ in range(3)]
    return sum(parts), "+".join(map(str, parts))


def _roll2d6p6() -> tuple[int, str]:
    parts = [random.randint(1, 6) for _ in range(2)]
    return sum(parts) + 6, "+".join(map(str, parts)) + "+6"


def roll_attr_value(key: str) -> tuple[int, str]:
    """按官方公式掷单项属性，返回 (数值, 日志片段)。"""
    if key in ("体型", "智力", "教育"):
        raw, detail = _roll2d6p6()
        return raw * 5, f"{key}：2D6+6 = {detail} = {raw} → ×5 = {raw * 5}"
    raw, detail = _roll3d6()
    return raw * 5, f"{key}：3D6 = {detail} = {raw} → ×5 = {raw * 5}"


def skill_base(name: str, attrs: dict[str, int]) -> int:
    """技能基础值（闪避、母语由属性推导）。"""
    v = SKILL_BASES.get(name, 0)
    if isinstance(v, tuple):
        attr, div = v
        return int(attrs.get(attr, 0)) // div
    return v


def fresh_skills(attrs: dict[str, int]) -> dict[str, int]:
    """全部 54 项技能的初始表（= 基础值）。"""
    return {name: skill_base(name, attrs) for name in SKILL_KEYS}


def sum_attrs(attrs: dict[str, int]) -> int:
    return sum(int(attrs.get(k, 0)) for k in ATTR_ORDER)


# ═══════════════ 职业 ═══════════════


def find_occupation(name: str | None) -> dict[str, Any] | None:
    if not name:
        return None
    for occ in OCCUPATIONS:
        if occ["name"] == name or occ["id"] == name:
            return occ
    return None


def occupation_points(
    occ: dict[str, Any], attrs: dict[str, int], choice_pick: list[str] | None = None
) -> int:
    """按职业公式计算职业技能点总数（二选一组用 choice_pick 指定，缺省取属性较高者）。"""
    total = 0
    for attr, mult in occ["points"].get("fixed", []):
        total += int(attrs.get(attr, 0)) * int(mult)
    picks = list(choice_pick or [])
    for idx, entry in enumerate(occ["points"].get("choice", [])):
        group, mult = entry[:-1], int(entry[-1])
        if idx < len(picks) and picks[idx] in group:
            chosen = picks[idx]
        else:
            chosen = max(group, key=lambda a: int(attrs.get(a, 0)))
        total += int(attrs.get(chosen, 0)) * mult
    return total


# ═══════════════ 年龄调整（官方表）═══════════════


def age_spec(age: int) -> dict[str, Any]:
    """返回年龄对应的调整规格（原始规则，不含随机结果）。

    15–19：力量/体型 合计 −5；教育 −5；幸运掷两次取高
    20–39：1 次教育成长检定
    40+  ：力量/体质/敏捷 合计 −N；外貌 −M；K 次教育成长检定
    """
    age = int(age)
    if age < 15:
        return {"error": "年龄低于 15 岁不符合调查员设定"}
    if age <= 19:
        return {
            "deduct": {"total": 5, "from": ["力量", "体型"]},
            "reduce": {"total": 5, "from": "教育"},
            "edu_checks": 0,
            "luck_reroll": True,
        }
    if age <= 39:
        return {"edu_checks": 1}
    key = age // 10
    return {
        "deduct": {"total": 5 * 2 ** (key - 4), "from": ["力量", "体质", "敏捷"]},
        "reduce": {"total": (key - 3) * 5, "from": "外貌"},
        "edu_checks": min(4, key - 2),
        "luck_reroll": False,
    }


def apply_age_adjustments(
    attrs: dict[str, int],
    age: int,
    deduct_split: dict[str, int] | None = None,
) -> dict[str, Any]:
    """应用年龄调整（自动分配减值、教育成长检定、幸运重掷），返回新属性与日志。

    deduct_split 为空时自动尽量均摊减值（给前端"手动分配"留出参数）。
    """
    out = {k: int(v) for k, v in attrs.items()}
    logs: list[str] = []
    spec = age_spec(age)
    if "error" in spec:
        return {"attrs": out, "logs": [spec["error"]], "spec": spec, "error": spec["error"]}

    deduct = spec.get("deduct")
    if deduct:
        if deduct_split:
            used = sum(deduct_split.values())
            if used != deduct["total"]:
                return {
                    "attrs": out, "logs": [], "spec": spec,
                    "error": f"减值分配应为 {deduct['total']} 点，当前 {used} 点",
                }
            for k, v in deduct_split.items():
                out[k] = max(1, out[k] - int(v))
            logs.append(f"年龄减值：{'、'.join(f'{k} −{v}' for k, v in deduct_split.items())}")
        else:
            remain = deduct["total"]
            keys = deduct["from"]
            idx = 0
            while remain > 0:
                k = keys[idx % len(keys)]
                if out[k] > 1:
                    out[k] -= 1
                    remain -= 1
                idx += 1
                if all(out[k] <= 1 for k in keys):
                    break
            logs.append(f"年龄减值：{'、'.join(keys)} 合计 −{deduct['total']}")

    reduce = spec.get("reduce")
    if reduce:
        k = reduce["from"]
        out[k] = max(1, out[k] - reduce["total"])
        logs.append(f"年龄调整：{k} −{reduce['total']}")

    for i in range(spec.get("edu_checks", 0)):
        roll = random.randint(1, 100)
        if roll > out["教育"]:
            gain = random.randint(1, 10)
            before = out["教育"]
            out["教育"] = min(SKILL_MAX, out["教育"] + gain)
            logs.append(f"教育成长检定 {i + 1}：D100={roll} > {before} → +1D10={gain} → 教育 {out['教育']}")
        else:
            logs.append(f"教育成长检定 {i + 1}：D100={roll} ≤ {out['教育']} → 无提升")

    if spec.get("luck_reroll"):
        r1 = random.randint(1, 100)
        r2 = random.randint(1, 100)
        out[LUCK] = max(r1, r2)
        logs.append(f"年龄（15–19）幸运掷两次取高：{r1} / {r2} → {out[LUCK]}")

    return {"attrs": out, "logs": logs, "spec": spec}


# ═══════════════ 派生值 ═══════════════


def derive(attrs: dict[str, int], age: int = 30) -> dict[str, Any]:
    """由八项属性 + 年龄推导全部派生值（官方公式）。"""
    con = int(attrs.get("体质", 50))
    siz = int(attrs.get("体型", 50))
    pow_ = int(attrs.get("意志", 50))
    dex = int(attrs.get("敏捷", 50))
    str_ = int(attrs.get("力量", 50))

    hp = (con + siz) // 10
    mp = pow_ // 5
    san_max = 99  # 建卡时无神话技能
    san = min(pow_, san_max)

    if str_ > siz and dex > siz:
        mov = 9
    elif str_ >= siz or dex >= siz:
        mov = 8
    else:
        mov = 7
    age = int(age or 0)
    if age >= 40:
        mov = max(0, mov - (age // 10 - 3))

    ssum = str_ + siz
    if ssum < 65:
        db, build = "-2", -2
    elif ssum < 85:
        db, build = "-1", -1
    elif ssum < 125:
        db, build = "0", 0
    elif ssum < 165:
        db, build = "1D4", 1
    else:
        n = (ssum - 45) // 80
        db, build = f"{n}D6", n + 1

    halves = {
        k: {"half": int(attrs.get(k, 0)) // 2, "fifth": int(attrs.get(k, 0)) // 5}
        for k in ALL_ATTRS
    }

    return {
        "hp": hp, "hp_max": hp, "hp_major": hp // 2,
        "mp": mp, "mp_max": mp,
        "san": san, "san_max": san_max,
        "mov": mov, "db": db, "build": build,
        "halves": halves,
    }


# ═══════════════ 属性生成（四种方式）═══════════════


def random_point_distribution(rng: random.Random | None = None) -> dict[str, int]:
    """点数分配式的合法随机：每项起步 40，把剩余 140 点随机撒（单项 ≤ 90）。"""
    rng = rng or random
    attrs = {k: POINT_MIN for k in ATTR_ORDER}
    remain = POINT_TOTAL - POINT_MIN * len(ATTR_ORDER)
    order = list(ATTR_ORDER)
    while remain > 0:
        rng.shuffle(order)
        for k in order:
            if remain <= 0:
                break
            if attrs[k] < POINT_MAX:
                step = min(5, POINT_MAX - attrs[k], remain)
                attrs[k] += step
                remain -= step
    return attrs


def generate_attributes(method: str = "random", age: int = 30) -> dict[str, Any]:
    """生成八项属性 + 幸运（不含年龄调整，调整请再调 apply_age_adjustments）。

    method：roll（掷骰）/ quick（快速数组）/ points（40 起步留空池）/ random（随机合法分布）
    """
    logs: list[str] = []
    if method == "roll":
        attrs: dict[str, int] = {}
        for k in ATTR_ORDER:
            v, log = roll_attr_value(k)
            attrs[k] = v
            logs.append(log)
    elif method == "quick":
        vals = QUICK_VALUES[:]
        random.shuffle(vals)
        attrs = dict(zip(ATTR_ORDER, vals))
        logs.append(f"快速数组随机排列：{QUICK_VALUES} → {[attrs[k] for k in ATTR_ORDER]}")
    elif method == "points":
        attrs = {k: POINT_MIN for k in ATTR_ORDER}
        logs.append(f"每项从 {POINT_MIN} 起步，剩余 {POINT_TOTAL - POINT_MIN * 8} 点自由分配（单项上限 {POINT_MAX}）")
    else:  # random
        attrs = random_point_distribution()
        logs.append("随机合法分布（总和 460、单项 40–90）")

    luck = random.randint(1, 100)
    logs.append(f"幸运：D100 = {luck}")
    return {"attrs": attrs, "luck": luck, "logs": logs}


def points_left(attrs: dict[str, int]) -> int:
    """点数分配模式下剩余可分配点数（roll/quick 模式也可用来做"总和体检"）。"""
    return POINT_TOTAL - sum_attrs(attrs)


# ═══════════════ 技能点分配 ═══════════════


def allocate_skill_points(
    attrs: dict[str, int],
    occ: dict[str, Any] | None,
    priorities: list[str] | None = None,
    occ_choice: list[str] | None = None,
    cap: int = SKILL_MAX,
) -> dict[str, Any]:
    """把职业技能点与兴趣点分配到技能表，返回最终技能、分栏明细与日志。

    - 职业技能点 = 职业公式；优先补足信用评级最低值，其余按"优先技能权重 ×2"分配
    - 兴趣点 = 智力 × 2，分配到优先技能（不足时按职业技能补齐）
    """
    priorities = [s for s in (priorities or []) if s in SKILL_BASES]
    skills = fresh_skills(attrs)
    alloc: dict[str, dict[str, int]] = {k: {"职业": 0, "兴趣": 0} for k in SKILL_KEYS}
    logs: list[str] = []

    def _spread(pool: int, targets: list[str], bucket: str, credit_min: int = 0) -> int:
        """把 pool 点撒到 targets（priorities 权重 2），返回剩余。"""
        if pool <= 0 or not targets:
            return pool
        if credit_min > 0 and CREDIT_SKILL in targets:
            need = max(0, credit_min - skills[CREDIT_SKILL])
            take = min(need, pool)
            skills[CREDIT_SKILL] += take
            alloc[CREDIT_SKILL][bucket] += take
            pool -= take
        targets = [s for s in targets if s != CREDIT_SKILL]  # 信用评级只补到区间最低值
        weighted: list[str] = []
        for s in targets:
            if s == MYTHOS_SKILL:
                continue
            weighted.extend([s, s] if s in priorities else [s])
        idx = 0
        guard = 0
        while pool > 0 and weighted and guard < 100000:
            s = weighted[idx % len(weighted)]
            if skills[s] < cap:
                skills[s] += 1
                alloc[s][bucket] += 1
                pool -= 1
            idx += 1
            guard += 1
            if all(skills[s] >= cap for s in set(weighted)):
                break
        return pool

    if occ:
        pool = occupation_points(occ, attrs, occ_choice)
        targets = [s for s in occ["skills"] if s in SKILL_BASES]
        if CREDIT_SKILL not in targets:
            targets.append(CREDIT_SKILL)  # 职业自带信用评级项
        credit_min = occ["credit"][0]
        left = _spread(pool, targets, "职业", credit_min=credit_min)
        logs.append(
            f"职业技能点 {pool} 点 → 已分配 {pool - left} 点"
            + (f"（含信用评级补足至 {credit_min}）" if credit_min else "")
        )
    else:
        logs.append("未选择职业：跳过职业技能点")

    personal_pool = int(attrs.get("智力", 0)) * 2
    if priorities:
        personal_targets = priorities
    elif occ:
        # 没有偏好时优先撒在非职业技能上，保持「职业点 / 兴趣点」账目清晰
        occ_set = set(occ["skills"])
        personal_targets = [
            s for s in SKILL_KEYS if s not in occ_set and s not in (CREDIT_SKILL, MYTHOS_SKILL)
        ]
    else:
        personal_targets = [s for s in SKILL_KEYS if s not in (CREDIT_SKILL, MYTHOS_SKILL)]
    left2 = _spread(personal_pool, personal_targets, "兴趣")
    logs.append(f"兴趣点 {personal_pool} 点（智力×2）→ 已分配 {personal_pool - left2} 点")

    return {"skills": skills, "alloc": alloc, "logs": logs}


# ═══════════════ 校验 ═══════════════


def validate_character(data: dict[str, Any]) -> dict[str, list[str]]:
    """语义校验（错误阻断保存，警告仅提示）。"""
    errors: list[str] = []
    warnings: list[str] = []

    attrs = data.get("attrs") or {}
    for k in ATTR_ORDER:
        v = attrs.get(k)
        if v is None:
            errors.append(f"缺少属性：{k}")
        elif not (1 <= int(v) <= SKILL_MAX):
            errors.append(f"属性 {k}={v} 超出 1–99")
        elif int(v) > 90:
            warnings.append(f"属性 {k}={v} 超过人类常规上限 90")
    if LUCK not in attrs:
        warnings.append("缺少幸运值")
    elif not (1 <= int(attrs[LUCK]) <= SKILL_MAX):
        errors.append(f"幸运={attrs[LUCK]} 超出 1–99")

    age = int(data.get("age") or 0)
    if age and not (15 <= age <= 89):
        warnings.append(f"年龄 {age} 超出常规调查员范围（15–89）")

    skills = data.get("skills") or {}
    for name, v in skills.items():
        if name not in SKILL_BASES:
            warnings.append(f"未知技能：{name}")
            continue
        if not (0 <= int(v) <= SKILL_MAX):
            errors.append(f"技能 {name}={v} 超出 0–99")
        if name == MYTHOS_SKILL and int(v) > 0:
            warnings.append("克苏鲁神话建卡不可加点")

    occ = find_occupation(data.get("occupation"))
    if occ and CREDIT_SKILL in skills:
        lo, hi = occ["credit"]
        if not (lo <= int(skills[CREDIT_SKILL]) <= hi):
            warnings.append(
                f"信用评级 {skills[CREDIT_SKILL]} 超出「{occ['name']}」区间 {lo}–{hi}"
            )

    return {"errors": errors, "warnings": warnings}


# ═══════════════ 概念 → 初稿（供智能体使用）═══════════════


def build_from_concept(concept: dict[str, Any]) -> dict[str, Any]:
    """把"角色概念"补全为完整角色卡初稿：数值全部由引擎生成。

    concept 允许字段：
      name, age, gender, occupation（内置职业名或自定义 dict）,
      method（roll/quick/points/random，默认 random）, priority_skills（8 项以内技能名）,
      background（9 格字典）, player/residence/birthplace/era/education_org/notes
    """
    logs: list[str] = []
    age = _clamp(concept.get("age") or random.randint(25, 45), 15, 89)

    gen = generate_attributes(concept.get("method") or "random", age)
    logs.extend(gen["logs"])
    attrs = dict(gen["attrs"])
    attrs[LUCK] = gen["luck"]

    adjusted = apply_age_adjustments(attrs, age)
    attrs = adjusted["attrs"]
    logs.extend(adjusted["logs"])

    occ = concept.get("occupation")
    occ_obj = occ if isinstance(occ, dict) else find_occupation(occ)
    occ_display = str(occ) if isinstance(occ, str) and occ else (occ_obj["name"] if occ_obj else "")
    if occ_obj is None:
        if occ_display:
            logs.append(f"职业「{occ_display}」暂无内置模板：技能点按通用模板分配，可手动调整")
            occ_obj = find_occupation("记者")
        else:
            occ_obj = random.choice(OCCUPATIONS)
            occ_display = occ_obj["name"]
            logs.append(f"未指定职业，随机采用「{occ_display}」")

    alloc_result = allocate_skill_points(
        attrs, occ_obj, priorities=concept.get("priority_skills"), cap=70
    )
    skills = alloc_result["skills"]
    logs.extend(alloc_result["logs"])

    derived = derive(attrs, age)
    background = {
        k: str((concept.get("background") or {}).get(k, "") or "") for k in BACKGROUND_FIELDS
    }
    if not any(background.values()):
        background["个人描述"] = str(concept.get("description") or "")

    character = {
        "name": concept.get("name") or "无名调查员",
        "occupation": occ_display or str(concept.get("occupation") or ""),
        "age": age,
        "gender": str(concept.get("gender") or ""),
        "player": str(concept.get("player") or ""),
        "residence": str(concept.get("residence") or ""),
        "birthplace": str(concept.get("birthplace") or ""),
        "era": str(concept.get("era") or ""),
        "education_org": str(concept.get("education_org") or ""),
        "notes": str(concept.get("notes") or ""),
        "attrs": {k: attrs[k] for k in ALL_ATTRS},
        "skills": skills,
        "skill_alloc": alloc_result["alloc"],
        "background": background,
        "equipment": "",
        "assets": "",
        "derived": derived,
        "origin": "agent",
    }
    return {"character": character, "logs": logs}


# ═══════════════ 前端元数据 ═══════════════


def creation_meta() -> dict[str, Any]:
    """一次性下发建卡页所需的全部静态数据。"""
    return {
        "attr_order": ATTR_ORDER,
        "luck_key": LUCK,
        "attr_formula": ATTR_FORMULA,
        "point_total": POINT_TOTAL,
        "point_min": POINT_MIN,
        "point_max": POINT_MAX,
        "quick_values": QUICK_VALUES,
        "skill_keys": SKILL_KEYS,
        "skill_bases": {
            name: (
                {"kind": "attr", "attr": v[0], "div": v[1]}
                if isinstance(v, tuple)
                else {"kind": "fixed", "value": v}
            )
            for name, v in SKILL_BASES.items()
        },
        "background_fields": BACKGROUND_FIELDS,
        "info_fields": INFO_FIELDS,
        "occupations": OCCUPATIONS,
        "skill_max": SKILL_MAX,
        "credit_skill": CREDIT_SKILL,
        "mythos_skill": MYTHOS_SKILL,
        "age_table_note": "15–19：力量/体型合计 −5、教育 −5、幸运掷两次取高；20–39：1 次教育成长检定；40+ 按年代递增减值并做教育成长检定",
    }
