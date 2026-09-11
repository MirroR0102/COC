"""剧本元数据模型。

剧本正文分两层：
- 玩家可见（title/summary/intro/...）存在这里的表里，详情页直接展示；
- KP 专属正文（真相、线索链、NPC 秘密）只切块进 Chroma，不进数据库、不下发前端。
"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # slug，如 the-lighthouse
    title: Mapped[str] = mapped_column(String(128), index=True)
    author: Mapped[str] = mapped_column(String(64), default="")
    era: Mapped[str] = mapped_column(String(64), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    intro: Mapped[str] = mapped_column(Text, default="")

    players: Mapped[str] = mapped_column(String(32), default="1 人")
    duration: Mapped[str] = mapped_column(String(32), default="")
    difficulty: Mapped[str] = mapped_column(String(32), default="")
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)

    chunks: Mapped[int] = mapped_column(Integer, default=0)  # 已入库的 Chroma 分块数
    source_file: Mapped[str] = mapped_column(String(255), default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def to_dict(self) -> dict[str, Any]:
        """返回给前端的字段——不含任何 KP 专属剧透内容。"""
        return {
            "id": self.id,
            "title": self.title,
            "author": self.author,
            "era": self.era,
            "summary": self.summary,
            "intro": self.intro,
            "players": self.players,
            "duration": self.duration,
            "difficulty": self.difficulty,
            "tags": self.tags or [],
            "chunks": self.chunks,
        }

    def to_brief(self) -> dict[str, Any]:
        """列表视图：不含开场引子等长文本。"""
        data = self.to_dict()
        data.pop("intro", None)
        return data

    def __repr__(self) -> str:
        return f"<Scenario id={self.id!r} title={self.title!r}>"
