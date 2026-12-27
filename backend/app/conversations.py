from datetime import datetime
from typing import Literal
from uuid import UUID, uuid5

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from redis.exceptions import RedisError
from sqlalchemy import delete, func, select

from .auth import DB, Member, limited, redis
from .catalog import Card, Period, Proof, card, published, require
from .db import (
    Citation,
    Claim,
    Conversation,
    Document,
    Edition,
    Evidence,
    Message,
    Outbox,
    Passage,
    Person,
    Run,
    Session,
    Stage,
    User,
    Version,
    now,
)
from .gateway import safe_model
from .operations import options

router = APIRouter()
LIVE = ("queued", "running")


def config(db=None):
    policy = options(db).policy
    return {
        "provider": "openai-compatible",
        "model": policy.model,
        "budget": {
            **policy.model_dump(exclude={"model"}, exclude_none=True),
            "protocol": "blocks-v2",
        },
    }


class NewChat(BaseModel):
    stage_id: UUID
    person_id: UUID


class Ref(Proof):
    english: str | None = None
    claim_id: UUID
    body: str
    disputed: bool = False


class Block(BaseModel):
    kind: Literal["fact", "quote", "simulation", "reflection", "unknown", "user"]
    speaker: Literal["person", "historian", "user"]
    text: str
    citations: list[Ref]


class Snapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    conversation_id: UUID
    request_id: UUID
    version_id: UUID
    state: str
    provider: str
    model: str
    budget: dict
    sequence: int
    result: list[Block]
    failure: str | None
    cancel_requested: bool
    elapsed_ms: int | None


class Letter(BaseModel):
    id: UUID
    role: str
    seq: int
    created_at: datetime
    run_id: UUID
    state: str
    failure: str | None
    content: list[Block]


class Chat(BaseModel):
    id: UUID
    person: Card
    stage: Period
    created_at: datetime
    active: Snapshot | None
    available: bool


def own(db, cid, uid, lock=False):
    stmt = select(Conversation).where(Conversation.id == cid, Conversation.user_id == uid)
    return require(db.scalar(stmt.with_for_update() if lock else stmt))


def own_run(db, rid, uid, lock=False):
    stmt = select(Run).join(Conversation).where(Run.id == rid, Conversation.user_id == uid)
    return require(db.scalar(stmt.with_for_update(of=Run) if lock else stmt))


def available(db, v):
    if v.state not in ("published", "historical") or db.get(Person, v.person_id).archived:
        return False
    forbidden = (
        select(Claim.id)
        .join(Evidence)
        .join(Passage)
        .join(Edition)
        .join(Document)
        .where(Claim.version_id == v.id, (~Edition.allowed) | Document.withdrawn)
    )
    return db.scalar(forbidden) is None


def hidden():
    return [
        {
            "kind": "unknown",
            "speaker": "historian",
            "text": "史料或档案已撤回，相关回复及引用不再展示。",
            "citations": [],
        }
    ]


def snapshot(db, r):
    s = Snapshot.model_validate(r)
    s.budget = {k: v for k, v in s.budget.items() if k not in ("input_price", "output_price")}
    s.model = safe_model(s.model)
    if s.provider != "openai-compatible":
        s.provider = "未识别"
    if not available(db, db.get(Version, r.version_id)):
        return s.model_copy(update={"result": [Block(**b) for b in hidden()]})
    return s


def view(db, c):
    v = db.get(Version, c.version_id)
    r = db.scalar(select(Run).where(Run.conversation_id == c.id, Run.state.in_(LIVE)))
    p = card(db.get(Person, c.person_id), v)
    ok = available(db, v)
    if not ok:
        p.bio = p.coverage = "档案已撤回"
        p.unknowns = []
    return Chat(
        id=c.id,
        person=p,
        stage=db.get(Stage, c.stage_id),
        created_at=c.created_at,
        active=snapshot(db, r) if r else None,
        available=ok,
    )


