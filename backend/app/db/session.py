"""MySQL 访问层（骨架）。

- SQLAlchemy 2.0 + PyMySQL，惰性初始化：服务启动不依赖 MySQL 在线
- ORM 模型（users / characters / sessions / messages / game_state）
  在后续迭代补充，届时用 Base 派生并在启动时 create_all
"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def _build_url() -> str:
    s = get_settings()
    auth = f"{s.mysql_user}:{s.mysql_password}@" if s.mysql_password else f"{s.mysql_user}@"
    return f"mysql+pymysql://{auth}{s.mysql_host}:{s.mysql_port}/{s.mysql_db}?charset=utf8mb4"


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(_build_url(), pool_pre_ping=True, echo=False)
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine


def get_session() -> Session:
    """新建一个 ORM 会话（需在 with 块中使用）。"""
    if _SessionLocal is None:
        get_engine()
    return _SessionLocal()


def ping_mysql() -> bool:
    """探测 MySQL 连通性（/health 用），失败不抛异常。"""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db():
    """FastAPI 依赖：提供 ORM 会话。

    MySQL 不可用时直接返回 503，前端据此提示（而不是 500 白屏）。
    """
    from fastapi import HTTPException

    try:
        db = get_session()
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"数据库不可用：{exc}") from exc

    try:
        yield db
    finally:
        db.close()
