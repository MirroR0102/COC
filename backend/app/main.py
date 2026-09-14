"""COC 跑团 KP 服务入口。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.characters import router as characters_router
from app.api.creation import router as creation_router
from app.api.routes import router
from app.config import get_settings

app = FastAPI(
    title="旧日低语 · COC 守秘人服务",
    description="基于 LangGraph + Chroma + MySQL 的克苏鲁跑团 KP",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")
app.include_router(creation_router, prefix="/api")
app.include_router(characters_router, prefix="/api")

# 用户上传（头像等）静态托管
_uploads = get_settings().uploads_path
_uploads.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_uploads)), name="uploads")


@app.get("/")
def root() -> dict:
    return {"service": "coc-kp", "docs": "/docs", "health": "/api/health"}
