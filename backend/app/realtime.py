import asyncio
import json
import time
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import select

from .auth import COOKIE, find_user, limited, origin, redis
from .conversations import LIVE, accept, available, event, finalize, own, own_run, publish, stream
from .db import Run, Session, Version

router = APIRouter()


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    content: str | None = Field(None, min_length=1, max_length=1200)
    after: int = Field(0, ge=0, le=100000)
    turn: int | None = Field(None, ge=0)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protocol_version: Literal["1.0"]
    type: Literal["conversation.subscribe", "message.send", "agent.cancel", "run.resume", "ping"]
    request_id: UUID | None = None
    conversation_id: UUID | None = None
    run_id: UUID | None = None
    payload: Payload = Field(default_factory=Payload)


class Notification(BaseModel):
    protocol_version: Literal["1.0"]
    type: Literal[
        "message.accepted",
        "agent.started",
        "agent.progress",
        "message.block",
        "citation.added",
        "message.completed",
        "agent.completed",
        "agent.failed",
        "agent.cancelled",
        "snapshot.required",
        "pong",
        "error",
    ]
    event_id: str
    run_id: UUID | None
    conversation_id: UUID | None
    sequence: int
    timestamp: datetime
    payload: dict


def schema():
    from pydantic import TypeAdapter

    return TypeAdapter(Command | Notification).json_schema()


def authenticate(db, token):
    u = find_user(db, token)
    if not u:
        raise HTTPException(401, "会话已失效，请登录")
    return u.id


def lease(token, member):
    with Session() as db:
        uid = authenticate(db, token)
    key = "ws:" + str(uid)
    t = time.time()
    pipe = redis.pipeline()
    pipe.zremrangebyscore(key, 0, t - 55).zadd(key, {member: t}).expire(key, 65).zcard(key)
    if pipe.execute()[-1] > 6:
        redis.zrem(key, member)
        raise HTTPException(429, "连接数超限")
    return key


def process(token, cmd, subs):
    with Session() as db:
        uid = authenticate(db, token)
        limited("wsreq:" + str(uid), 180, 60)
        cid = cmd.conversation_id
        if cmd.type == "ping":
            return [event("pong")]
        if len(subs) >= 8 and cmd.run_id not in subs:
            raise HTTPException(429, "订阅过多")
        if cmd.type == "conversation.subscribe" and cid:
            own(db, cid, uid)
            r = db.scalar(select(Run).where(Run.conversation_id == cid, Run.state.in_(LIVE)))
            if r:
                subs[r.id] = cmd.payload.after
            return [event("pong", cid=cid)]
        if cmd.type == "message.send" and cid and cmd.request_id and cmd.payload.content:
            r, ack = accept(db, uid, cid, cmd.request_id, cmd.payload.content, cmd.payload.turn)
            subs.setdefault(r.id, 1)
            return [ack]
        if cmd.type in ("run.resume", "agent.cancel") and cmd.run_id:
            r = own_run(db, cmd.run_id, uid, cmd.type == "agent.cancel")
            if cid and r.conversation_id != cid:
                raise HTTPException(404, "会话不匹配")
            if cmd.type == "run.resume":
                subs[r.id] = cmd.payload.after
            else:
                subs.setdefault(r.id, cmd.payload.after)
                if r.state in LIVE:
                    r.cancel_requested = True
                    events = finalize(db, r, "cancelled") if r.state == "queued" else []
                    db.commit()
                    for e in events:
                        publish(e)
            return []
        raise HTTPException(422, "请求缺少必要字段")


def replay(token, subs):
    events = []
    with Session() as db:
        uid = authenticate(db, token)
        for rid, after in list(subs.items()):
            try:
                r = own_run(db, rid, uid)
            except HTTPException:
                del subs[rid]
                events.append(event("error", payload={"detail": "会话已删除"}))
                continue
            gap = not available(db, db.get(Version, r.version_id)) or after > r.sequence
            if not gap and after < r.sequence:
                try:
                    rows = redis.xrange(stream(rid), min=f"({after}-0", max=f"{r.sequence}-0")
                except RedisError:
                    rows = []
                for _, entry in rows:
                    value = json.loads(entry["data"])
                    if value["sequence"] != after + 1:
                        break
                    events.append(value)
                    after += 1
                subs[rid] = after
                gap = after != r.sequence
            if gap:
                events.append(event("snapshot.required", r))
            if gap or r.state not in LIVE:
                del subs[rid]
    return events


@router.websocket("/realtime")
async def realtime(ws: WebSocket):
    if ws.headers.get("origin") != origin:
        await ws.close(4403)
        return
    token = ws.cookies.get(COOKIE)
    member = str(uuid4())
    try:
        key = await asyncio.to_thread(lease, token, member)
    except HTTPException as exc:
        await ws.close(4401 if exc.status_code == 401 else 4429)
        return
    await ws.accept()
    subs = {}
    last = renew = time.monotonic()
    try:
        while True:
            events = []
            try:
                raw = await asyncio.wait_for(ws.receive_text(), 0.16 if subs else 10)
                last = time.monotonic()
                if len(raw) > 8192:
                    await ws.close(1009)
                    return
                cmd = Command.model_validate_json(raw)
                events = await asyncio.to_thread(process, token, cmd, subs)
            except TimeoutError:
                if time.monotonic() - last > 50:
                    await ws.close(1001)
                    return
            except ValidationError:
                events = [event("error", payload={"detail": "协议格式有误"})]
            except HTTPException as exc:
                if exc.status_code == 401:
                    raise
                events = [event("error", payload={"detail": exc.detail, "status": exc.status_code})]
            if time.monotonic() - renew > 15:
                await asyncio.to_thread(lease, token, member)
                renew = time.monotonic()
            if subs:
                events += await asyncio.to_thread(replay, token, subs)
            for e in events:
                await ws.send_json(e)
    except HTTPException:
        await ws.close(4401)
    except WebSocketDisconnect:
        pass
    except RedisError:
        await ws.close(1013)
    finally:
        await asyncio.to_thread(redis.zrem, key, member)
