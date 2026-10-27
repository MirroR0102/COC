"""幕间信用评级与经济回顾。对照 keeper/03 表Ⅱ、keeper/05「就职与信用评级」。

分支骰全由本模块掷。没有玩家百分骰。
信用评级变了才按表重算其他资产，但有两个例外：发家时资产已经是遗产后的数额；
变卖时资产已经是卖剩下的数额。哈维变卖后其他资产仍是 50，现金改为 80+68。
"""
from __future__ import annotations

import random

from app.rules.dice import draw

ERAS = ("1920s", "modern")
OUTCOMES = (
    "struck_rich",
    "improved",
    "unchanged",
    "belt_tightening",
    "selling_assets",
    "hard_times",
    "ruined",
)
BANDS = ("身无分文", "贫穷", "标准", "小康", "富裕", "豪富")
# 生活水平, 最低信用评级, 最高信用评级
_BAND_RANGE = (
    ("身无分文", 0, 0),
    ("贫穷", 1, 9),
    ("标准", 10, 49),
    ("小康", 50, 89),
    ("富裕", 90, 98),
    ("豪富", 99, 99),
)
# 1920s / modern：(现金乘数或定数, 资产乘数或定数, 消费水平, 是否按信用评级相乘)
_TABLE = {
    "1920s": {
        "身无分文": (0.5, 0, 0.5, False),
        "贫穷": (1, 10, 2, True),
        "标准": (2, 50, 10, True),
        "小康": (5, 500, 50, True),
        "富裕": (20, 2000, 250, True),
        "豪富": (50000, 5000000, 5000, False),
    },
    "modern": {
        "身无分文": (10, 0, 10, False),
        "贫穷": (20, 200, 40, True),
        "标准": (40, 1000, 200, True),
        "小康": (100, 10000, 1000, True),
        "富裕": (400, 40000, 5000, True),
        "豪富": (1000000, 100000000, 100000, False),
    },
}
_KEEP_ASSETS = {"struck_rich", "selling_assets", "unchanged"}
KP_NOTE = "幕间回顾可以让信用评级离开建卡时的职业范围。这里不逐笔记日常开销。"


def living_band(credit: int) -> str:
    """当前信用评级落在哪一档。"""
    value = _credit(credit)
    for name, low, high in _BAND_RANGE:
        if low <= value <= high:
            return name
    return "豪富"


def table_row(credit: int, era: str = "1920s") -> dict:
    """按时代和信用评级查出表现金、其他资产和消费水平。"""
    period = _era(era)
    value = _credit(credit)
    band = living_band(value)
    cash_factor, asset_factor, spending, scaled = _TABLE[period][band]
    if scaled:
        cash = value * cash_factor
        assets = value * asset_factor
    else:
        cash = cash_factor
        assets = asset_factor
    row = {
        "era": period,
        "credit": value,
        "living_standard": band,
        "cash": cash,
        "assets": assets,
        "spending_level": spending,
    }
    if band == "豪富":
        row["assets_note"] = "表上的资产是上限示意，这里取可结算的整数。"
    return row


def refresh_cash(cash: int | float, credit: int, era: str = "1920s") -> dict:
    """把表内现金数额加入余额，不覆盖原现金。"""
    held = _money(cash, "现金")
    row = table_row(credit, era)
    return {"cash": held + row["cash"], "table_cash": row["cash"], "credit": row["credit"], "era": row["era"]}


def derive_economy(credit: int, era: str = "1920s") -> dict:
    """还没有现金和资产时，按表Ⅱ填初值。现金等于表值，不是再加一次。"""
    row = table_row(credit, era)
    return {**row, "initialized": True, "pending": None}


def resolve_economy_review(
    *,
    credit: int,
    cash: int | float | None = None,
    assets: int | float | None = None,
    outcome: str = "unchanged",
    era: str = "1920s",
    social_security: bool = False,
    target_band: str | None = None,
    rng: random.Random | None = None,
    queue: list[int] | None = None,
) -> dict:
    """七种分支改信用评级，再按结算后的信用评级刷新现金。没有待掷。"""
    period = _era(era)
    branch = _outcome(outcome)
    current = _credit(credit)
    pool = queue if queue is not None else []
    held_cash = None if cash is None else _money(cash, "现金")
    held_assets = None if assets is None else _money(assets, "其他资产")
    rolls: list[int] = []
    reason = ""
    nxt = current
    if branch == "struck_rich":
        nxt, rolls, reason = _strike(current, held_assets, period, target_band, rng, pool)
    elif branch == "improved":
        face = draw(6, rng, pool)
        rolls.append(face)
        nxt = min(99, current + face)
    elif branch == "unchanged":
        nxt = current
    elif branch == "belt_tightening":
        face = draw(10, rng, pool)
        rolls.append(face)
        nxt = max(0, current - face)
    elif branch == "selling_assets":
        nxt, rolls, reason = _sell(current, held_cash, held_assets, period, rng, pool)
    elif branch == "ruined":
        face = draw(100, rng, pool)
        rolls.append(face)
        nxt = max(0, current - face)
    return _finish(
        branch,
        period,
        current,
        nxt,
        held_cash,
        held_assets,
        rolls,
        reason,
        social_security,
        rng,
        pool,
    )


