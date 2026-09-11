"""角色卡模型（COC7 调查员）。"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    name: Mapped[str] = mapped_column(String(64))
    occupation: Mapped[str] = mapped_column(String(64), default="")
    age: Mapped[int] = mapped_column(Integer, default=0)

    # 八项基础属性：力量/体质/体型/敏捷/外貌/智力/意志/教育
    attrs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # 技能表：{"侦查": 50, "聆听": 40, ...}
    skills: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    hp: Mapped[int] = mapped_column(Integer, default=10)
    hp_max: Mapped[int] = mapped_column(Integer, default=10)
    san: Mapped[int] = mapped_column(Integer, default=50)
    san_max: Mapped[int] = mapped_column(Integer, default=50)
    mp: Mapped[int] = mapped_column(Integer, default=10)
    mp_max: Mapped[int] = mapped_column(Integer, default=10)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="characters")  # noqa: F821

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "occupation": self.occupation,
            "age": self.age,
            "attrs": self.attrs or {},
            "skills": self.skills or {},
            "hp": self.hp,
            "hp_max": self.hp_max,
            "san": self.san,
            "san_max": self.san_max,
            "mp": self.mp,
            "mp_max": self.mp_max,
        }

    def __repr__(self) -> str:
        return f"<Character id={self.id} name={self.name!r}>"
