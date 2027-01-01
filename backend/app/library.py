from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import String, or_, select

from .auth import DB
from .catalog import Card, Fact, Relation, Source, Topic, TopicNode, card, edition_view, fact
from .db import Claim, Document, Edition, Evidence, Passage, Person, Setting, Version
from .topics import entries, live, supported
from .vectors import matches, vector

router = APIRouter()


class Finding(BaseModel):
    person: Card
    claim: Fact
    score: float


def records(db, query=""):
    scores = matches(db, query) if query else {}
    stmt = supported
    if query:

        def like(col):
            return col.icontains(query, autoescape=True)

        source_match = (
            select(Evidence.claim_id)
            .join(Passage)
            .join(Edition)
            .join(Document)
            .where(
                Evidence.claim_id == Claim.id,
                Edition.allowed,
                ~Document.withdrawn,
                or_(like(Edition.title), like(Edition.author), like(Passage.content)),
            )
            .exists()
        )
        stmt = stmt.where(
            or_(
                Claim.id.in_(list(scores)),
                like(Version.name),
                like(Version.aliases.cast(String)),
                like(Claim.body),
                like(Claim.keywords.cast(String)),
                source_match,
            )
        )
    for p, v, c in db.execute(stmt.order_by(Claim.event_start, Claim.created_at)):
        evidence = fact(db, c)
        if not evidence or not all(e.relation == "supports" for e in evidence.evidence):
            continue
        exact = query and any(
            query.casefold() in x.casefold()
            for x in [
                v.name,
                *v.aliases,
                c.body,
                *c.keywords,
                *(s for e in evidence.evidence for s in (e.title, e.author, e.content)),
            ]
        )
        if not query or exact or c.id in scores:
            yield Finding(
                person=card(p, v), claim=evidence, score=scores.get(c.id, 0) + (1 if exact else 0)
            )


@router.get("/library/search")
def search(db: DB, q: str = Query(min_length=1, max_length=80)) -> list[Finding]:
    if not q.strip():
        return []
    return sorted(records(db, q.strip()), key=lambda r: -r.score)[:30]


@router.get("/library/relations")
def relations(db: DB) -> Topic:
    nodes = {}
    edges = {}
    for row in entries(db):
        current = live(db, row)
        if not current:
            continue
        people = {n.id: n for n in current.nodes if n.slug}
        for edge in current.edges:
            if edge.source in people and edge.target in people:
                nodes[edge.source] = people[edge.source]
                nodes[edge.target] = people[edge.target]
                edges[edge.source, edge.target, edge.claim.id] = edge
    return Topic(
        title="人物关系图",
        question="箭头表示档案提及另一人，关系性质以主张与原文为准。",
        nodes=list(nodes.values()),
        edges=list(edges.values()),
    )


@router.get("/library/works")
def works(db: DB, q: str = Query("", max_length=80), era: str = "") -> list[Source]:
    stmt = (
        select(Edition)
        .select_from(Edition)
        .join(Document)
        .join(Passage)
        .join(Evidence)
        .join(Claim)
        .join(Version)
        .join(Person)
        .where(
            Edition.allowed,
            ~Document.withdrawn,
            Version.state == "published",
            ~Person.archived,
            Claim.status == "verified",
            Evidence.relation == "supports",
        )
    )
    if q := q.strip():
        stmt = stmt.where(
            Edition.title.icontains(q, autoescape=True)
            | Edition.author.icontains(q, autoescape=True)
            | Passage.content.icontains(q, autoescape=True)
            | Passage.locator.icontains(q, autoescape=True)
            | Version.name.icontains(q, autoescape=True)
        )
    if era:
        stmt = stmt.where(Version.era == era)
    return [
        edition_view(db, e)
        for e in db.scalars(stmt.distinct().order_by(Edition.formed_year, Edition.title))
    ]


