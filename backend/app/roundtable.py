from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from sqlalchemy import delete, select

from .auth import DB, Member, limited, redis
from .catalog import published, require
from .conversations import Chat, Letter, messages, stream, view
from .db import Conversation, Run, Stage, User, Version

router = APIRouter()


class Seating(BaseModel):
    stages: list[UUID] = Field(min_length=2, max_length=4)


class Room(BaseModel):
    id: UUID
    names: list[str]
    created_at: datetime


class Turn(BaseModel):
    seat: int
    question: str
    response: Letter | None
    failure: str | None


class Discussion(BaseModel):
    id: UUID
    seats: list[Chat]
    turns: list[Turn]
    completed: int
    question: str


def seats(db, uid, room_id):
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.room_id == room_id, Conversation.user_id == uid)
        .order_by(Conversation.seat)
    ).all()
    if not rows:
        raise HTTPException(404, "未找到圆桌")
    return rows


@router.get("/rooms")
def rooms(db: DB, user: Member) -> list[Room]:
    listed = {}
    for c, v in db.execute(
        select(Conversation, Version)
        .join(Version, Version.id == Conversation.version_id)
        .where(Conversation.user_id == user.id, Conversation.room_id.is_not(None))
        .order_by(Conversation.created_at.desc())
    ):
        listed.setdefault(c.room_id, Room(id=c.room_id, names=[], created_at=c.created_at)).names.insert(
            0, v.name
        )
    return list(listed.values())


@router.get("/rooms/{rid}")
def discussion(rid: UUID, db: DB, user: Member) -> Discussion:
    members = seats(db, user.id, rid)
    turns = []
    completed = 0
    question = ""
    for c in members:
        letters = messages(c.id, db, user)
        replies = {m.run_id: m for m in letters if m.role == "assistant"}
        for m in letters:
            if m.role == "user":
                turns.append(
                    (
                        m.created_at,
                        Turn(
                            seat=c.seat,
                            question=m.content[0].text,
                            response=replies.get(m.run_id),
                            failure=m.failure,
                        ),
                    )
                )
    ordered = [t for _, t in sorted(turns, key=lambda pair: pair[0])]
    for t in ordered:
        if t.response:
            completed += 1
            question = t.question if completed % len(members) else ""
    return Discussion(
        id=rid,
        seats=[view(db, c) for c in members],
        turns=ordered,
        completed=completed,
        question=question,
    )


@router.post("/rooms")
def create(data: Seating, db: DB, user: Member) -> Discussion:
    limited("rooms:" + str(user.id), 20, 60)
    rid = uuid4()
    seen = set()
    for i, sid in enumerate(data.stages):
        s = require(db.get(Stage, sid))
        p, v = require(db.execute(published.where(Version.id == s.version_id)).first())
        if p.id in seen:
            raise HTTPException(422, "请为每个席位选择不同的人物")
        seen.add(p.id)
        db.add(
            Conversation(
                user_id=user.id, person_id=p.id, version_id=v.id, stage_id=s.id, room_id=rid, seat=i
            )
        )
    db.commit()
    return discussion(rid, db, user)


@router.delete("/rooms/{rid}")
def remove(rid: UUID, db: DB, user: Member) -> bool:
    db.get(User, user.id, with_for_update=True)
    ids = [c.id for c in seats(db, user.id, rid)]
    keys = [stream(r) for r in db.scalars(select(Run.id).where(Run.conversation_id.in_(ids)))]
    db.execute(delete(Conversation).where(Conversation.id.in_(ids)))
    db.commit()
    if keys:
        try:
            redis.delete(*keys)
        except RedisError:
            pass
    return True