@router.post("/conversations")
def create(data: NewChat, db: DB, user: Member) -> Chat:
    p, v = require(db.execute(published.where(Person.id == data.person_id)).first())
    stage = require(db.get(Stage, data.stage_id))
    if stage.version_id != v.id:
        raise HTTPException(409, "档案已更新，请重新选择阶段")
    c = Conversation(user_id=user.id, person_id=p.id, version_id=v.id, stage_id=stage.id)
    db.add(c)
    db.commit()
    return view(db, c)


@router.get("/conversations")
def chats(db: DB, user: Member) -> list[Chat]:
    return [
        view(db, c)
        for c in db.scalars(
            select(Conversation)
            .where(Conversation.user_id == user.id, Conversation.room_id.is_(None))
            .order_by(Conversation.created_at.desc())
        )
    ]


@router.get("/conversations/{cid}")
def read(cid: UUID, db: DB, user: Member) -> Chat:
    return view(db, own(db, cid, user.id))


@router.delete("/conversations/{cid}")
def erase(cid: UUID, db: DB, user: Member) -> bool:
    if own(db, cid, user.id, True).room_id:
        raise HTTPException(409, "请从圆桌记录中删除整场讨论")
    runs = db.scalars(select(Run.id).where(Run.conversation_id == cid)).all()
    db.execute(delete(Conversation).where(Conversation.id == cid))
    db.commit()
    if runs:
        try:
            redis.delete(*(stream(rid) for rid in runs))
        except RedisError:
            pass
    return True


@router.get("/conversations/{cid}/messages")
def messages(cid: UUID, db: DB, user: Member) -> list[Letter]:
    c = own(db, cid, user.id)
    ok = available(db, db.get(Version, c.version_id))
    return [
        Letter(
            id=m.id,
            role=m.role,
            seq=m.seq,
            created_at=m.created_at,
            run_id=r.id,
            state=r.state,
            failure=r.failure,
            content=m.content if ok or m.role == "user" else hidden(),
        )
        for m, r in db.execute(
            select(Message, Run).join(Run).where(Message.conversation_id == cid).order_by(Message.seq)
        )
    ]


@router.get("/runs/{rid}")
def run_info(rid: UUID, db: DB, user: Member) -> Snapshot:
    return snapshot(db, own_run(db, rid, user.id))


def event(kind, r=None, payload=None, seq=None, cid=None):
    n = seq if seq is not None else r.sequence if r else 0
    return {
        "protocol_version": "1.0",
        "type": kind,
        "event_id": str(uuid5(r.id, str(n))) if r and n else str(now().timestamp()),
        "sequence": n,
        "conversation_id": str(r.conversation_id) if r else str(cid) if cid else None,
        "run_id": str(r.id) if r else None,
        "timestamp": now().isoformat(),
        "payload": payload or {},
    }


def stream(rid):
    return "origins:events:" + str(rid)


def publish(e):
    import json

    try:
        key = stream(e["run_id"])
        redis.pipeline().xadd(
            key,
            {"data": json.dumps(e, ensure_ascii=False)},
            id=f"{e['sequence']}-0",
            maxlen=128,
            approximate=False,
        ).expire(key, 3600).execute()
    except RedisError:
        # Gaps or outage: clients fetch PostgreSQL snapshot.
        pass


