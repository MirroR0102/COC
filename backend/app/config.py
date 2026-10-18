"""本地配置。骰点不读这些密钥。OPENAI_* 只在 KP 请求明确要求 llm 时用来改写已结算的叙事。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
RULEBOOK_KB = REPO_ROOT / "资料" / "rulebook-kb"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    cors_origins: str = "http://localhost:5173"
    openai_base_url: str = "https://api.deepseek.com"
    openai_api_key: str = ""
    openai_model: str = "deepseek-chat"
    coc_mysql_enabled: bool = False
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_db: str = "coc_trpg"
    coc_chroma_enabled: bool = False
    chroma_persist_dir: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def chroma_path(self) -> Path:
        raw = self.chroma_persist_dir.strip()
        if not raw:
            return BACKEND_DIR / "chroma_db"
        path = Path(raw)
        if path.is_absolute():
            return path
        return (BACKEND_DIR / path).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
