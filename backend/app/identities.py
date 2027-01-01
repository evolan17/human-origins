"""Login only through previously verified links. No implicit account matching."""

import hmac
import json
import os
import secrets
from typing import Literal
from urllib.parse import urlencode

import httpx
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .auth import (
    COOKIE,
    DB,
    Member,
    digest,
    find_user,
    hasher,
    limited,
    login_session,
    origin,
    redis,
    secure,
)
from .db import LinkedAccount, User

router = APIRouter(prefix="/auth/links")
Kind = Literal["sms", "wechat"]
NONCE = "__Host-login-nonce" if secure else "login-nonce"


def enabled():
    usable = len(os.getenv("IDENTITY_PEPPER", "")) >= 32
    return {
        "sms": usable
        and all(os.getenv("TWILIO_" + x) for x in ("ACCOUNT_SID", "AUTH_TOKEN", "VERIFY_SID")),
        "wechat": usable and bool(os.getenv("WECHAT_APP_ID") and os.getenv("WECHAT_APP_SECRET")),
    }


def identifier(kind, value):
    return hmac.digest(
        os.environ["IDENTITY_PEPPER"].encode(), f"{kind}:{value}".encode(), "sha256"
    ).hex()


def session_stamp(req):
    return digest(req.cookies.get(COOKIE, ""))


def authorize(req, db, password, kind):
    if not enabled()[kind]:
        raise HTTPException(503, "该登录方式暂未开通")
    limited("link:" + kind + ":" + req.client.host, 15, 600)
    if password is None:
        return ""
    user = find_user(db, req.cookies.get(COOKIE))
    if not user or user.role != "user":
        raise HTTPException(403, "请使用普通账号登录")
    limited("password:" + str(user.id), 8, 600)
    try:
        hasher.verify(user.password_hash, password)
    except VerifyMismatchError:
        raise HTTPException(403, "密码错误")
    return str(user.id)


def complete(req, res, db, uid, kind, identity):
    if uid:
        user = find_user(db, req.cookies.get(COOKIE))
        if not user or str(user.id) != uid or user.role != "user":
            raise HTTPException(403, "请重新登录后绑定")
        owner = db.get(User, user.id, with_for_update=True, populate_existing=True)
        if owner.disabled or owner.role != "user":
            raise HTTPException(403, "该账户无法绑定")
        db.add(LinkedAccount(user_id=user.id, kind=kind, identifier=identity))
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "已经绑定，请先解绑")
    else:
        user = db.scalar(
            select(User)
            .join(LinkedAccount)
            .where(
                LinkedAccount.identifier == identity,
                LinkedAccount.kind == kind,
                User.role == "user",
                ~User.disabled,
            )
            .with_for_update()
        )
        if not user:
            raise HTTPException(403, "请先通过邮箱登录并在账号设置中绑定")
        login_session(db, req, res, user)
    return True


class LinkRequest(BaseModel):
    password: str | None = Field(None, max_length=128)


@router.get("")
def methods(req: Request, db: DB) -> dict:
    user = find_user(db, req.cookies.get(COOKIE))
    return {
        **enabled(),
        "linked": list(db.scalars(select(LinkedAccount.kind).where(LinkedAccount.user_id == user.id)))
        if user
        else [],
    }


@router.delete("/{kind}")
def unlink(kind: Kind, data: LinkRequest, user: Member, db: DB) -> bool:
    limited("password:" + str(user.id), 8, 600)
    try:
        hasher.verify(user.password_hash, data.password or "")
    except VerifyMismatchError:
        raise HTTPException(403, "当前密码错误")
    db.execute(delete(LinkedAccount).where(LinkedAccount.user_id == user.id, LinkedAccount.kind == kind))
    db.commit()
    return True


class Phone(LinkRequest):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{6,14}$")


class Challenge(BaseModel):
    challenge: str = Field(pattern="^[0-9a-f]{48}$")
    code: str = Field(pattern="^[0-9]{4,10}$")


