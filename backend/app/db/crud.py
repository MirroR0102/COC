"""数据访问层：用户 / 角色卡 / 会话 / 消息 / 状态。

所有函数接收 SQLAlchemy Session，由调用方（FastAPI 依赖）负责事务边界。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Character, GameMessage, GameSession, GameState, Scenario, User

DEMO_USERNAME = "demo"


# ── 用户 ──
def ensure_demo_user(db: Session) -> User:
    """骨架期没有登录系统，统一挂在 demo 账户下。"""
    user = db.scalar(select(User).where(User.username == DEMO_USERNAME))
    if user is None:
        user = User(username=DEMO_USERNAME, display_name="调查员")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


# ── 角色卡 ──
_CHARACTER_COPY_KEYS = (
    "name", "occupation", "age", "gender", "residence", "birthplace", "era",
    "education_org", "notes", "attrs", "skills", "skill_alloc",
    "hp", "hp_max", "san", "san_max", "mp", "mp_max",
    "background", "weapons", "equipment", "assets", "growth", "companions",
    "avatar", "origin",
)


def _character_payload(data: dict[str, Any], skip_none: bool = True) -> dict[str, Any]:
    """把 API 层 payload 映射为 Character 字段（player → player_name）。"""
    payload: dict[str, Any] = {}
    for key in _CHARACTER_COPY_KEYS:
        if key in data and (not skip_none or data[key] is not None):
            payload[key] = data[key]
    if "player" in data and (not skip_none or data["player"] is not None):
        payload["player_name"] = data["player"] or ""
    for key in ("age", "hp", "hp_max", "san", "san_max", "mp", "mp_max"):
        if key in payload:
            payload[key] = int(payload[key] or 0)
    return payload


def create_character(db: Session, user_id: int, data: dict[str, Any]) -> Character:
    payload = _character_payload(data)
    payload.setdefault("name", "无名调查员")
    payload.setdefault("avatar", "")
    payload.setdefault("origin", "manual")
    char = Character(user_id=user_id, **payload)
    if not char.name:
        char.name = "无名调查员"
    db.add(char)
    db.commit()
    db.refresh(char)
    return char


def list_characters(
    db: Session,
    user_id: int,
    limit: int = 100,
    *,
    include_session: bool = False,
) -> list[Character]:
    """列出建卡库调查员。

    默认排除：
    - origin=session 的局内副本；
    - 当前仍挂在某份存档上的角色（兼容旧数据未标 origin 的情况）；
    并对 (name, occupation) 去重，只保留最近更新的一张，避免大厅出现一堆同名卡特。
    """
    stmt = select(Character).where(Character.user_id == user_id)
    if not include_session:
        stmt = stmt.where(Character.origin != "session")
        bound = select(GameSession.character_id).where(
            GameSession.user_id == user_id,
            GameSession.character_id.is_not(None),
        )
        stmt = stmt.where(Character.id.not_in(bound))
    stmt = stmt.order_by(Character.updated_at.desc(), Character.id.desc()).limit(max(limit * 4, 50))
    rows = list(db.scalars(stmt))
    if include_session:
        return rows[:limit]

    seen: set[tuple[str, str]] = set()
    unique: list[Character] = []
    for char in rows:
        key = ((char.name or "").strip(), (char.occupation or "").strip())
        if key in seen:
            continue
        seen.add(key)
        unique.append(char)
        if len(unique) >= limit:
            break
    return unique


def reconcile_character_origins(db: Session, user_id: int | None = None) -> dict[str, int]:
    """把「挂在存档上的角色」标成 session，并删掉无主的局内副本。返回统计。"""
    stmt = select(GameSession).where(GameSession.character_id.is_not(None))
    if user_id is not None:
        stmt = stmt.where(GameSession.user_id == user_id)
    sessions = list(db.scalars(stmt))
    bound_ids = {s.character_id for s in sessions if s.character_id}

    marked = 0
    for cid in bound_ids:
        char = db.get(Character, cid)
        if char and char.origin != "session":
            char.origin = "session"
            marked += 1

    orphan_stmt = select(Character).where(Character.origin == "session")
    if user_id is not None:
        orphan_stmt = orphan_stmt.where(Character.user_id == user_id)
    orphans = [c for c in db.scalars(orphan_stmt) if c.id not in bound_ids]
    for char in orphans:
        db.delete(char)

    db.commit()
    return {"marked_session": marked, "deleted_orphans": len(orphans), "bound": len(bound_ids)}


def get_character(db: Session, character_id: int) -> Character | None:
    return db.get(Character, character_id)



def clone_character_for_session(db: Session, user_id: int, source_id: int) -> Character | None:
    """从建卡库复制一份局内角色卡（数值从满血/满理智开局，互不影响）。"""
    source = db.get(Character, source_id)
    if source is None or source.user_id != user_id:
        return None
    if source.origin == "session":
        raise ValueError("不能从局内副本再次克隆，请选择建卡库中的调查员")
    data = source.to_dict()
    data.pop("id", None)
    data["origin"] = "session"
    # 新开一局：以建卡库为模板，恢复满状态
    data["hp"] = int(data.get("hp_max") or data.get("hp") or 10)
    data["san"] = int(data.get("san_max") or data.get("san") or 50)
    data["mp"] = int(data.get("mp_max") or data.get("mp") or 10)
    return create_character(db, user_id, data)


def update_character(db: Session, character_id: int, data: dict[str, Any]) -> Character | None:
    char = db.get(Character, character_id)
    if char is None:
        return None
    for key, value in _character_payload(data, skip_none=False).items():
        setattr(char, key, value)
    db.commit()
    db.refresh(char)
    return char


def delete_character(db: Session, character_id: int) -> bool:
    char = db.get(Character, character_id)
    if char is None:
        return False
    in_use = db.scalar(
        select(GameSession.id).where(GameSession.character_id == character_id).limit(1)
    )
    if in_use is not None:
        raise ValueError("该调查员仍绑定在调查档案中，请先销毁相关存档")
    db.delete(char)
    db.commit()
    return True


# ── 会话 ──
def create_session(
    db: Session,
    user_id: int,
    session_id: str,
    title: str = "未命名剧本",
    scenario: str = "",
    chapter: str = "",
    character: dict[str, Any] | None = None,
    character_id: int | None = None,
    scenario_id: str | None = None,
) -> GameSession:
    """新建存档。

    角色卡优先级：
    1. `character_id` → 从建卡库克隆局内副本（origin=session）
    2. `character` 载荷 → 直接落库；未标 origin 时视为局内副本
    """
    resolved_id: int | None = None
    if character_id is not None:
        clone = clone_character_for_session(db, user_id, character_id)
        if clone is None:
            raise ValueError(f"角色卡不存在: {character_id}")
        resolved_id = clone.id
    elif character:
        payload = dict(character)
        payload.pop("id", None)
        payload.setdefault("origin", "session")
        resolved_id = create_character(db, user_id, payload).id

    gs = GameSession(
        id=session_id,
        user_id=user_id,
        character_id=resolved_id,
        scenario_id=scenario_id,
        title=title,
        scenario=scenario,
        chapter=chapter,
    )
    db.add(gs)
    db.add(GameState(session_id=session_id, state={}))
    db.commit()
    db.refresh(gs)
    return gs


def list_sessions(db: Session, user_id: int, limit: int = 50) -> list[GameSession]:
    stmt = (
        select(GameSession)
        .where(GameSession.user_id == user_id)
        .order_by(GameSession.updated_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def get_session(db: Session, session_id: str) -> GameSession | None:
    return db.get(GameSession, session_id)


def delete_session(db: Session, session_id: str) -> bool:
    gs = db.get(GameSession, session_id)
    if gs is None:
        return False
    # 局内角色副本随存档一起清掉，避免 characters 表堆积
    clone_id = gs.character_id
    clone = db.get(Character, clone_id) if clone_id else None
    db.delete(gs)
    if clone is not None and clone.origin == "session":
        db.delete(clone)
    db.commit()
    return True


def touch_session(db: Session, session_id: str) -> None:
    """刷新会话的 updated_at（消息是子表，不会触发父表 onupdate）。"""
    db.query(GameSession).filter(GameSession.id == session_id).update(
        {"updated_at": datetime.now()}
    )
    db.commit()


# ── 消息 ──
def add_message(
    db: Session,
    session_id: str,
    role: str,
    content: str = "",
    roll_data: dict[str, Any] | None = None,
) -> GameMessage:
    msg = GameMessage(
        session_id=session_id, role=role, content=content, roll_data=roll_data
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def recent_messages(db: Session, session_id: str, limit: int = 20) -> list[GameMessage]:
    """取最近 limit 条，返回时按时间正序。"""
    stmt = (
        select(GameMessage)
        .where(GameMessage.session_id == session_id)
        .order_by(GameMessage.id.desc())
        .limit(limit)
    )
    rows = list(db.scalars(stmt))
    return list(reversed(rows))


def count_messages(db: Session, session_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(GameMessage.id)).where(GameMessage.session_id == session_id)
        )
        or 0
    )


# ── 游戏状态快照 ──
def get_state(db: Session, session_id: str) -> dict[str, Any]:
    gs = db.get(GameState, session_id)
    return dict(gs.state or {}) if gs else {}


def update_state(db: Session, session_id: str, patch: dict[str, Any]) -> None:
    gs = db.get(GameState, session_id)
    if gs is None:
        gs = GameState(session_id=session_id, state={})
        db.add(gs)
    gs.state = {**(gs.state or {}), **patch}
    db.commit()


def update_character_vitals(
    db: Session,
    character_id: int,
    hp: int | None = None,
    san: int | None = None,
    mp: int | None = None,
) -> None:
    """战斗/SAN 事件后回写角色卡的当前值（上限保护）。"""
    char = db.get(Character, character_id)
    if char is None:
        return
    if hp is not None:
        char.hp = max(0, int(hp))
    if san is not None:
        char.san = max(0, min(int(san), char.san_max or 99))
    if mp is not None:
        char.mp = max(0, int(mp))
    db.commit()


# ── 剧本 ──
def list_scenarios(db: Session) -> list[Scenario]:
    return list(db.scalars(select(Scenario).order_by(Scenario.title)))


def get_scenario(db: Session, scenario_id: str) -> Scenario | None:
    return db.get(Scenario, scenario_id)
