"""武器子集的查询与套用。不掷骰，不改近战或射击公式。"""
from __future__ import annotations

from app.rules.weapons_data import WEAPONS

_INDEX = {row["id"]: row for row in WEAPONS}

_PUBLIC = (
    "id",
    "name",
    "skill",
    "damage",
    "impaling",
    "range_yards",
    "range_label",
    "attacks_per_round",
    "capacity",
    "malfunction",
    "firearm",
    "uses_db",
    "note",
    "price_1920s",
    "price_modern",
    "era",
    "damage_bands",
    "range_bands_yards",
)
_ERAS = {"1920s", "modern", "postwar", "any"}


def list_weapons(era: str | None = None) -> list[dict]:
    """era 为空返回全部。合法时代只留表上带这个标记或 any 的行。不认识的时代返回空列表。"""
    rows = [_public(row) for row in WEAPONS]
    if era is None or era == "":
        return rows
    if era not in _ERAS:
        return []
    return [row for row in rows if era in row["era"] or "any" in row["era"]]


def get_weapon(weapon_id: str) -> dict:
    row = _INDEX.get(weapon_id)
    if row is None:
        raise ValueError(f"没有这件武器：{weapon_id}")
    return _public(row)


def select_weapon_band(weapon_id: str, band_index: int) -> str:
    """按距离档选伤害字符串。0 是最近档。没有分档的武器只有第 0 档，等于默认伤害。"""
    weapon = get_weapon(weapon_id)
    bands = list(weapon["damage_bands"] or [weapon["damage"]])
    if isinstance(band_index, bool) or not isinstance(band_index, int) or band_index < 0 or band_index >= len(bands):
        raise ValueError(f"没有这个距离档：{band_index}")
    return bands[band_index]


def reload_magazine(
    magazine: int | None,
    *,
    weapon_id: str | None = None,
    capacity: int | None = None,
    load: str = "full",
) -> dict:
    """花一个动作装弹。不掷骰，不改生命。weapon_id 在时以武器表容量为准。"""
    if weapon_id:
        weapon = get_weapon(weapon_id)
        if not weapon["firearm"] or not isinstance(weapon["capacity"], int):
            raise ValueError("这件武器不能装弹")
        capacity = weapon["capacity"]
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        raise ValueError("装弹需要弹匣容量")
    if load not in {"full", "one"}:
        raise ValueError("装弹只能是装满或塞一发")
    current = magazine if isinstance(magazine, int) and not isinstance(magazine, bool) and magazine > 0 else 0
    if load == "full":
        left = capacity
        loaded = max(0, capacity - current)
        note = "弹匣本来就是满的。" if loaded == 0 else f"花了一个战斗轮装满，装入 {loaded} 发。"
    else:
        if current >= capacity:
            left = capacity
            loaded = 0
            note = "弹匣本来就是满的。"
        else:
            left = current + 1
            loaded = 1
            note = "花了一个动作塞入 1 发。单发装填在规则上可能带来惩罚骰，这里不自动加骰。"
    return {
        "pending": None,
        "weapon_id": weapon_id,
        "magazine": current,
        "magazine_left": left,
        "ammo_loaded": loaded,
        "capacity": capacity,
        "rounds_spent": 1,
        "load": load,
        "kp_note": note,
    }


def apply_weapon(person: dict, weapon_id: str, *, set_magazine: bool = False) -> dict:
    """返回新字典。默认不改已有弹匣。"""
    weapon = get_weapon(weapon_id)
    updated = dict(person)
    updated["damage"] = weapon["damage"]
    updated["impaling"] = weapon["impaling"]
    updated["weapon_id"] = weapon["id"]
    if weapon["firearm"]:
        updated["malfunction"] = weapon["malfunction"]
        if set_magazine and weapon["capacity"] is not None:
            updated["magazine"] = weapon["capacity"]
    else:
        updated.pop("malfunction", None)
    return updated


def _public(row: dict) -> dict:
    copied = {}
    for key in _PUBLIC:
        value = row[key]
        copied[key] = list(value) if isinstance(value, list) else value
    return copied
