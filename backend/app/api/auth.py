"""注册、登录和退出。规则接口不经过这里。"""
from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel

from app.auth.store import AuthError, login_user, register_user, revoke_token, user_from_token

router = APIRouter()


class Credentials(BaseModel):
    username: str = ""
    password: str = ""


def user_from_authorization(authorization: str | None) -> dict | None:
    """没有 Authorization 时视为匿名。带了但无效则 401。"""
    if authorization is None or not str(authorization).strip():
        return None
    scheme, _, token = str(authorization).strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="需要 Bearer token")
    user = user_from_token(token.strip())
    if user is None:
        raise HTTPException(status_code=401, detail="登录已失效")
    return user


def bearer_token(authorization: str | None) -> str:
    if authorization is None:
        raise HTTPException(status_code=401, detail="需要登录")
    scheme, _, token = str(authorization).strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="需要 Bearer token")
    return token.strip()


@router.post("/auth/register")
def register(body: Credentials) -> dict:
    try:
        return {"user": register_user(body.username, body.password)}
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


@router.post("/auth/login")
def login(body: Credentials) -> dict:
    try:
        return login_user(body.username, body.password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


@router.get("/auth/me")
def me(authorization: str | None = Header(default=None)) -> dict:
    user = user_from_authorization(authorization)
    if user is None:
        raise HTTPException(status_code=401, detail="需要登录")
    return {"user": user}


@router.post("/auth/logout", status_code=204)
def logout(authorization: str | None = Header(default=None)) -> Response:
    token = bearer_token(authorization)
    try:
        revoke_token(token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
    return Response(status_code=204)
