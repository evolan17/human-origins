from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Text, case, cast, or_, select

from .auth import DB, Admin
from .db import Claim, Document, Edge, Edition, Evidence, Node, Passage, Person, Stage, Timeline, Version
from .search import search_terms

router = APIRouter()


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class Period(Record):
    label: str
    as_of_year: int | None
    boundary: str | None
    precision: str
    description: str


class Excerpt(Record):
    edition_id: UUID
    locator: str
    content: str


class Proof(Excerpt):
    title: str
    author: str
    relation: str


class Fact(Record):
    english: str | None = None
    body: str
    category: str
    status: str
    event_start: int | None
    event_end: int | None
    precision: str
    timeline: str | None
    evidence: list[Proof]


class PortraitInfo(Record):
    kind: str
    credit: str


class Card(Record):
    portrait: PortraitInfo | None = None
    state: str
    slug: str
    version_id: UUID
    revision: int
    name: str
    aliases: list[str]
    era: str
    identity: str
    bio: str
    coverage: str
    limited: bool
    unknowns: list[str]


class Profile(Card):
    stages: list[Period]
    claims: list[Fact]


class Source(Record):
    document_id: UUID
    revision: int
    title: str
    author: str
    edition: str
    original_date: str
    formed_year: int | None
    license: str
    url: str
    accessed: date
    digest: str
    passages: list[Excerpt]
    people: list[Card]


class TopicNode(Record):
    code: str
    label: str
    slug: str | None


class Relation(BaseModel):
    source: UUID
    target: UUID
    kind: str
    claim: Fact


class Topic(BaseModel):
    title: str
    question: str
    nodes: list[TopicNode]
    edges: list[Relation]


def require(x):
    if x is None:
        raise HTTPException(404, "未找到记录")
    return x


def card(p, v):
    return Card(
        **{
            k: getattr(v, k)
            for k in Card.model_fields
            if k not in ("id", "slug", "version_id", "portrait")
        },
        portrait=v.portrait if not p.archived and v.state in ("draft", "published") else None,
        id=p.id,
        slug=p.slug,
        version_id=v.id,
    )


published = select(Person, Version).join(Version).where(Version.state == "published", ~Person.archived)


def permitted(db, cid):
    return db.execute(
        select(Passage, Edition, Evidence)
        .join(Edition)
        .join(Document)
        .join(Evidence, Evidence.passage_id == Passage.id)
        .where(Evidence.claim_id == cid, Edition.allowed, ~Document.withdrawn)
        .order_by(Passage.created_at)
    ).all()


def gloss(db, c):
    from .db import Setting

    if "english" not in db.info:
        db.info["english"] = db.scalar(select(Setting.data).where(Setting.key == "glosses:en")) or {}
    return db.info["english"].get(c.body) if c.status == "verified" else None


def fact(db, c):
    proofs = [
        Proof(
            **Excerpt.model_validate(p).model_dump(), title=e.title, author=e.author, relation=l.relation
        )
        for p, e, l in permitted(db, c.id)
    ]
    if not proofs and c.status != "unknown":
        return None
    return Fact(
        english=gloss(db, c),
        id=c.id,
        body=c.body,
        category=c.category,
        status=c.status,
        event_start=c.event_start,
        event_end=c.event_end,
        precision=c.precision,
        timeline=db.scalar(select(Timeline.label).where(Timeline.claim_id == c.id)),
        evidence=proofs,
    )


def profile(db, p, v):
    stages = db.scalars(
        select(Stage).where(Stage.version_id == v.id).order_by(Stage.as_of_year, Stage.created_at)
    ).all()
    if len(stages) > 1 and (stages[-1].boundary or "").startswith("read:"):
        stages.insert(len(stages) - 2, stages.pop())
    claims = db.scalars(
        select(Claim)
        .where(Claim.version_id == v.id)
        .order_by(
            # The biography includes undated events between dated records.
            *(
                []
                if any((s.boundary or "").startswith("life:") for s in stages)
                else [Claim.event_start]
            ),
            Claim.created_at,
        )
    )
    return Profile(
        **card(p, v).model_dump(), stages=stages, claims=[f for c in claims if (f := fact(db, c))]
    )


