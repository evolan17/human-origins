"""Curated relations always resolve against the current public evidence."""

from typing import Annotated
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select

from .auth import DB, Admin
from .catalog import Relation, Topic, TopicNode, fact, printing, published, require
from .db import Claim, Person, Setting, Version
from .editor import save

router = APIRouter()
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{1,55}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


class Connection(BaseModel):
    claim_id: UUID
    label: Label
    person_id: UUID | None = None


class Curation(BaseModel):
    slug: Slug
    title: Label
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
    links: list[Connection] = Field(min_length=1, max_length=30)


class TopicDraft(Curation):
    revision: int


class TopicRow(BaseModel):
    draft: TopicDraft
    published: bool
    visible: bool
    pending: bool


class Summary(BaseModel):
    slug: str
    title: str
    question: str
    relations: int


supported = (
    select(Person, Version, Claim)
    .select_from(Person)
    .join(Version, Version.person_id == Person.id)
    .join(Claim, Claim.version_id == Version.id)
    .where(Version.state == "published", ~Person.archived, Claim.status == "verified")
)


class Choice(BaseModel):
    id: UUID
    name: str
    body: str


@router.get("/admin/topics/claims")
def choices(db: DB, user: Admin) -> list[Choice]:
    return [
        Choice(id=c.id, name=v.name, body=c.body)
        for _, v, c in db.execute(supported.order_by(Person.created_at, Claim.created_at))
        if fact(db, c)
    ]


def resolve(db, data):
    nodes = {}
    edges = []
    seen = set()
    rows = {
        c.id: (p, v, c)
        for p, v, c in db.execute(supported.where(Claim.id.in_([link.claim_id for link in data.links])))
    }
    for link in data.links:
        if link.claim_id not in rows:
            return None
        p, v, c = rows[link.claim_id]
        if link.label not in c.body or link.label == v.name:
            return None
        claim = fact(db, c)
        if not claim or not claim.evidence or any(e.relation != "supports" for e in claim.evidence):
            return None
        nodes[p.id] = TopicNode(id=p.id, label=v.name, slug=p.slug, code=p.slug)
        if link.person_id:
            target = db.execute(published.where(Person.id == link.person_id)).first()
            if not target or target[1].name != link.label or target[0].id == p.id:
                return None
            tid = target[0].id
            slug = target[0].slug
        else:
            tid = uuid5(NAMESPACE_URL, "origins/" + data.slug + "/" + link.label)
            slug = None
        nodes[tid] = TopicNode(id=tid, label=link.label, slug=slug, code=slug or str(tid))
        if (c.id, tid) in seen:
            return None
        seen.add((c.id, tid))
        edges.append(Relation(source=p.id, target=tid, kind="MENTIONS", claim=claim))
    return Topic(title=data.title, question=data.question, nodes=list(nodes.values()), edges=edges)


def entries(db):
    return db.scalars(
        select(Setting).where(Setting.key.startswith("topic:")).order_by(Setting.created_at.desc())
    )


def live(db, row):
    if data := row.data.get("live"):
        return resolve(db, Curation(**data))
    return None


@router.get("/origins")
def index(db: DB) -> list[Summary]:
    def brief(slug, t):
        return Summary(slug=slug, title=t.title, question=t.question, relations=len(t.edges))

    built_in = printing(db)
    result = [brief("printing", built_in)] if built_in.edges else []
    return result + [
        brief(row.data["live"]["slug"], topic) for row in entries(db) if (topic := live(db, row))
    ]


@router.get("/origins/{slug}")
def detail(slug: Slug, db: DB) -> Topic:
    row = require(db.scalar(select(Setting).where(Setting.key == "topic:" + slug)))
    return require(live(db, row))


def view(db, row):
    return TopicRow(
        draft=TopicDraft(**row.data["draft"], revision=row.data["revision"]),
        published=bool(row.data.get("live")),
        visible=bool(live(db, row)),
        pending=row.data["draft"] != row.data.get("live"),
    )


@router.get("/admin/topics")
def workspace(db: DB, user: Admin) -> list[TopicRow]:
    return [view(db, row) for row in entries(db)]


def preview(db, data):
    if data.slug == "printing":
        raise HTTPException(422, "内置印刷专题使用独立的工序关系")
    topic = resolve(db, data)
    if not topic:
        raise HTTPException(
            422, "请核对已发布证据。节点须取自主张正文，关联人物须同名，不可重复或指向本人"
        )
    return topic


@router.post("/admin/topics/preview")
def check(data: Curation, db: DB, user: Admin) -> Topic:
    return preview(db, data)


@router.put("/admin/topics")
def edit(data: TopicDraft, db: DB, user: Admin) -> TopicRow:
    preview(db, data)
    key = "topic:" + data.slug
    row = db.scalar(select(Setting).where(Setting.key == key).with_for_update())
    if data.revision != (row.data["revision"] if row else 0):
        raise HTTPException(409, "专题标识已占用或内容已变更，请刷新")
    if not row:
        row = Setting(key=key, data={})
        db.add(row)
    row.data = {
        **row.data,
        "draft": data.model_dump(mode="json", exclude={"revision"}),
        "revision": data.revision + 1,
    }
    save(db, user, "保存专题草稿", data.slug, data.title)
    return view(db, row)


@router.put("/admin/topics/{slug}/publication")
def publish(slug: Slug, revision: int, visible: bool, db: DB, user: Admin) -> TopicRow:
    row = require(db.scalar(select(Setting).where(Setting.key == "topic:" + slug).with_for_update()))
    if revision != row.data["revision"]:
        raise HTTPException(409, "专题已变更，请刷新后重试")
    draft = row.data["draft"]
    if visible:
        preview(db, Curation(**draft))
    row.data = {**row.data, "live": draft if visible else None, "revision": revision + 1}
    save(db, user, "发布专题" if visible else "撤回专题", slug, draft["title"])
    return view(db, row)
