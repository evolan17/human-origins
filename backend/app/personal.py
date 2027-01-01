"""Account recovery, user-controlled study records and private exports."""

import json
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from typing import Literal
from uuid import UUID, uuid4

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select

from .auth import COOKIE, CSRF, DB, Member, digest, hasher, limited, origin, redis
from .catalog import published, require
from .conversations import LIVE, messages, own
from .db import Conversation, Favorite, Login, Notebook, Person, Personal, Run, Stage, User, Version, now
from .topics import entries, live

router = APIRouter()


def book(db, uid):
    user = db.scalar(
        select(User).where(User.id == uid).with_for_update().execution_options(populate_existing=True)
    )
    if not user or user.disabled:
        raise HTTPException(403, "账号已停用")
    row = db.scalar(select(Personal).where(Personal.user_id == uid))
    if not row:
        row = Personal(user_id=uid)
        db.add(row)
        db.flush()
    return row


def mail_enabled():
    return all(os.getenv("SMTP_" + k) for k in ("HOST", "FROM", "USER", "PASSWORD"))


def send_code(email, code, action):
    msg = EmailMessage()
    msg["Subject"] = "人间来处 · " + action
    msg["To"] = email
    msg["From"] = os.environ["SMTP_FROM"]
    msg.set_content(f"本次{action}验证码为 {code} ，十分钟内有效。如非本人操作，请忽略。")
    with smtplib.SMTP_SSL(
        os.environ["SMTP_HOST"],
        int(os.getenv("SMTP_PORT", "465")),
        timeout=10,
        context=ssl.create_default_context(),
    ) as smtp:
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)


def issue_code(user, kind):
    if not mail_enabled():
        raise HTTPException(503, "尚未配置发信服务")
    code = secrets.token_hex(12)
    key = "proof:" + kind + ":" + digest(code)
    redis.setex(key, 600, json.dumps([str(user.id), digest(user.password_hash)]))
    try:
        send_code(user.email, code, "验证邮箱" if kind == "verify" else "重置密码")
    except OSError, smtplib.SMTPException, ValueError:
        redis.delete(key)
        raise HTTPException(503, "邮件发送失败")


