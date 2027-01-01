import hashlib
import json
import re
from datetime import date
from pathlib import Path

from sqlalchemy import select, text

from .db import (
    Claim,
    Document,
    Edge,
    Edition,
    Evidence,
    Node,
    Passage,
    Person,
    Review,
    Session,
    Setting,
    Stage,
    Timeline,
    Version,
)
from .vectors import index_claims


def insert(db, table, **fields):
    row = table(**fields)
    db.add(row)
    db.flush()
    return row.id


def upgrade_catalogue(db, p):
    """Only supersede the unchanged two-heading seed. Keep old chat citations pinned."""
    if p.archived or p.slug != "charles-darwin":
        return None
    versions = db.scalars(select(Version).where(Version.person_id == p.id)).all()
    if len(versions) != 1 or versions[0].state != "published" or versions[0].revision != 1:
        return None
    old = versions[0]
    rows = db.execute(
        select(Claim, Edition)
        .select_from(Claim)
        .join(Evidence)
        .join(Passage)
        .join(Edition)
        .join(Document)
        .where(
            Claim.version_id == old.id,
            Edition.allowed,
            ~Document.withdrawn,
            Edition.digest == "aa65490bd3b892c27a2610d4d410d064d7220679e3c5a9698df70e84190d19fe",
        )
    ).all()
    if len(rows) != 2 or {c.memory for c, _ in rows} != {
        "我在书中讨论生存斗争。",
        "我在书中讨论自然选择。",
    }:
        return None
    edition = rows[0][1]
    if db.scalar(
        select(Edition.id).where(Edition.document_id == edition.document_id, Edition.revision != 1)
    ):
        return None
    old.state = "historical"
    db.flush()
    return edition.document_id, [str(c.id) for c, _ in rows]


def enrich_essay(db, p, original):
    """Keep conversations pinned to v1. Do not publish over editorial work."""
    from .editor import make_draft

    if not p or p.archived:
        return None
    versions = db.scalars(select(Version).where(Version.person_id == p.id)).all()
    if len(versions) != 1:
        return None
    old = versions[0]
    if old.revision != 1 or old.state != "published" or old.portrait_id or old.bio != original["bio"]:
        return None
    digest = hashlib.sha256(json.dumps(original["claims"], ensure_ascii=False).encode()).hexdigest()
    rows = db.execute(
        select(Claim, Edition)
        .select_from(Claim)
        .join(Evidence)
        .join(Passage)
        .join(Edition)
        .join(Document)
        .where(
            Claim.version_id == old.id,
            ~Document.withdrawn,
            Edition.allowed,
            Edition.digest == digest,
            Claim.status == "verified",
            Evidence.relation == "supports",
        )
    ).all()
    expected = {(c[2], c[3]) for c in original["claims"]}
    if len(rows) != len(expected) or {(c.body, c.memory) for c, _ in rows} != expected:
        return None
    if db.scalar(
        select(Edition.id).where(Edition.document_id == rows[0][1].document_id, Edition.revision != 1)
    ):
        return None
    new = make_draft(db, p)
    old.state = "historical"
    db.flush()
    new.state = "published"
    return new


