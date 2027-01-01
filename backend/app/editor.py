import hashlib
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from .auth import DB, Admin, Member
from .catalog import Card, Profile, Source, card, edition_view, permitted, profile, published, require
from .db import (
    Claim,
    Document,
    Edge,
    Edition,
    Evidence,
    Favorite,
    Passage,
    Person,
    Review,
    Setting,
    Stage,
    Timeline,
    Version,
)
from .vectors import index_claims

router = APIRouter()
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Paragraph = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Input(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Phase(Input):
    label: Short
    description: Paragraph
    as_of_year: int | None = None
    boundary: Short | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.as_of_year is None) == (self.boundary is None):
            raise ValueError("请选择年份或相对事件")
        return self


class Biography(Input):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    name: Short
    identity: Short
    era: Short
    aliases: list[Short] = Field(default_factory=list, max_length=40)
    bio: Paragraph
    coverage: Paragraph
    unknowns: list[Short] = Field(default_factory=list, max_length=40)
    limited: bool = False
    stages: list[Phase] = Field(min_length=1, max_length=12)


class Link(Input):
    passage_id: UUID
    relation: Literal["supports", "refutes"] = "supports"


class Assertion(Input):
    body: Paragraph
    status: Literal["verified", "unknown", "disputed"]
    category: Short
    precision: Literal["year", "event", "unknown"]
    event_start: int | None = None
    event_end: int | None = None
    known_start: int | None = None
    known_end: int | None = None
    boundary: Short | None = None
    memory: Paragraph | None = None
    keywords: list[Short] = Field(default_factory=list, max_length=50)
    timeline: Short | None = None
    links: list[Link] = Field(default_factory=list, max_length=30)


class DraftClaim(Assertion):
    id: UUID


class Snippet(Input):
    locator: Short
    content: Paragraph


class Book(Input):
    title: Short
    author: Short
    edition: Short
    url: HttpUrl
    original_date: Short
    formed_year: int | None = None
    allowed: bool
    license: Paragraph
    accessed: date
    passages: list[Snippet] = Field(min_length=1, max_length=50)


class AdminSource(Source):
    allowed: bool
    withdrawn: bool


class Log(Input):
    id: UUID
    reviewer_id: UUID | None
    created_at: datetime
    action: str
    subject: str
    note: str


class Note(Input):
    note: str = Field("", max_length=500)


class FavoriteIn(Input):
    person_id: UUID


def reject(msg):
    raise HTTPException(422, msg)


def save(db, user, action, subject, note=""):
    db.add(Review(reviewer_id=user.id, action=action, subject=str(subject), note=note))
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "记录冲突，请检查重名、版本或证据")


@router.get("/favorites")
def favorites(db: DB, user: Member) -> list[Card]:
    return [
        card(p, v)
        for p, v in db.execute(
            published.join(Favorite, Favorite.person_id == Person.id)
            .where(Favorite.user_id == user.id)
            .order_by(Favorite.created_at.desc())
        )
    ]


@router.post("/favorites")
def collect(data: FavoriteIn, db: DB, user: Member) -> bool:
    require(db.execute(published.where(Person.id == data.person_id)).first())
    db.execute(
        insert(Favorite).values(user_id=user.id, person_id=data.person_id).on_conflict_do_nothing()
    )
    db.commit()
    return True


@router.delete("/favorites/{pid}")
def forget(pid: UUID, db: DB, user: Member) -> bool:
    db.execute(delete(Favorite).where(Favorite.person_id == pid, Favorite.user_id == user.id))
    db.commit()
    return True


@router.get("/admin/reviews")
def reviews(db: DB, user: Admin) -> list[Log]:
    return db.scalars(select(Review).order_by(Review.created_at.desc()).limit(200)).all()


@router.get("/admin/sources")
def books(db: DB, user: Admin) -> list[AdminSource]:
    return [
        AdminSource(
            **edition_view(db, e, True).model_dump(),
            allowed=e.allowed,
            withdrawn=db.get(Document, e.document_id).withdrawn,
        )
        for e in db.scalars(select(Edition).order_by(Edition.created_at.desc()))
    ]


def new_book(db, user, data, doc, *, intake=None):
    if doc.withdrawn:
        reject("文献已撤回，请另行建档")
    if (
        len({p.locator for p in data.passages}) != len(data.passages)
        or data.url.username
        or data.url.password
    ):
        reject("段落定位重复或链接包含凭据")
    db.flush()
    n = db.scalar(select(func.count()).select_from(Edition).where(Edition.document_id == doc.id))
    e = Edition(
        **data.model_dump(exclude={"passages", "url"}),
        url=str(data.url),
        revision=n + 1,
        document_id=doc.id,
        digest=hashlib.sha256(data.model_dump_json().encode()).hexdigest(),
    )
    db.add(e)
    db.flush()
    db.add_all([Passage(edition_id=e.id, **p.model_dump()) for p in data.passages])
    note = f"v{e.revision}"
    if intake is not None:
        intake.edition_id = e.id
        intake.state = "approved"
        intake.revision += 1
        note += f" · 导入 {intake.id} · {intake.digest}"
    save(db, user, "录入史料", data.title, note)
    return e.id


