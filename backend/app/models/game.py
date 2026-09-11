"""跑团会话 / 消息 / 游戏状态快照。"""
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class GameSession(Base):
    """一次跑团存档（id 用 UUID 字符串，与前端路由 /game/:sessionId 一致）。"""

    __tablename__ = "game_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    character_id: Mapped[int | None] = mapped_column(
        ForeignKey("characters.id", ondelete="SET NULL"), nullable=True
    )
    scenario_id: Mapped[str | None] = mapped_column(
        ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(128), default="未命名剧本")
    scenario: Mapped[str] = mapped_column(String(128), default="")
    chapter: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | finished

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="sessions")  # noqa: F821
    character: Mapped["Character | None"] = relationship()  # noqa: F821
    messages: Mapped[list["GameMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="GameMessage.id"
    )
    state: Mapped["GameState | None"] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )

    def to_dict(self, with_character: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "scenario": self.scenario,
            "scenario_id": self.scenario_id,
            "chapter": self.chapter,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if with_character:
            data["character"] = self.character.to_dict() if self.character else None
        return data

    def __repr__(self) -> str:
        return f"<GameSession id={self.id!r} title={self.title!r}>"


class GameMessage(Base):
    """对话消息（KP 旁白 / 玩家行动 / 系统检定）。"""

    __tablename__ = "game_messages"
    __table_args__ = (Index("ix_game_messages_session_id_id", "session_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE")
    )

    role: Mapped[str] = mapped_column(String(16))  # kp | player | system
    content: Mapped[str] = mapped_column(Text, default="")
    roll_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    session: Mapped["GameSession"] = relationship(back_populates="messages")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "roll": self.roll_data,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<GameMessage id={self.id} role={self.role!r}>"


class GameState(Base):
    """游戏状态快照：场景、线索、NPC、标记位等（一个会话一条）。"""

    __tablename__ = "game_states"

    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    session: Mapped["GameSession"] = relationship(back_populates="state")

    def __repr__(self) -> str:
        return f"<GameState session_id={self.session_id!r}>"