def seed_life(db, life, original):
    slug = life["slug"]
    p = db.scalar(select(Person).where(Person.slug == slug).with_for_update())
    if original:
        v = enrich_essay(db, p, original)
        if not v:
            return
        v.bio = life["bio"] + original["bio"]
        v.coverage = f"据《{original['title']}》选段与《{life['title']}》。作品成篇与传记阶段分开对话。"
    elif not p:
        v = Version(
            person_id=insert(db, Person, slug=slug),
            revision=1,
            state="published",
            limited=True,
            coverage=f"据《{life['title']}》选录。人物口吻为转述，身后记载仅供对读。",
            **{k: life[k] for k in ("name", "era", "aliases", "identity", "unknowns", "bio")},
        )
        db.add(v)
    else:
        return
    db.flush()
    edition = insert(
        db,
        Edition,
        document_id=insert(db, Document),
        revision=1,
        edition="维基文库 · 列传节选",
        license="古籍正文短摘，转录与标点参见所链接的维基文库原页及署名、相同方式共享条款。",
        allowed=True,
        accessed=date(2026, 12, 28),
        original_date="后世修史 · 列传",
        digest=hashlib.sha256(json.dumps(life["records"], ensure_ascii=False).encode()).hexdigest(),
        **{k: life[k] for k in ("title", "author", "url")},
    )
    for phase, label in enumerate(life["stages"], 1):
        insert(
            db,
            Stage,
            version_id=v.id,
            label=label,
            precision="event",
            boundary=f"life:{slug}:{phase}",
            description=f"谈到「{label}」为止的有据经历，后事由观察员补充。",
        )
    for r in life["records"]:
        phase = r["phase"]
        match = re.match(r"^(\d{3,4}) 年", r["at"])
        year = int(match[1]) if match else None
        passage = insert(db, Passage, edition_id=edition, locator=r["at"], content=r["quote"])
        cid = insert(
            db,
            Claim,
            version_id=v.id,
            category="经历" if phase else "身后与追述",
            precision="event" if phase else "year" if year else "unknown",
            event_start=year,
            event_end=year,
            boundary=f"life:{slug}:{phase}" if phase else None,
            body=r["body"],
            memory=r["memory"] if phase else None,
            keywords=r["keywords"],
        )
        insert(db, Evidence, claim_id=cid, passage_id=passage)
        insert(db, Timeline, claim_id=cid, label=r["at"])
    insert(db, Review, subject=slug, action="补录人物生平", note=life["title"])


