"""习惯恐惧账本。对照 keeper/08 §8.5。

同一种神话存在的累计理智损失达到上限后，再遭遇不再多扣。
幕间把每条累计各减 1，不低于 0。本模块不掷骰。
"""
from __future__ import annotations


def normalize_habit_fear(entries: list | None) -> list[dict]:
    """同一名字只留一条。已损失超过上限时收到上限。"""
    if entries is None:
        return []
    if not isinstance(entries, list):
        raise ValueError("习惯恐惧账本必须是列表")
    order: list[str] = []
    found: dict[str, dict] = {}
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("习惯恐惧条目必须是对象")
        name = _creature(item.get("creature"))
        lost = _nonneg(item.get("lost", 0), "已损失理智")
        cap = _nonneg(item.get("cap"), "理智上限")
        if name not in found:
            order.append(name)
        found[name] = {"creature": name, "lost": min(lost, cap), "cap": cap}
    return [found[name] for name in order]


def apply_habit_cap(
    entries: list | None,
    creature: str,
    rolled_loss: int,
    cap: int | None = None,
) -> dict:
    """实际损失不超过剩余额度。已有条目沿用账本里的上限。"""
    rows = normalize_habit_fear(entries)
    name = _creature(creature)
    rolled = _nonneg(rolled_loss, "本次理智损失")
    current = next((row for row in rows if row["creature"] == name), None)
    if current is None:
        if isinstance(cap, bool) or not isinstance(cap, int) or cap < 0:
            raise ValueError("新的神话存在需要非负的理智上限")
        limit = cap
        already = 0
    else:
        limit = current["cap"]
        already = current["lost"]
    remaining = max(0, limit - already)
    actual = min(rolled, remaining)
    updated = {"creature": name, "lost": min(limit, already + actual), "cap": limit}
    if current is None:
        rows = [*rows, updated]
    else:
        rows = [updated if row["creature"] == name else row for row in rows]
    return {
        "habit_fear": rows,
        "creature": name,
        "rolled_loss": rolled,
        "actual": actual,
        "lost": updated["lost"],
        "cap": limit,
        "remaining": remaining,
    }


def tick_habit_fear(entries: list | None) -> dict:
    """每条已损失各减 1。没有玩家骰。"""
    rows = normalize_habit_fear(entries)
    nxt = [{**row, "lost": max(0, row["lost"] - 1)} for row in rows]
    return {"habit_fear": nxt, "pending": None}


def _creature(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("习惯恐惧需要存在的名字")
    return value.strip()


def _nonneg(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}须为非负整数")
    return value