@router.post("/admin/sources")
def add_source(data: Book, db: DB, user: Admin) -> UUID:
    doc = Document()
    db.add(doc)
    return new_book(db, user, data, doc)


@router.put("/admin/sources/{did}")
def amend_source(did: UUID, data: Book, db: DB, user: Admin) -> UUID:
    return new_book(db, user, data, require(db.get(Document, did, with_for_update=True)))


@router.delete("/admin/sources/{did}")
def withdraw(did: UUID, db: DB, user: Admin) -> bool:
    doc = require(db.get(Document, did, with_for_update=True))
    doc.withdrawn = True
    # Quarantine dependent published summaries too. A fresh review is required.
    ids = (
        select(Claim.version_id)
        .join(Evidence)
        .join(Passage)
        .join(Edition)
        .where(Edition.document_id == did)
    )
    for v in db.scalars(
        select(Version).where(Version.id.in_(ids), Version.state == "published").with_for_update()
    ):
        v.state = "withdrawn"
    save(db, user, "撤回史料及相关发布", did)
    return True


def draft(db, pid):
    return require(
        db.scalar(
            select(Version).where(Version.person_id == pid, Version.state == "draft").with_for_update()
        )
    )


def fields(obj):
    return {
        c.name: getattr(obj, c.name)
        for c in obj.__table__.columns
        if c.name not in {"id", "created_at", "version_id", "claim_id", "revision", "state"}
    }


def rebind_links(db, mapping):
    """Only exhibit links change. Conversation citations stay on the original edition."""
    if not mapping:
        return

    def migrate(value):
        if isinstance(value, dict):
            return {k: mapping.get(v, v) if k == "claim_id" else migrate(v) for k, v in value.items()}
        if isinstance(value, list):
            return [migrate(v) for v in value]
        return value

    for setting in db.scalars(
        select(Setting)
        .where(Setting.key.in_(["atlas", "studio:maps"]) | Setting.key.like("topic:%"))
        .order_by(Setting.key)
        .with_for_update()
        .execution_options(populate_existing=True)
    ):
        setting.data = migrate(setting.data)


def rebind_unchanged(db, old, claims):
    by_body = {c.body: c for c in claims if c.status == "verified"}

    def proof(c):
        return set(
            db.execute(select(Evidence.passage_id, Evidence.relation).where(Evidence.claim_id == c.id))
        )

    mapping = {}
    for c in db.scalars(select(Claim).where(Claim.version_id == old.id)):
        other = by_body.get(c.body)
        if other and fields(c) == fields(other) and proof(c) == proof(other):
            mapping[str(c.id)] = str(other.id)
    rebind_links(db, mapping)


def make_draft(db, p, source=None):
    versions = db.scalars(
        select(Version).where(Version.person_id == p.id).order_by(Version.revision.desc())
    ).all()
    old = source or versions[0]
    if old.state == "draft":
        return old
    v = Version(**fields(old), revision=versions[0].revision + 1, state="draft")
    db.add(v)
    db.flush()
    for s in db.scalars(select(Stage).where(Stage.version_id == old.id).order_by(Stage.created_at)):
        db.add(Stage(version_id=v.id, **fields(s)))
    for c in db.scalars(select(Claim).where(Claim.version_id == old.id).order_by(Claim.created_at)):
        clone = Claim(version_id=v.id, **fields(c))
        db.add(clone)
        db.flush()
        for table in (Timeline, Evidence, Edge):
            db.add_all(
                [
                    table(claim_id=clone.id, **fields(x))
                    for x in db.scalars(select(table).where(table.claim_id == c.id))
                ]
            )
    return v


def apply_bio(db, user, p, v, data):
    if data.slug != p.slug or len({s.label for s in data.stages}) != len(data.stages):
        reject("人物标识不可改，阶段名不可重复")
    for k, val in data.model_dump(exclude={"slug", "stages"}).items():
        setattr(v, k, val)
    db.flush()
    db.execute(delete(Stage).where(Stage.version_id == v.id))
    db.add_all(
        [
            Stage(version_id=v.id, precision="event" if s.boundary else "year", **s.model_dump())
            for s in data.stages
        ]
    )
    save(db, user, "保存草稿", p.slug)
    return profile(db, p, v)


@router.post("/admin/persons")
def new_person(data: Biography, db: DB, user: Admin) -> Profile:
    if db.scalar(select(Person).where(Person.slug == data.slug)):
        raise HTTPException(409, "人物标识已存在")
    p = Person(slug=data.slug)
    db.add(p)
    db.flush()
    v = Version(person_id=p.id, revision=1)
    db.add(v)
    return apply_bio(db, user, p, v, data)


