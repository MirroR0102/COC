"""幕间背景条目与关键连接。对照 keeper/03 的背景栏、keeper/05 的修改限制。

没有玩家百分骰。恐惧和躁狂的权威仍是会话里的 phobias / manias，
背景表里的 phobias_manias 只是守秘人锁定条目，不能在这里增删改。
删掉当前关键连接指向的条目时，同时清空顶层关键连接。顶层文本是权威；
改到那一条正文时，关键连接文本跟着变。
"""
from __future__ import annotations

PLAYER_CATEGORIES = (
    "appearance",
    "beliefs",
    "significant_people",
    "meaningful_locations",
    "treasured_possessions",
    "traits",
)
KEEPER_CATEGORIES = (
    "wounds_scars",
    "phobias_manias",
    "mythos_tomes",
    "spells_artifacts",
    "encounters",
)
CATEGORIES = PLAYER_CATEGORIES + KEEPER_CATEGORIES
OPS = ("add", "update", "delete", "set_key", "clear_key", "keeper_add")
CATEGORY_LABELS = {
    "appearance": "形象描述",
    "beliefs": "思想/信念",
    "significant_people": "重要之人",
    "meaningful_locations": "意义非凡之地",
    "treasured_possessions": "宝贵之物",
    "traits": "特质",
    "wounds_scars": "伤口&疤痕",
    "phobias_manias": "恐惧症&躁狂症",
    "mythos_tomes": "神话典籍",
    "spells_artifacts": "法术&魔法物品",
    "encounters": "第三类接触",
}
_PHOBIA = "恐惧和躁狂只能经治疗移除，请使用精神分析消除。"
_LOCKED = "这条背景已锁定，不能修改或删除。"
_TEXT_LIMIT = 400


def normalize_entries(raw: object) -> list[dict]:
    """旧档没有这张表时当成空表。坏行丢掉，不让整场会话读失败。"""
    if not isinstance(raw, list):
        return []
    cleaned: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        entry = _clean_row(item, cleaned)
        if entry is None or entry["id"] in seen:
            continue
        seen.add(entry["id"])
        cleaned.append(entry)
    return cleaned


def validate_entry(entry: object) -> dict:
    cleaned = _clean_row(entry, [])
    if cleaned is None:
        raise ValueError("背景条目不完整")
    return cleaned


def apply_background_edit(
    *,
    entries: object = None,
    key_connection: str | None = None,
    key_connection_entry_id: str | None = None,
    op: str = "",
    entry_id: str | None = None,
    category: str | None = None,
    text: str = "",
    actor: str = "player",
) -> dict:
    """一次幕间编辑。不掷骰，也不改恐惧、躁狂数组。"""
    branch = op.strip() if isinstance(op, str) else ""
    if branch not in OPS:
        raise ValueError("背景编辑操作不存在")
    rows = normalize_entries(entries)
    key = _blank(key_connection)
    key_id = _blank(key_connection_entry_id)
    body = text.strip() if isinstance(text, str) else ""
    if len(body) > _TEXT_LIMIT:
        body = body[:_TEXT_LIMIT]
    target = entry_id.strip() if isinstance(entry_id, str) else ""
    kind = category.strip() if isinstance(category, str) else ""
    if branch == "add":
        rows, touched = _add_player(rows, kind, body)
    elif branch == "keeper_add":
        if actor != "keeper":
            raise ValueError("玩家不能追加守秘人条目。")
        rows, touched = _add_keeper(rows, kind, body)
    elif branch == "update":
        rows, key, key_id, touched = _update(rows, target, kind, body, key, key_id)
    elif branch == "delete":
        rows, key, key_id, touched = _delete(rows, target, key, key_id)
    elif branch == "set_key":
        key, key_id, touched = _set_key(rows, target, body)
    else:
        key, key_id, touched = None, None, ""
    return {
        "pending": None,
        "op": branch,
        "entry_id": touched or None,
        "background_entries": rows,
        "key_connection": key,
        "key_connection_entry_id": key_id,
        "skill_mark": None,
        "kp_note": "恐惧和躁狂不在这里删除。神话书不在这里阅读。",
    }


