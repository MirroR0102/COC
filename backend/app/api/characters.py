"""角色卡 CRUD：保存 / 列表 / 详情 / 更新 / 删除。

保存时统一做两件事：
1. 规则校验（`app.rules.creation.validate_character`）；
2. 派生值重算（HP/MP/SAN 以属性为准，服务端权威，不信任前端传入）。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import crud
from app.db.session import get_db
from app.rules import creation as C

router = APIRouter(prefix="/characters", tags=["characters"])


def _finalize(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """补默认、clamp 越界值、重算派生值、跑规则校验。"""
    attrs: dict[str, int] = {}
    for key, raw in (data.get("attrs") or {}).items():
        try:
            attrs[key] = int(raw)
        except (TypeError, ValueError):
            continue
    for key in C.ATTR_ORDER:
        attrs.setdefault(key, 50)
    attrs.setdefault(C.LUCK, 50)

    skills: dict[str, int] = {}
    for key, raw in (data.get("skills") or {}).items():
        if key not in C.SKILL_BASES:
            continue
        try:
            skills[key] = max(0, min(C.SKILL_MAX, int(raw)))
        except (TypeError, ValueError):
            continue

    out = dict(data)
    out["attrs"] = attrs
    out["skills"] = skills
    try:
        out["age"] = int(out.get("age") or 30)
    except (TypeError, ValueError):
        out["age"] = 30

    derived = C.derive(attrs, out["age"])
    out.update(
        hp=derived["hp"],
        hp_max=derived["hp_max"],
        san=derived["san"],
        san_max=derived["san_max"],
        mp=derived["mp"],
        mp_max=derived["mp_max"],
    )
    return out, C.validate_character(out)


@router.get("")
@router.get("/")
def list_characters(db: Session = Depends(get_db)) -> dict:
    """我的调查员列表（自动清理旧局内副本标记）。"""
    user = crud.ensure_demo_user(db)
    try:
        crud.reconcile_character_origins(db, user.id)
    except Exception:
        pass
    return {"items": [c.to_dict() for c in crud.list_characters(db, user.id)]}


@router.post("")
@router.post("/", status_code=201)
def create_character(payload: dict[str, Any], db: Session = Depends(get_db)) -> dict:
    """保存新调查员。"""
    user = crud.ensure_demo_user(db)
    data, check = _finalize(payload)
    if check["errors"]:
        raise HTTPException(status_code=400, detail="；".join(check["errors"]))
    char = crud.create_character(db, user.id, data)
    result = char.to_dict()
    result["warnings"] = check["warnings"]
    return {"character": result}


@router.get("/{character_id}")
def get_character(character_id: int, db: Session = Depends(get_db)) -> dict:
    char = crud.get_character(db, character_id)
    if char is None:
        raise HTTPException(status_code=404, detail="角色卡不存在")
    return {"character": char.to_dict()}


@router.put("/{character_id}")
def update_character(character_id: int, payload: dict[str, Any], db: Session = Depends(get_db)) -> dict:
    data, check = _finalize(payload)
    if check["errors"]:
        raise HTTPException(status_code=400, detail="；".join(check["errors"]))
    char = crud.update_character(db, character_id, data)
    if char is None:
        raise HTTPException(status_code=404, detail="角色卡不存在")
    result = char.to_dict()
    result["warnings"] = check["warnings"]
    return {"character": result}


@router.delete("/{character_id}")
def delete_character(character_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        if not crud.delete_character(db, character_id):
            raise HTTPException(status_code=404, detail="角色卡不存在")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"ok": True}