def redeem(db, kind, code, uid=None):
    proof = redis.getdel("proof:" + kind + ":" + digest(code.strip()))
    if proof:
        identifier, stamp = json.loads(proof)
        u = db.scalar(
            select(User)
            .where(User.id == UUID(identifier))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if u and not u.disabled and (not uid or u.id == uid) and digest(u.password_hash) == stamp:
            return u
    raise HTTPException(400, "验证码无效或已过期")


class Mail(BaseModel):
    email: EmailStr


class Code(BaseModel):
    code: str = Field(min_length=1, max_length=128)


class Reset(Code):
    password: str = Field(min_length=10, max_length=128)


class PasswordProof(BaseModel):
    password: str = Field(min_length=10, max_length=128)


class Change(PasswordProof):
    new_password: str = Field(min_length=10, max_length=128)


@router.get("/auth/methods")
def methods() -> dict:
    return {"mail": mail_enabled()}


@router.post("/auth/recover")
def recover(data: Mail, req: Request, db: DB) -> bool:
    email = data.email.lower()
    limited("recover:" + digest(email), 3, 900)
    limited("recover-ip:" + req.client.host, 15, 900)
    if not mail_enabled():
        raise HTTPException(503, "尚未配置发信服务")
    user = db.scalar(select(User).where(User.email == email, ~User.disabled))
    if user:
        try:
            issue_code(user, "reset")
        except HTTPException:
            pass
    return True


@router.post("/auth/reset")
def reset(data: Reset, db: DB, req: Request) -> bool:
    limited("reset-ip:" + req.client.host, 10, 600)
    user = redeem(db, "reset", data.code)
    user.password_hash = hasher.hash(data.password)
    db.execute(delete(Login).where(Login.user_id == user.id))
    db.commit()
    return True


@router.post("/account/request")
def request(user: Member) -> bool:
    limited("mail:" + str(user.id), 3, 900)
    issue_code(user, "verify")
    return True


@router.post("/account/confirm")
def confirm(user: Member, db: DB, data: Code) -> bool:
    limited("verify:" + str(user.id), 10, 600)
    redeem(db, "verify", data.code, user.id)
    book(db, user.id).verified = True
    db.commit()
    return True


def password(db, user, secret, response):
    limited("password:" + str(user.id), 8, 600)
    book(db, user.id)
    try:
        hasher.verify(user.password_hash, secret)
    except VerifyMismatchError:
        raise HTTPException(403, "当前密码错误")
    db.execute(delete(Login).where(Login.user_id == user.id))
    for k in (COOKIE, CSRF):
        response.delete_cookie(k, secure=origin.startswith("https:"))


@router.put("/account/password")
def change(data: Change, user: Member, db: DB, response: Response) -> bool:
    password(db, user, data.password, response)
    user.password_hash = hasher.hash(data.new_password)
    db.commit()
    return True


@router.delete("/account")
def close(data: PasswordProof, user: Member, db: DB, response: Response) -> bool:
    if user.role != "user":
        raise HTTPException(403, "编研账号须先移交权限")
    from .billing import verify_closure

    password(db, user, data.password, response)
    verify_closure(db, user.id)
    if db.scalar(
        select(Run.id).join(Conversation).where(Conversation.user_id == user.id, Run.state.in_(LIVE))
    ):
        raise HTTPException(409, "请先停止正在进行的对话")
    from .db import LinkedAccount

    for cls in (Conversation, Notebook, Favorite, Personal, LinkedAccount):
        db.execute(delete(cls).where(cls.user_id == user.id))
    user.email = f"closed-{uuid4()}@invalid.invalid"
    user.disabled = True
    user.password_hash = hasher.hash(secrets.token_urlsafe(32))
    db.commit()
    return True


class Checkpoint(BaseModel):
    slug: str = Field(max_length=56)
    state: Literal["reading", "finished", "remove"]


@router.put("/account/reading")
def track(user: Member, db: DB, data: Checkpoint) -> bool:
    b = book(db, user.id)
    p, v = require(db.execute(published.where(Person.slug == data.slug)).first())
    progress = dict(b.progress)
    prev = progress.pop(p.slug, {})
    if data.state != "remove":
        done = data.state == "finished" or (
            prev.get("state") == "finished" and prev.get("version") == str(v.id)
        )
        progress[p.slug] = {
            "state": "finished" if done else "reading",
            "version": str(v.id),
            "time": now().isoformat(),
        }
    b.progress = progress
    db.commit()
    return True


class Preference(BaseModel):
    cid: UUID
    note: str = Field(max_length=300, min_length=1)


@router.put("/account/memory")
def remember(data: Preference, user: Member, db: DB) -> bool:
    b = book(db, user.id)
    c = own(db, data.cid, user.id)
    if c.room_id or not data.note.strip():
        raise HTTPException(400, "仅限单人对话，偏好不能为空")
    v = db.get(Version, c.version_id)
    stage = db.get(Stage, c.stage_id)
    b.memories = {
        **b.memories,
        str(stage.id): {"label": f"{v.name} · {stage.label} · v{v.revision}", "note": data.note.strip()},
    }
    db.commit()
    return True


@router.delete("/account/memory/{stage_id}")
def forget(stage_id: UUID, user: Member, db: DB) -> bool:
    b = book(db, user.id)
    b.memories = {k: x for k, x in b.memories.items() if k != str(stage_id)}
    db.commit()
    return True


def recommend(db, uid, progress):
    known = set(progress)
    for cls in (Favorite, Conversation):
        known.update(db.scalars(select(Person.slug).join(cls).where(cls.user_id == uid)))
    if not known:
        return []
    people = {p.slug: v for p, v in db.execute(published)}
    known.intersection_update(people)
    related = {}
    for row in entries(db):
        topic = live(db, row)
        if not topic:
            continue
        members = {n.slug for n in topic.nodes if n.slug}
        if members & known:
            for slug in members - known:
                related.setdefault(slug, topic.title)
    rank = []
    for slug, v in people.items():
        if slug in known:
            continue
        era = sum(v.era == people[x].era for x in known)
        role = sum(v.identity == people[x].identity for x in known)
        if slug in related or era or role:
            reason = (
                "同读专题 · " + related[slug]
                if slug in related
                else ("同一身份 · " + v.identity if role else "同一时代 · " + v.era)
            )
            rank.append((slug, (slug in related, role, era), reason))
    rank.sort(key=lambda x: x[0])
    rank.sort(key=lambda x: x[1], reverse=True)
    return [{"slug": s, "name": people[s].name, "reason": r} for s, _, r in rank[:3]]


@router.get("/account")
def account(user: Member, db: DB) -> dict:
    row = db.scalar(select(Personal).where(Personal.user_id == user.id))
    progress = row.progress if row else {}
    names = {p.slug: (v.name, str(v.id)) for p, v in db.execute(published)}
    return {
        "recommendations": recommend(db, user.id, progress),
        "verified": bool(row and row.verified),
        "mail": mail_enabled(),
        "history": sorted(
            [
                dict(x, slug=k, name=names[k][0], changed=names[k][1] != x["version"])
                for k, x in progress.items()
                if k in names
            ],
            key=lambda r: r["time"],
            reverse=True,
        ),
        "memories": row.memories if row else {},
    }


@router.get("/conversations/{cid}/export")
def export(cid: UUID, user: Member, db: DB) -> str:
    c = own(db, cid, user.id)
    v = db.get(Version, c.version_id)
    text = [f"人间来处 · {v.name} / v{v.revision} · AI 模拟对话"]
    for msg in messages(cid, db, user):
        for b in msg.content:
            label = {"person": "人物模拟", "user": "我", "historian": "历史观察员"}.get(
                b.speaker, b.speaker
            )
            text.append(f"【{label}】{b.text}")
            for ref in b.citations:
                text.append(
                    f"据《{ref.title}》 {ref.locator} {origin}/sources/{ref.edition_id}#p-{ref.id}"
                )
    return "\n\n".join(text)