@router.get("/library/trace")
def trace(db: DB, q: str = Query(min_length=1, max_length=80)) -> Topic:
    nodes = {}
    edges = []
    for r in search(db, q):
        p = r.person
        # A semantic near-neighbour alone does not establish a historical link.
        words = vector(
            " ".join([p.name, *p.aliases, r.claim.body, *(e.content for e in r.claim.evidence)])
        )
        if r.score < 1 and not vector(q).keys() & words.keys():
            continue
        nodes[p.id] = TopicNode(id=p.id, code=p.slug, slug=p.slug, label=p.name)
        for proof in r.claim.evidence:
            eid = proof.edition_id
            nodes[eid] = TopicNode(id=eid, code="work", slug=None, label=proof.title)
            if not any(e.target == eid and e.claim.id == r.claim.id for e in edges):
                edges.append(Relation(source=p.id, target=eid, kind="DOCUMENTED_IN", claim=r.claim))
    edges.sort(key=lambda e: (e.claim.event_start is None, e.claim.event_start or 0))
    return Topic(
        title=q.strip(),
        nodes=list(nodes.values()),
        edges=edges,
        question="由馆藏证据匹配。最早收录的记载不等于事物的真正起源，相似性也不能证明传承关系。",
    )


@router.get("/library/timeline")
def timeline(
    db: DB,
    start: int | None = None,
    end: int | None = None,
    person: Annotated[list[str] | None, Query()] = None,
) -> list[Finding]:
    return [
        r
        for r in records(db)
        if r.claim.timeline
        and (not person or r.person.slug in person)
        and (start is None or (r.claim.event_end is not None and r.claim.event_end >= start))
        and (end is None or (r.claim.event_start is not None and r.claim.event_start <= end))
    ]


class Place(BaseModel):
    name: str
    note: str
    lat: float
    lon: float
    source: str
    location: str
    record: Finding


@router.get("/library/places")
def places(db: DB) -> list[Place]:

    points = db.scalar(select(Setting.data).where(Setting.key == "atlas")) or []
    by_id = {str(r.claim.id): r for r in records(db)}
    return [
        Place(**point, record=by_id[point["claim_id"]]) for point in points if point["claim_id"] in by_id
    ]


class NetworkPage(BaseModel):
    paths: list[Finding]
    more: bool


@router.get("/library/network")
def network(
    db: DB,
    q: str = Query("", max_length=64),
    slug: str = Query("", max_length=60),
    edition: UUID | None = None,
    page: int = Query(1, ge=1, le=100000),
) -> NetworkPage:
    # Page the graph in PostgreSQL before expanding provenance.
    stmt = (
        supported.join(Evidence, Evidence.claim_id == Claim.id)
        .join(Passage)
        .join(Edition)
        .join(Document)
        .where(Edition.allowed, ~Document.withdrawn, Evidence.relation == "supports")
    )
    if q.strip():
        stmt = stmt.where(
            or_(
                *(
                    col.icontains(q.strip(), autoescape=True)
                    for col in (
                        Version.name,
                        Version.aliases.cast(String),
                        Claim.body,
                        Edition.title,
                        Edition.author,
                    )
                )
            )
        )
    if slug:
        stmt = stmt.where(Person.slug == slug)
    if edition:
        stmt = stmt.where(Edition.id == edition)
    rows = db.execute(
        stmt.distinct().order_by(Person.slug, Claim.id).limit(9).offset((page - 1) * 8)
    ).all()
    paths = []
    for p, v, c in rows[:8]:
        claim = fact(db, c)
        if claim and all(e.relation == "supports" for e in claim.evidence):
            paths.append(Finding(person=card(p, v), claim=claim, score=1))
    return NetworkPage(paths=paths, more=len(rows) > 8)


class Waypoint(BaseModel):
    date: str
    name: str
    en: str
    note: str
    translation: str
    lat: float
    lon: float
    locator: str


class Journey(BaseModel):
    slug: str
    title: str
    en: str
    source: str
    url: str
    stops: list[Waypoint]


@router.get("/library/journeys")
def journeys(db: DB) -> list[Journey]:
    routes = db.scalar(select(Setting.data).where(Setting.key == "journeys")) or []
    public = set(
        db.scalars(
            select(Person.slug)
            .join(Version)
            .where(
                ~Person.archived,
                Version.state == "published",
                Person.slug.in_([r["slug"] for r in routes]),
            )
        )
    )
    return [Journey(**r) for r in routes if r["slug"] in public]
