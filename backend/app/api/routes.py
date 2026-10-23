"""健康检查。stage 仍是 skeleton，便于原有自检；条文索引用 knowledge 字段单独报告。"""
from fastapi import APIRouter

from app.config import RULEBOOK_KB, get_settings
from app.db.mysql import auth_backend_name, mysql_health
from app.knowledge.chroma_index import chroma_health
from app.knowledge.search import index_status

router = APIRouter()


@router.get("/health")
def health() -> dict:
    keeper = RULEBOOK_KB / "keeper"
    investigator = RULEBOOK_KB / "investigator"
    try:
        knowledge = index_status()
    except OSError:
        knowledge = {"ready": False, "files": 0, "chunks": 0, "error": "规则库目录不可读", "backend": "keyword"}
    mysql_state, mysql_error = mysql_health()
    payload = {
        "status": "ok",
        "stage": "skeleton",
        "service": "coc-kp",
        "llm": "configured" if get_settings().openai_api_key.strip() else "unwired",
        "mysql": mysql_state,
        "chroma": chroma_health(),
        "auth": auth_backend_name(),
        "rulebook": {
            "root": "资料/rulebook-kb",
            "keeper": keeper.is_dir(),
            "investigator": investigator.is_dir(),
        },
        "knowledge": knowledge,
    }
    if mysql_error:
        payload["mysql_error"] = mysql_error
    return payload