def seed():
    root = Path(__file__).resolve().parents[2] / "seed"
    items = [
        d
        for filename in ("archives", "collection", "essays")
        for d in json.loads((root / f"{filename}.json").read_text("utf8"))
    ]
    with Session.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(781132)"))
        links = []
        for d in items:
            p = db.scalar(select(Person).where(Person.slug == d["slug"]).with_for_update())
            revision = 1
            if p:
                upgrade = upgrade_catalogue(db, p)
                if not upgrade:
                    continue
                pid = p.id
                doc, old_claims = upgrade
                revision = 2
            else:
                pid = insert(db, Person, slug=d["slug"])
                doc = insert(db, Document)
            vid = insert(
                db,
                Version,
                person_id=pid,
                revision=revision,
                state="published",
                limited=d.get("limited", False),
                **{
                    k: d[k]
                    for k in ("name", "aliases", "era", "identity", "bio", "coverage", "unknowns")
                },
            )
            eid = insert(
                db,
                Edition,
                document_id=doc,
                revision=revision,
                edition=d.get("edition", "维基文库 · 古籍短摘"),
                license="公有领域作品短摘，不含现代注释、校订权利或网页其他内容。",
                allowed=True,
                accessed=date.fromisoformat(d.get("accessed", "2026-12-13")),
                digest=hashlib.sha256(json.dumps(d["claims"], ensure_ascii=False).encode()).hexdigest(),
                **{k: d[k] for k in ("title", "author", "original_date", "formed_year", "url")},
            )
            boundary = "type-made" if d["slug"] == "bi-sheng" else "written-" + d["slug"]
            for label, year, description in d["stages"]:
                insert(
                    db,
                    Stage,
                    version_id=vid,
                    label=label,
                    as_of_year=year,
                    description=description,
                    boundary=boundary if year is None else None,
                    precision="event" if year is None else "year",
                )
            if d["slug"] == "bi-sheng":
                nodes = {
                    k: insert(db, Node, code=k, label=v, person_id=pid if k == "person" else None)
                    for k, v in {
                        "block": "雕版印刷",
                        "clay": "胶泥活字",
                        "layout": "排版与印刷",
                        "reuse": "重复使用",
                        "person": d["name"],
                        "book": "沈括的记录",
                    }.items()
                }
            for i, (locator, content, body, memory, words, when, year, *edges) in enumerate(d["claims"]):
                passage = insert(db, Passage, edition_id=eid, locator=locator, content=content)
                cid = insert(
                    db,
                    Claim,
                    version_id=vid,
                    body=body,
                    category="经历" if i == 0 and not edges and not d.get("literary") else "作品与贡献",
                    event_start=year,
                    event_end=year,
                    known_start=year,
                    known_end=year,
                    precision="year" if year else "event" if edges or memory else "unknown",
                    boundary=boundary if memory and year is None else None,
                    memory=memory,
                    keywords=words.split(),
                )
                insert(db, Evidence, claim_id=cid, passage_id=passage)
                if revision == 2 and "自然选择" in body:
                    atlas = db.scalar(select(Setting).where(Setting.key == "atlas"))
                    if atlas:
                        atlas.data = [
                            {**pt, "claim_id": str(cid)} if pt["claim_id"] in old_claims else pt
                            for pt in atlas.data
                        ]
                if d["slug"] in ("fan-zhongyan", "wang-anshi") and i < 2:
                    names = {"fan-zhongyan": ["岳阳楼", "洞庭湖"], "wang-anshi": ["入洞", "碑文"]}
                    links.append({"claim_id": str(cid), "label": names[d["slug"]][i]})
                if when:
                    insert(db, Timeline, claim_id=cid, label=when)
                for a, b, kind in edges:
                    insert(db, Edge, source=nodes[a], target=nodes[b], kind=kind, claim_id=cid)
            insert(
                db,
                Review,
                subject=d["slug"],
                action="初始化" if revision == 1 else "补充作品正文",
                note=f"作品原文短摘 · v{revision}",
            )
        lives = [
            life
            for filename in ("lives", "ming")
            for life in json.loads((root / f"{filename}.json").read_text("utf8"))
        ]
        originals = {item["slug"]: item for item in items}
        for life in lives:
            seed_life(db, life, originals.get(life["slug"]))
        from .readings import enrich

        glossary = json.loads(
            (Path(__file__).resolve().parents[2] / "seed" / "glosses.json").read_text("utf8")
        )
        glossary.update(json.loads((root / "essay_glosses.json").read_text("utf8")))
        glossary.update({r["body"]: r["en"] for life in lives for r in life["records"]})
        row = db.scalar(select(Setting).where(Setting.key == "glosses:en"))
        if row is None:
            insert(db, Setting, key="glosses:en", data=glossary)
        elif row.data != glossary:
            row.data = glossary
        if not db.scalar(select(Setting).where(Setting.key == "journeys")):
            insert(
                db, Setting, key="journeys", data=json.loads((root / "journeys.json").read_text("utf8"))
            )
        if not db.scalar(select(Setting).where(Setting.key == "atlas")):
            places = json.loads(
                (Path(__file__).resolve().parents[2] / "seed" / "places.json").read_text("utf8")
            )
            points = []
            for place in places:
                cid = db.scalar(
                    select(Claim.id)
                    .join(Version)
                    .join(Person)
                    .where(
                        Version.state == "published",
                        Person.slug == place.pop("slug"),
                        Claim.body.contains(place.pop("keyword")),
                    )
                )
                if cid:
                    points.append({**place, "claim_id": str(cid)})
            insert(db, Setting, key="atlas", data=points)
        if not db.scalar(select(Setting).where(Setting.key == "topic:letters")):
            related = []
            for source, target, label in [
                ("su-zhe", "su-shi", "苏轼"),
                ("sima-guang", "wang-anshi", "王安石"),
            ]:
                person = db.scalar(select(Person).where(Person.slug == target))
                claims = db.scalars(
                    select(Claim)
                    .join(Version)
                    .join(Person)
                    .where(
                        Person.slug == source,
                        Version.revision == 1,
                        Version.state == "published",
                        Claim.body.contains(label),
                    )
                    .order_by(Claim.created_at)
                )
                for claim in claims:
                    if person:
                        related.append(
                            {"claim_id": str(claim.id), "label": label, "person_id": str(person.id)}
                        )
            if related:
                data = {
                    "slug": "letters",
                    "title": "书信与墓志中的故人",
                    "question": "书信与墓志怎样记录同僚与亲人？",
                    "links": related,
                }
                insert(
                    db, Setting, key="topic:letters", data={"draft": data, "live": data, "revision": 1}
                )
        if len(links) == 4 and not db.scalar(select(Setting).where(Setting.key == "topic:landscapes")):
            data = {
                "slug": "landscapes",
                "title": "北宋笔下的山水",
                "question": "一篇受托写下的楼记，一篇持火入洞的游记。哪些文字能证明作者亲历了眼前的景象？",
                "links": links,
            }
            insert(
                db, Setting, key="topic:landscapes", data={"draft": data, "live": data, "revision": 1}
            )
        additions = enrich(db, root, items, lives)
        from .volumes import seed_volumes

        seed_volumes(db, root)
        db.scalar(select(Setting).where(Setting.key == "glosses:en")).data = {**glossary, **additions}
        index_claims(db)


if __name__ == "__main__":
    seed()
