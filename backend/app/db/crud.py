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
def create_character(db: Session, user_id: int, data: dict[str, Any]) -> Character:
    char = Character(
        user_id=user_id,
        name=data.get("name") or "无名调查员",
        occupation=data.get("occupation") or "",
        age=int(data.get("age") or 0),
        attrs=data.get("attrs") or {},
        skills=data.get("skills") or {},
        hp=int(data.get("hp") or 10),
        hp_max=int(data.get("hp_max") or data.get("hp") or 10),
        san=int(data.get("san") or 50),
        san_max=int(data.get("san_max") or data.get("san") or 50),
        mp=int(data.get("mp") or 10),
        mp_max=int(data.get("mp_max") or data.get("mp") or 10),
    )
    db.add(char)
    db.commit()
    db.refresh(char)
    return char


# ── 会话 ──
def create_session(
    db: Session,
    user_id: int,
    session_id: str,
    title: str = "未命名剧本",
    scenario: str = "",
    chapter: str = "",
    character: dict[str, Any] | None = None,
    scenario_id: str | None = None,
) -> GameSession:
    character_id = None
    if character:
        character_id = create_character(db, user_id, character).id

    gs = GameSession(
        id=session_id,
        user_id=user_id,
        character_id=character_id,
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
    db.delete(gs)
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
def update_state(db: Session, session_id: str, patch: dict[str, Any]) -> None:
    gs = db.get(GameState, session_id)
    if gs is None:
        gs = GameState(session_id=session_id, state={})
        db.add(gs)
    gs.state = {**(gs.state or {}), **patch}
    db.commit()


# ── 剧本 ──
def list_scenarios(db: Session) -> list[Scenario]:
    return list(db.scalars(select(Scenario).order_by(Scenario.title)))


def get_scenario(db: Session, scenario_id: str) -> Scenario | None:
    return db.get(Scenario, scenario_id)
