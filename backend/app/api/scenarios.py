"""剧本目录。正文是原创短篇，不在这里做检定。"""
from fastapi import APIRouter, HTTPException

from app.scenarios.loader import ScenarioNotFound, get_scenario, list_scenarios

router = APIRouter()


@router.get("/scenarios")
def index() -> dict:
    return {"scenarios": list_scenarios()}


@router.get("/scenarios/{scenario_id}")
def read(scenario_id: str) -> dict:
    try:
        return get_scenario(scenario_id)
    except ScenarioNotFound as exc:
        raise HTTPException(status_code=404, detail="剧本不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