def accept(db, uid, cid, req, content, turn=None):
    db.get(User, uid, with_for_update=True)
    c = own(db, cid, uid, True)
    r = db.scalar(select(Run).where(Run.conversation_id == cid, Run.request_id == req))
    if not r:
        if c.room_id:
            members = db.scalars(
                select(Conversation).where(
                    Conversation.room_id == c.room_id, Conversation.user_id == uid
                )
            ).all()
            if not all(available(db, db.get(Version, m.version_id)) for m in members):
                raise HTTPException(409, "圆桌档案已撤回")
            finished = select(Run).where(
                Run.conversation_id.in_([m.id for m in members]), Run.state == "completed"
            )
            count = db.scalar(select(func.count()).select_from(finished.subquery()))
            if count != turn or c.seat != count % len(members):
                raise HTTPException(409, "轮次已更新，请重新进入圆桌")
            if c.seat:
                last = db.scalar(finished.order_by(Run.created_at.desc()).limit(1))
                question = db.scalar(
                    select(Message).where(Message.run_id == last.id, Message.role == "user")
                )
                if question.content[0]["text"] != content:
                    raise HTTPException(409, "本轮问题不能更改")
        if not available(db, db.get(Version, c.version_id)):
            raise HTTPException(409, "当前档案已撤回")
        if db.scalar(
            select(Run).join(Conversation).where(Conversation.user_id == uid, Run.state.in_(LIVE))
        ):
            raise HTTPException(409, "已有对话正在生成，请先停止或稍后重试")
        limited("model:" + str(uid), 30, 60)
        r = Run(conversation_id=cid, version_id=c.version_id, request_id=req, **config(db))
        db.add(r)
        db.flush()
        db.add_all(
            [
                Message(
                    conversation_id=cid,
                    run_id=r.id,
                    role="user",
                    seq=c.next_seq,
                    content=[{"kind": "user", "speaker": "user", "text": content, "citations": []}],
                ),
                Outbox(run_id=r.id),
            ]
        )
        c.next_seq += 2
        db.commit()
    ack = event("message.accepted", r, {"request_id": str(req)}, 1)
    publish(ack)
    return r, ack


def record(r, kind, payload=None):
    r.sequence += 1
    return event(kind, r, payload)


def finalize(db, r, state, error=None):
    if r.state not in LIVE:
        return []
    if r.cancel_requested:
        state, error = "cancelled", "已停止生成"
    r.state = state
    r.failure = error
    r.elapsed_ms = int((now() - r.created_at).total_seconds() * 1000)
    events = []
    if state == "completed":
        seq = db.scalar(select(Message.seq).where(Message.run_id == r.id, Message.role == "user"))
        m = Message(
            conversation_id=r.conversation_id,
            run_id=r.id,
            seq=seq + 1,
            role="assistant",
            content=r.result,
        )
        db.add(m)
        db.flush()
        refs = {(p["claim_id"], p["id"], p["edition_id"]) for b in r.result for p in b["citations"]}
        for claim, pid, eid in refs:
            db.add(
                Citation(
                    message_id=m.id,
                    claim_id=UUID(claim),
                    passage_id=UUID(pid),
                    document_version_id=UUID(eid),
                )
            )
        events.append(record(r, "message.completed", {"message_id": str(m.id)}))
    else:
        r.result = []
    events.append(
        record(
            r,
            "agent." + ("failed" if state == "interrupted" else state),
            {"state": state, "error": error},
        )
    )
    return events


def transition(rid, kind, payload=None):
    with Session.begin() as db:
        r = db.get(Run, rid, with_for_update=True)
        if not r or r.state not in LIVE:
            return False
        if kind == "claim" and r.state != "queued":
            return False
        if r.cancel_requested:
            events = finalize(db, r, "cancelled")
        elif not available(db, db.get(Version, r.version_id)):
            events = finalize(db, r, "failed", "档案或史料已撤回")
        elif kind == "claim":
            r.state = "running"
            r.started_at = now()
            events = [record(r, "agent.started")]
        elif kind in ("failed", "completed", "interrupted"):
            events = finalize(db, r, kind, payload)
        elif kind == "fallback":
            r.budget = {**r.budget, "degraded": True}
            events = [record(r, "agent.progress", {"stage": "模型格式未通过，改用已核验证据"})]
        elif kind == "block":
            r.result = [*r.result, payload]
            events = [record(r, "message.block", {"block": payload})]
            if payload["citations"]:
                events.append(record(r, "citation.added", {"citations": payload["citations"]}))
        else:
            events = [record(r, "agent.progress", {"stage": kind})]
    for e in events:
        publish(e)
    return r.state == "running"