def _strike(credit: int, assets, era: str, target_band: str | None, rng, queue: list[int]) -> tuple[int, list[int], str]:
    """资产已经到了更高一档，才反复加 1D10，直到信用评级进入该档。"""
    if assets is None:
        return credit, [], "还没有其他资产，不能按发家提高信用评级。"
    goal = _rich_target(credit, assets, era, target_band)
    if goal is None:
        return credit, [], "其他资产还没有达到更高的生活档，这次不掷骰。"
    low = _range(goal)[0]
    nxt = credit
    rolls: list[int] = []
    while nxt < low and nxt < 99 and len(rolls) < 40:
        face = draw(10, rng, queue)
        rolls.append(face)
        nxt = min(99, nxt + face)
    return nxt, rolls, ""


def _sell(credit: int, cash, assets, era: str, rng, queue: list[int]) -> tuple[int, list[int], str]:
    """总资产低于当前档的其他资产下限时，才减 1D10。卖剩下的资产数额保留。"""
    if cash is None or assets is None:
        return credit, [], "变卖家产需要现有的现金和其他资产。"
    floor = _asset_floor(living_band(credit), era)
    if cash + assets >= floor:
        return credit, [], "现金加其他资产仍够当前这一档，信用评级不变。"
    if living_band(credit) == "身无分文":
        return credit, [], "已经在最低档。"
    face = draw(10, rng, queue)
    return max(0, credit - face), [face], ""


def _rich_target(credit: int, assets: int | float, era: str, target_band: str | None) -> str | None:
    if target_band:
        name = target_band.strip()
        if name not in BANDS:
            raise ValueError("发家目标档不存在")
        if _range(name)[0] <= credit:
            return None
        if assets < _asset_floor(name, era):
            return None
        return name
    chosen = None
    for name, low, _high in _BAND_RANGE:
        if low <= credit:
            continue
        if assets >= _asset_floor(name, era):
            chosen = name
    return chosen


def _finish(branch, era, before, after, cash, assets, rolls, reason, social_security, rng, queue) -> dict:
    if branch == "hard_times":
        first = draw(10, rng, queue)
        second = draw(10, rng, queue)
        rolls = [first, second]
        after = max(0, before - first - second)
        if social_security:
            floor_roll = draw(10, rng, queue)
            rolls.append(floor_roll)
            after = max(after, floor_roll - 1)
    row = table_row(after, era)
    initialized = cash is None
    if initialized:
        nxt_cash = row["cash"]
    else:
        nxt_cash = cash + row["cash"]
    reset_assets = after != before and branch not in _KEEP_ASSETS
    if assets is None or reset_assets:
        nxt_assets = row["assets"]
        reset_assets = True
    else:
        nxt_assets = assets
        reset_assets = False
    if branch == "unchanged":
        reset_assets = False
        if assets is None:
            nxt_assets = row["assets"]
            reset_assets = True
    note = KP_NOTE
    if branch == "selling_assets" and after != before:
        note = "变卖后的其他资产保持卖剩下的数额，不按新的信用评级刷回表值。"
    if row.get("assets_note"):
        note = f"{note}{row['assets_note']}"
    return {
        "pending": None,
        "outcome": branch,
        "era": era,
        "credit_before": before,
        "credit": after,
        "credit_delta": after - before,
        "cash": nxt_cash,
        "assets": nxt_assets,
        "table_cash": row["cash"],
        "spending_level": row["spending_level"],
        "living_standard": row["living_standard"],
        "rolls": rolls,
        "assets_reset": reset_assets,
        "initialized": initialized,
        "reason": reason,
        "kp_note": note,
        "economy_hard_times": branch == "hard_times",
        "skill_mark": None,
    }


def _asset_floor(band: str, era: str) -> int | float:
    low = _range(band)[0]
    return table_row(low, era)["assets"]


def _range(band: str) -> tuple[int, int]:
    for name, low, high in _BAND_RANGE:
        if name == band:
            return low, high
    raise ValueError("生活档不存在")


def _era(value: object) -> str:
    if value not in ERAS:
        raise ValueError("时代只能是 1920s 或 modern")
    return str(value)


def _outcome(value: object) -> str:
    if value not in OUTCOMES:
        raise ValueError("经济回顾结果不在这七种里")
    return str(value)


def _credit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 99:
        raise ValueError("信用评级须为 0–99 的整数")
    return value


def _money(value: object, label: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"{label}须为非负数字")
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value