def twilio(method, data):
    try:
        sid = os.environ["TWILIO_VERIFY_SID"]
        res = httpx.post(
            "https://verify.twilio.com/v2/Services/" + sid + "/" + method,
            auth=(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]),
            data=data,
            timeout=10,
        )
        res.raise_for_status()
        return res.json()
    except ValueError, httpx.HTTPError:
        raise HTTPException(400, "短信服务未验证通过，请稍后重试")


@router.post("/sms")
def send(data: Phone, req: Request, db: DB) -> str:
    uid = authorize(req, db, data.password, "sms")
    identity = identifier("sms", data.phone)
    limited("send:" + identity, 3, 900)
    limited("send:total", 100, 3600)
    if not uid and not db.scalar(select(LinkedAccount.id).where(LinkedAccount.identifier == identity)):
        return secrets.token_hex(24)
    result = twilio("Verifications", {"To": data.phone, "Channel": "sms"})
    if result.get("status") != "pending" or not result.get("sid"):
        raise HTTPException(502, "短信未发送")
    token = secrets.token_hex(24)
    redis.setex("sms:" + token, 300, json.dumps([uid, identity, result["sid"], session_stamp(req)]))
    return token


@router.post("/confirm")
def confirm(data: Challenge, req: Request, res: Response, db: DB) -> bool:
    key = "sms:" + data.challenge
    limited("smscheck:" + req.client.host, 20, 600)
    limited("attempts:" + key, 5, 600)
    raw = redis.get(key)
    if not raw or not enabled()["sms"]:
        raise HTTPException(400, "验证码无效或已过期")
    uid, identity, sid, stamp = json.loads(raw)
    if stamp != session_stamp(req):
        raise HTTPException(403, "请在原会话完成验证")
    result = twilio("VerificationCheck", {"VerificationSid": sid, "Code": data.code})
    if (
        result.get("status") != "approved"
        or result.get("sid") != sid
        or identifier("sms", result.get("to", "")) != identity
        or redis.getdel(key) != raw
    ):
        raise HTTPException(400, "验证码无效或已过期")
    return complete(req, res, db, uid, "sms", identity)


@router.post("/wechat")
def wechat(data: LinkRequest, req: Request, res: Response, db: DB) -> str:
    uid = authorize(req, db, data.password, "wechat")
    state, nonce = secrets.token_hex(24), secrets.token_hex(24)
    redis.setex("wechat:" + state, 300, json.dumps([uid, digest(nonce), session_stamp(req)]))
    res.set_cookie(NONCE, nonce, httponly=True, samesite="lax", secure=secure, max_age=300)
    return (
        "https://open.weixin.qq.com/connect/qrconnect?"
        + urlencode(
            {
                "appid": os.environ["WECHAT_APP_ID"],
                "redirect_uri": origin + "/api/v1/auth/links/wechat/callback",
                "response_type": "code",
                "scope": "snsapi_login",
                "state": state,
            }
        )
        + "#wechat_redirect"
    )


@router.get("/wechat/callback")
def callback(req: Request, db: DB, code: str = "", state: str = ""):
    if not enabled()["wechat"] or not code or len(state) != 48 or len(code) > 512:
        raise HTTPException(400, "未获得有效授权")
    raw = redis.getdel("wechat:" + state)
    if not raw:
        raise HTTPException(400, "授权已过期")
    uid, nonce, stamp = json.loads(raw)
    if nonce != digest(req.cookies.get(NONCE, "")) or stamp != session_stamp(req):
        raise HTTPException(403, "请在原会话完成验证")
    try:
        appid = os.environ["WECHAT_APP_ID"]
        result = httpx.get(
            "https://api.weixin.qq.com/sns/oauth2/access_token",
            params={
                "appid": appid,
                "secret": os.environ["WECHAT_APP_SECRET"],
                "code": code,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        result.raise_for_status()
        payload = result.json()
        if not payload.get("openid") or not payload.get("access_token"):
            raise ValueError
    except httpx.HTTPError, ValueError:
        raise HTTPException(400, "微信授权失败，请返回重试")
    res = RedirectResponse(origin + "/me", status_code=303, headers={"Referrer-Policy": "no-referrer"})
    res.delete_cookie(NONCE, secure=secure)
    complete(req, res, db, uid, "wechat", identifier("wechat", appid + ":" + payload["openid"]))
    return res
