import hashlib
import os
import secrets
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from redis import Redis
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import Login, User, database, now

router = APIRouter()
DB = Annotated[Session, Depends(database)]
hasher = PasswordHasher()
origin = os.getenv("APP_ORIGIN", "http://localhost:8080")
secure = os.getenv("APP_ENV") == "production" or origin.startswith("https:")
redis = Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:56379/0"), decode_responses=True, socket_timeout=3
)
COOKIE = "__Host-origins" if secure else "origins"
CSRF = "__Host-csrf" if secure else "csrf"


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def limited(key, n, seconds):
    count, _ = redis.pipeline().incr(key).expire(key, seconds, nx=True).execute()
    if count > n:
        raise HTTPException(429, "操作频繁，请稍后再试")


def find_user(db, token):
    if not token:
        return None
    return db.scalar(
        select(User)
        .join(Login)
        .where(
            Login.token_hash == digest(token), ~Login.revoked, Login.expires_at > now(), ~User.disabled
        )
    )


def current(db: DB, req: Request):
    user = find_user(db, req.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "请先登录")
    return user


Member = Annotated[User, Depends(current)]


def require_admin(user: Member):
    if user.role != "admin":
        raise HTTPException(403, "需要管理权限")
    return user


Admin = Annotated[User, Depends(require_admin)]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    role: str


def guard(req: Request):
    if req.method not in ("GET", "HEAD", "OPTIONS"):
        token = req.cookies.get(COOKIE)
        csrf = req.cookies.get(CSRF, "")
        sent = req.headers.get("x-csrf-token", "")
        if (
            req.headers.get("origin") != origin
            or len(csrf) != 64
            or not sent.isascii()
            or not secrets.compare_digest(csrf.encode(), sent.encode())
            or (token and csrf != digest("csrf:" + token))
        ):
            raise HTTPException(403, "安全校验失败，请刷新后再试")


def issue(res, key, value, private=False):
    res.set_cookie(key, value, httponly=private, samesite="lax", secure=secure, max_age=604800)


@router.get("/auth/me")
def me(req: Request, res: Response, db: DB) -> Account | None:
    token = req.cookies.get(COOKIE)
    issue(
        res, CSRF, digest("csrf:" + token) if token else req.cookies.get(CSRF) or secrets.token_hex(32)
    )
    return find_user(db, token)


def revoke(req, db):
    token = req.cookies.get(COOKIE)
    if token:
        db.execute(update(Login).where(Login.token_hash == digest(token)).values(revoked=True))


@router.post("/auth/logout")
def logout(req: Request, res: Response, db: DB) -> bool:
    revoke(req, db)
    db.commit()
    for key in (COOKIE, CSRF):
        res.delete_cookie(key, secure=secure)
    return True


def sign_in(data, req, res, db, register):
    email = data.email.lower()
    limited("auth:" + digest(email), 12, 300)
    limited("ip:" + digest(req.client.host if req.client else "unknown"), 100, 60)
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if register:
        if user:
            raise HTTPException(409, "邮箱已注册")
        user = User(email=email, password_hash=hasher.hash(data.password), role="user")
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            raise HTTPException(409, "邮箱已注册")
    else:
        try:
            if not user or not hasher.verify(user.password_hash, data.password):
                raise VerifyMismatchError
        except VerifyMismatchError:
            raise HTTPException(401, "邮箱或密码有误")
        if user.disabled:
            raise HTTPException(403, "账号已停用")
    return login_session(db, req, res, user)


def login_session(db, req, res, user):
    revoke(req, db)
    token = secrets.token_urlsafe(48)
    db.add(Login(user_id=user.id, token_hash=digest(token), expires_at=now() + timedelta(days=7)))
    db.commit()
    issue(res, COOKIE, token, True)
    issue(res, CSRF, digest("csrf:" + token))
    return user


@router.post("/auth/register")
def register(data: Credentials, req: Request, res: Response, db: DB) -> Account:
    return sign_in(data, req, res, db, True)


@router.post("/auth/login")
def login(data: Credentials, req: Request, res: Response, db: DB) -> Account:
    return sign_in(data, req, res, db, False)
