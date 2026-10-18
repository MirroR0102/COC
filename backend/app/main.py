"""服务入口。规则引擎结算数值；KP 图在出目之后才叙事。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.create import router as create_router
from app.api.game import router as game_router
from app.api.knowledge import router as knowledge_router
from app.api.routes import router
from app.api.rules import router as rules_router
from app.api.scenarios import router as scenarios_router
from app.api.sessions import router as sessions_router
from app.config import get_settings

app = FastAPI(
    title="旧日低语 · COC 守秘人服务",
    description="规则引擎结算检定、建卡、战斗与理智。KP 图只在出目之后叙事。条文检索只读本地章节，不改数值。示范剧本是原创短篇，只提供开场和场景。",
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
app.include_router(rules_router, prefix="/api")
app.include_router(create_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(game_router, prefix="/api")
app.include_router(knowledge_router, prefix="/api")
app.include_router(sessions_router, prefix="/api")
app.include_router(scenarios_router, prefix="/api")


@app.get("/")
def root() -> dict:
    return {
        "service": "coc-kp",
        "stage": "skeleton",
        "docs": "/docs",
        "health": "/api/health",
    }