def _add_player(rows: list[dict], category: str, text: str) -> tuple[list[dict], str]:
    if category == "phobias_manias":
        raise ValueError(_PHOBIA)
    if category in KEEPER_CATEGORIES:
        raise ValueError("这种背景不能由玩家填写。")
    if category not in PLAYER_CATEGORIES:
        raise ValueError("背景种类不存在")
    if not text:
        raise ValueError("背景条目需要正文")
    entry_id = _new_id(rows)
    rows.append({"id": entry_id, "category": category, "text": text, "source": "player", "locked": False})
    return rows, entry_id


def _add_keeper(rows: list[dict], category: str, text: str) -> tuple[list[dict], str]:
    if category not in CATEGORIES:
        raise ValueError("背景种类不存在")
    if not text:
        raise ValueError("背景条目需要正文")
    entry_id = _new_id(rows)
    rows.append({"id": entry_id, "category": category, "text": text, "source": "keeper", "locked": True})
    return rows, entry_id


def _update(rows, entry_id, category, text, key, key_id):
    found = _require(rows, entry_id)
    _reject_player_change(found)
    if category and category != found["category"]:
        if category not in PLAYER_CATEGORIES:
            raise ValueError("这种背景不能由玩家填写。")
        found["category"] = category
    if not text:
        raise ValueError("背景条目需要正文")
    previous = found["text"]
    found["text"] = text
    if key_id == found["id"] or (key and key == previous):
        key = text
        key_id = found["id"]
    return rows, key, key_id, found["id"]


def _delete(rows, entry_id, key, key_id):
    found = _require(rows, entry_id)
    _reject_player_change(found)
    rows = [item for item in rows if item["id"] != found["id"]]
    if key_id == found["id"] or (key and key == found["text"]):
        key = None
        key_id = None
    return rows, key, key_id, found["id"]


def _set_key(rows, entry_id, text):
    if entry_id:
        found = _require(rows, entry_id)
        if found["category"] == "phobias_manias":
            raise ValueError("恐惧和躁狂不能当作关键连接。")
        return found["text"], found["id"], found["id"]
    if not text:
        raise ValueError("关键连接需要正文或一条背景")
    matches = [item for item in rows if item["text"] == text]
    key_id = matches[0]["id"] if len(matches) == 1 else None
    return text, key_id, key_id or ""


def _reject_player_change(entry: dict) -> None:
    if entry["category"] == "phobias_manias":
        raise ValueError(_PHOBIA)
    if entry["locked"] or entry["source"] == "keeper":
        raise ValueError(_LOCKED)


def _require(rows: list[dict], entry_id: str) -> dict:
    if not entry_id:
        raise ValueError("要先选定一条背景")
    for item in rows:
        if item["id"] == entry_id:
            return item
    raise ValueError("没有这条背景")


def _clean_row(item: object, existing: list[dict]) -> dict | None:
    if not isinstance(item, dict):
        return None
    category = item.get("category")
    if not isinstance(category, str) or category not in CATEGORIES:
        return None
    text = item.get("text")
    if not isinstance(text, str) or not text.strip():
        return None
    source = item.get("source")
    locked = item.get("locked") is True
    if category in KEEPER_CATEGORIES or source == "keeper":
        source = "keeper"
        locked = True
    else:
        source = "player"
    entry_id = item.get("id")
    if not isinstance(entry_id, str) or not entry_id.strip():
        entry_id = _new_id(existing)
    else:
        entry_id = entry_id.strip()
    return {
        "id": entry_id,
        "category": category,
        "text": text.strip()[:_TEXT_LIMIT],
        "source": source,
        "locked": locked,
    }


def _new_id(rows: list[dict]) -> str:
    used = {item["id"] for item in rows}
    number = 1
    while f"be_{number}" in used:
        number += 1
    return f"be_{number}"


def _blank(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None
