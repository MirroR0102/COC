"""最小遭遇回合状态机。

只排日程：开始遭遇、推进当前行动者 / 下一轮、跳过已死者。
生命、伤害、咬住、装弹等仍走现有 combat 模块；本模块不自动替敌人出手。
"""

from app.rules.combat import turn_order


def _is_alive(person: dict) -> bool:
    if not isinstance(person, dict):
        return False
    if person.get("dead") is True:
        return False
    hp = person.get("hp")
    if isinstance(hp, bool) or not isinstance(hp, int):
        return True
    return hp > 0


def start_encounter(combatants: list[dict], *, notes: str = "", foes: list[dict] | None = None) -> dict:
    """用存活者开启第 1 轮，轮到第一名行动者。"""
    living = [person for person in combatants if _is_alive(person)]
    if not living:
        raise ValueError("没有存活参战者，无法开始遭遇")
    order = turn_order(living)
    return {
        "round": 1,
        "order": order,
        "active_index": 0,
        "notes": notes,
        "combatants": list(combatants),
        "foes": list(foes or []),
    }


def advance_encounter(encounter: dict, combatants: list[dict] | None = None) -> dict:
    """推进到下一个存活行动者；本轮结束时用存活者重排并进入下一轮。"""
    current_combatants = combatants if combatants is not None else encounter.get("combatants") or []
    foes = list(encounter.get("foes") or [])
    order = list(encounter.get("order") or [])
    active_index = encounter.get("active_index", 0)
    round_ = encounter.get("round", 1)

    def skip_dead(idx: int) -> int:
        while 0 <= idx < len(order):
            cid = order[idx]
            person = next((c for c in current_combatants if isinstance(c, dict) and c.get("id") == cid), None)
            if person is not None and _is_alive(person):
                break
            idx += 1
        return idx

    active_index = skip_dead(active_index)

    if active_index >= len(order):
        # 本轮已无人可动，进入下一轮
        round_ += 1
        living = [c for c in current_combatants if _is_alive(c)]
        if not living:
            return {
                "round": round_,
                "order": [],
                "active_index": 0,
                "notes": encounter.get("notes", ""),
                "combatants": list(current_combatants),
                "foes": foes,
                "kp_note": "没有存活参战者",
            }
        order = turn_order(living)
        active_index = skip_dead(0)
    else:
        active_index += 1
        active_index = skip_dead(active_index)
        if active_index >= len(order):
            round_ += 1
            living = [c for c in current_combatants if _is_alive(c)]
            if not living:
                return {
                    "round": round_,
                    "order": [],
                    "active_index": 0,
                    "notes": encounter.get("notes", ""),
                    "combatants": list(current_combatants),
                    "foes": foes,
                    "kp_note": "没有存活参战者",
                }
            order = turn_order(living)
            active_index = skip_dead(0)

    return {
        "round": round_,
        "order": order,
        "active_index": active_index,
        "notes": encounter.get("notes", ""),
        "combatants": list(current_combatants),
        "foes": foes,
    }