@router.post("/admin/persons/{pid}/draft")
def edit(pid: UUID, db: DB, user: Admin) -> Profile:
    p = require(db.get(Person, pid, with_for_update=True))
    v = make_draft(db, p)
    db.commit()
    return profile(db, p, v)


@router.get("/admin/persons/{pid}/preview")
def preview(pid: UUID, db: DB, user: Admin) -> Profile:
    return profile(db, require(db.get(Person, pid)), draft(db, pid))


@router.put("/admin/persons/{pid}")
def amend(pid: UUID, data: Biography, db: DB, user: Admin) -> Profile:
    p = require(db.get(Person, pid, with_for_update=True))
    return apply_bio(db, user, p, make_draft(db, p), data)


@router.delete("/admin/persons/{pid}")
def archive(pid: UUID, db: DB, user: Admin) -> bool:
    p = require(db.get(Person, pid, with_for_update=True))
    p.archived = True
    save(db, user, "归档下架", p.slug)
    return True


@router.get("/admin/claims")
def list_claims(person_id: UUID, db: DB, user: Admin) -> list[DraftClaim]:
    v = draft(db, person_id)
    return [
        DraftClaim(
            **fields(c),
            id=c.id,
            timeline=db.scalar(select(Timeline.label).where(Timeline.claim_id == c.id)),
            links=db.scalars(select(Evidence).where(Evidence.claim_id == c.id)).all(),
        )
        for c in db.scalars(select(Claim).where(Claim.version_id == v.id).order_by(Claim.created_at))
    ]


def change_claim(db, user, c, data):
    for a, b in [(data.event_start, data.event_end), (data.known_start, data.known_end)]:
        if a is not None and b is not None and a > b:
            reject("时间区间有误")
    if data.known_start is not None and data.event_end is not None and data.known_start < data.event_end:
        reject("可知时间不得早于事件完成")
    if len({link.passage_id for link in data.links}) != len(data.links):
        reject("同一证据不能重复关联")
    for link in data.links:
        require(db.get(Passage, link.passage_id))
    for k, val in data.model_dump(exclude={"links", "timeline"}).items():
        setattr(c, k, val)
    db.add(c)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "主张重复")
    for table in (Timeline, Evidence):
        db.execute(delete(table).where(table.claim_id == c.id))
    if data.timeline:
        db.add(Timeline(claim_id=c.id, label=data.timeline))
    db.add_all([Evidence(claim_id=c.id, **link.model_dump()) for link in data.links])
    save(db, user, "保存主张", c.id)
    return c.id


@router.post("/admin/claims")
def add_claim(person_id: UUID, data: Assertion, db: DB, user: Admin) -> UUID:
    return change_claim(db, user, Claim(version_id=draft(db, person_id).id), data)


def mutable_claim(db, cid):
    return require(
        db.scalar(
            select(Claim)
            .join(Version)
            .where(Claim.id == cid, Version.state == "draft")
            .with_for_update()
        )
    )


@router.put("/admin/claims/{cid}")
def replace_claim(cid: UUID, data: Assertion, db: DB, user: Admin) -> UUID:
    return change_claim(db, user, mutable_claim(db, cid), data)


@router.delete("/admin/claims/{cid}")
def delete_claim(cid: UUID, db: DB, user: Admin) -> bool:
    db.delete(mutable_claim(db, cid))
    save(db, user, "删除草稿主张", cid)
    return True


@router.post("/admin/persons/{pid}/publish")
def publish(pid: UUID, data: Note, db: DB, user: Admin) -> Profile:
    p = require(db.get(Person, pid, with_for_update=True))
    v = draft(db, pid)
    claims = db.scalars(select(Claim).where(Claim.version_id == v.id)).all()
    if p.archived or not claims or not any(c.status == "verified" for c in claims):
        reject("人物已下架或缺少有据事实")
    for c in claims:
        proofs = permitted(db, c.id)
        count = db.scalar(select(func.count()).select_from(Evidence).where(Evidence.claim_id == c.id))
        if count != len(proofs):
            reject("证据已撤回或未获授权")
        if c.status == "verified" and (
            not proofs or any(l.relation != "supports" for _, _, l in proofs)
        ):
            reject("已核实主张须关联支持证据，冲突请标为争议")
        if c.status == "disputed" and not proofs:
            reject("争议主张需要证据")
        if c.status == "unknown" and (
            db.scalar(select(Timeline).where(Timeline.claim_id == c.id))
            or db.scalar(select(Edge).where(Edge.claim_id == c.id))
        ):
            reject("未知主张不可进入时间轴或专题")
    old = db.scalar(select(Version).where(Version.person_id == pid, Version.state == "published"))
    if old:
        rebind_unchanged(db, old, claims)
        old.state = "historical"
        db.flush()
    v.state = "published"
    index_claims(db)
    save(db, user, "发布", p.slug, f"v{v.revision} {data.note}")
    return profile(db, p, v)