@router.get("/persons")
def people(db: DB, q: str = Query("", max_length=80), era: str = "", identity: str = "") -> list[Card]:
    stmt = published
    if q := q.strip():
        # Match only searchable public text, never memory, drafts or withdrawn sources.
        terms = {q, *search_terms(q)}
        hits = (
            select(Claim.version_id)
            .select_from(Claim)
            .join(Evidence)
            .join(Passage)
            .join(Edition)
            .join(Document)
            .where(
                Edition.allowed,
                ~Document.withdrawn,
                Claim.status == "verified",
                Evidence.relation == "supports",
                or_(
                    *(
                        field.contains(term, autoescape=True)
                        for term in terms
                        for field in (
                            Claim.body,
                            cast(Claim.keywords, Text),
                            Passage.content,
                            Edition.title,
                            Edition.author,
                        )
                    )
                ),
            )
        )
        stmt = stmt.where(
            or_(
                Version.name.contains(q, autoescape=True),
                cast(Version.aliases, Text).contains(q, autoescape=True),
                Version.id.in_(hits),
            )
        ).order_by(case((Version.name == q, 0), else_=1))
    if era:
        stmt = stmt.where(Version.era == era)
    if identity:
        stmt = stmt.where(Version.identity == identity)
    found = [card(p, v) for p, v in db.execute(stmt.order_by(Person.created_at))]
    if q:
        exact = [p for p in found if q.casefold() in {s.casefold() for s in [p.name, *p.aliases]}]
        if exact:
            return exact
    return found


@router.get("/persons/{slug}")
def person(slug: str, db: DB) -> Profile:
    return profile(db, *require(db.execute(published.where(Person.slug == slug)).first()))


@router.get("/persons/{slug}/stages")
def stages(slug: str, db: DB) -> list[Period]:
    return person(slug, db).stages


@router.get("/claims/{cid}/evidence")
def proofs(cid: UUID, db: DB) -> list[Proof]:
    c = require(
        db.scalar(
            select(Claim)
            .join(Version)
            .join(Person)
            .where(Claim.id == cid, Version.state == "published", ~Person.archived)
        )
    )
    return require(fact(db, c)).evidence


def edition_view(db, e, admin=False):
    pairs = db.execute(
        published.join(Claim).join(Evidence).join(Passage).where(Passage.edition_id == e.id).distinct()
    ).all()
    if not admin and (not pairs or not e.allowed or db.get(Document, e.document_id).withdrawn):
        raise HTTPException(404, "资料未发布或已撤回")
    stmt = select(Passage).where(Passage.edition_id == e.id)
    if not admin:
        stmt = (
            stmt.join(Evidence)
            .join(Claim)
            .join(Version)
            .join(Person)
            .where(Version.state == "published", ~Person.archived)
            .distinct()
        )
    return Source(
        **{k: getattr(e, k) for k in Source.model_fields if k not in ("passages", "people")},
        passages=db.scalars(stmt.order_by(Passage.created_at)).all(),
        people=[card(p, v) for p, v in pairs],
    )


@router.get("/sources/{eid}")
def source(eid: UUID, db: DB) -> Source:
    return edition_view(db, require(db.get(Edition, eid)))


@router.get("/origins/printing")
def printing(db: DB) -> Topic:
    edges = []
    for edge, c in db.execute(
        select(Edge, Claim)
        .join(Claim)
        .join(Version)
        .join(Person)
        .where(Version.state == "published", ~Person.archived)
        .order_by(Edge.created_at)
    ):
        if (f := fact(db, c)) and f.evidence and c.status == "verified":
            edges.append(Relation(source=edge.source, target=edge.target, kind=edge.kind, claim=f))
    nodes = [
        TopicNode(
            id=n.id,
            code=n.code,
            label=n.label,
            slug=db.get(Person, n.person_id).slug if n.person_id else None,
        )
        for n in db.scalars(select(Node).order_by(Node.created_at))
        if any(n.id in (e.source, e.target) for e in edges)
    ]
    return Topic(
        title="印刷术与知识传播",
        question="从整版到单字，换一篇文章时，哪些工作需要重做，哪些材料可以留用？",
        nodes=nodes,
        edges=edges,
    )


@router.get("/admin/persons")
def inventory(db: DB, user: Admin) -> list[Card]:
    return [
        card(p, v)
        for p, v in db.execute(
            select(Person, Version)
            .join(Version)
            .where(Version.state.in_(["published", "draft", "withdrawn"]), ~Person.archived)
            .order_by(Version.created_at.desc())
        )
    ]
