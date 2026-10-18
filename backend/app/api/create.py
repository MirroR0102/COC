"""建卡顾问 HTTP。默认不调用模型，也不结算技能点。"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import get_settings
from app.create.advise import advise_character

router = APIRouter()


class AdviseIn(BaseModel):
    kind: str
    llm: bool = False
    context: dict = Field(default_factory=dict)
    q: str = ""
    tone: str = ""
    era: str = ""


@router.post("/create/advise")
def create_advise(body: AdviseIn) -> dict:
    try:
        return advise_character(body.model_dump(), settings=get_settings())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
