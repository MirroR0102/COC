"""角色卡模型（COC7 调查员，字段全量对齐官方 7e 角色卡）。"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    name: Mapped[str] = mapped_column(String(64))
    occupation: Mapped[str] = mapped_column(String(64), default="")
    age: Mapped[int] = mapped_column(Integer, default=0)

    # 基本信息其余项（官方角色卡首栏）
    player_name: Mapped[str] = mapped_column(String(64), default="")
    gender: Mapped[str] = mapped_column(String(16), default="")
    residence: Mapped[str] = mapped_column(String(128), default="")
    birthplace: Mapped[str] = mapped_column(String(128), default="")
    era: Mapped[str] = mapped_column(String(64), default="")  # 时代/模组
    education_org: Mapped[str] = mapped_column(String(128), default="")  # 学历/组织
    notes: Mapped[str] = mapped_column(String(512), default="")

    # 八项基础属性 + 幸运：力量/体质/体型/敏捷/外貌/智力/意志/教育/幸运
    attrs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # 技能表：{"侦查": 50, "聆听": 40, ...}（最终值）
    skills: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # 技能分栏明细：{"侦查": {"职业": 20, "兴趣": 10}, ...}
    skill_alloc: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    hp: Mapped[int] = mapped_column(Integer, default=10)
    hp_max: Mapped[int] = mapped_column(Integer, default=10)
    san: Mapped[int] = mapped_column(Integer, default=50)
    san_max: Mapped[int] = mapped_column(Integer, default=50)
    mp: Mapped[int] = mapped_column(Integer, default=10)
    mp_max: Mapped[int] = mapped_column(Integer, default=10)

    # 背景故事 9 格（个人描述/思想与信念/重要之人/意义非凡之地/宝贵之物/特质/
    # 伤口与疤痕/恐惧症与狂躁症/神话典籍）
    background: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # 战斗表与装备资产（字段先对齐角色卡，编辑功能后续迭代）
    weapons: Mapped[list[Any]] = mapped_column(JSON, default=list)
    equipment: Mapped[str] = mapped_column(Text, default="")
    assets: Mapped[str] = mapped_column(Text, default="")
    growth: Mapped[str] = mapped_column(Text, default="")
    companions: Mapped[str] = mapped_column(Text, default="")

    # 头像（相对路径，如 avatars/xxx.png）与来源（manual/agent/photo/random）
    avatar: Mapped[str] = mapped_column(String(255), default="")
    origin: Mapped[str] = mapped_column(String(32), default="manual")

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
            "player": self.player_name or "",
            "gender": self.gender or "",
            "residence": self.residence or "",
            "birthplace": self.birthplace or "",
            "era": self.era or "",
            "education_org": self.education_org or "",
            "notes": self.notes or "",
            "attrs": self.attrs or {},
            "skills": self.skills or {},
            "skill_alloc": self.skill_alloc or {},
            "hp": self.hp,
            "hp_max": self.hp_max,
            "san": self.san,
            "san_max": self.san_max,
            "mp": self.mp,
            "mp_max": self.mp_max,
            "background": self.background or {},
            "weapons": self.weapons or [],
            "equipment": self.equipment or "",
            "assets": self.assets or "",
            "growth": self.growth or "",
            "companions": self.companions or "",
            "avatar": self.avatar or "",
            "origin": self.origin or "manual",
        }

    def __repr__(self) -> str:
        return f"<Character id={self.id} name={self.name!r}>"
