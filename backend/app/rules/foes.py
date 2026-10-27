"""敌方模板。spawn 产出可直接交给现有近战和射击的人物字典。不掷骰。"""
from __future__ import annotations

from app.rules.foes_data import FOES

_INDEX = {row["id"]: row for row in FOES}

_SUMMARY = ("id", "name", "hp", "armor", "attacks_per_round", "san_loss", "source")


def list_foes() -> list[dict]:
    return [{key: row[key] for key in _SUMMARY} for row in FOES]


def get_foe(foe_id: str) -> dict:
    row = _INDEX.get(foe_id)
    if row is None:
        raise ValueError(f"没有这个敌人：{foe_id}")
    return _copy(row)


def spawn_foe(foe_id: str) -> dict:
    row = get_foe(foe_id)
    return {
        "id": row["id"],
        "name": row["name"],
        "template": row["id"],
        "source": row["source"],
        "hp": row["hp"],
        "max_hp": row["hp"],
        "dex": row["dex"],
        "con": row["con"],
        "str": row["str"],
        "pow": row["pow"],
        "siz": row["siz"],
        "fight": row["fight"],
        "dodge": row["dodge"],
        "shoot": row["shoot"],
        "damage": row["damage"],
        "build": row["build"],
        "db": dict(row["db"]),
        "armor": row["armor"],
        "impaling": row["impaling"],
        "firearm_damage_half": bool(row.get("firearm_damage_half")),
        "auto": True,
        "attacks_per_round": row["attacks_per_round"],
        "mov": row["mov"],
        "san_loss": row["san_loss"],
        "specials": list(row["specials"]),
        "kp_note": row["kp_note"],
    }


def _copy(row: dict) -> dict:
    copied = dict(row)
    copied["db"] = dict(row["db"])
    copied["specials"] = list(row["specials"])
    return copied
