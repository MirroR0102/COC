"""全局配置：读取 backend/.env，环境变量大小写不敏感。

.env 与 Chroma 数据目录都按「本文件所在位置」解析为绝对路径，
因此无论从哪个工作目录启动服务，配置都能正确加载。
"""
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM：在线 API（OpenAI 兼容）或本地 Ollama ──
    # 环境变量 / .env 中写 OPENAI_* 或 DEEPSEEK_* 均可，两者等价
    llm_provider: str = "openai"  # openai | ollama
    openai_base_url: str = Field(
        default="https://api.deepseek.com",
        validation_alias=AliasChoices("OPENAI_BASE_URL", "DEEPSEEK_BASE_URL"),
    )
    openai_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("OPENAI_API_KEY", "DEEPSEEK_API_KEY"),
    )
    openai_model: str = Field(
        default="deepseek-chat",
        validation_alias=AliasChoices("OPENAI_MODEL", "DEEPSEEK_MODEL"),
    )
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"

    # ── 上传与头像 ──
    uploads_dir: str = "./uploads"  # 相对 backend/
    avatar_max_mb: float = 5.0

    # ── 视觉识别 / 图片审核 / 生图（可选服务；未配 Key 时相关功能返回"未配置"）──
    vision_provider: str = "zhipu"  # zhipu | dashscope | ollama | none
    vision_model: str = ""  # 留空用各提供商默认（zhipu: glm-4v-flash / dashscope: qwen-vl-plus / ollama: llava）
    zhipu_api_key: str = ""
    dashscope_api_key: str = ""
    image_provider: str = "zhipu"  # zhipu | dashscope | none
    image_model: str = ""  # 留空用默认（zhipu: cogview-3-flash / dashscope: wanx2.1-t2i-turbo）

    # ── MySQL ──
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_db: str = "coc_trpg"

    # ── Chroma ──
    chroma_persist_dir: str = "./chroma_db"

    # ── 服务 ──
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def chroma_path(self) -> Path:
        """Chroma 持久化目录的绝对路径（相对值以 backend/ 为基准）。"""
        p = Path(self.chroma_persist_dir)
        return p if p.is_absolute() else BACKEND_DIR / p

    @property
    def uploads_path(self) -> Path:
        """上传目录的绝对路径（相对值以 backend/ 为基准）。"""
        p = Path(self.uploads_dir)
        return p if p.is_absolute() else BACKEND_DIR / p


@lru_cache
def get_settings() -> Settings:
    return Settings()
