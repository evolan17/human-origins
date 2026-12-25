import hashlib
import json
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


def seed():
    items = json.loads(
        (Path(__file__).resolve().parents[2] / "seed" / "archives.json").read_text("utf8")
    )
    items.extend(
        json.loads((Path(__file__).resolve().parents[2] / "seed" / "collection.json").read_text("utf8"))
    )
    with Session.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(781132)"))
        links = []
        for d in items:
            if db.scalar(select(Person).where(Person.slug == d["slug"])):
                continue
            pid = insert(db, Person, slug=d["slug"])
            vid = insert(
                db,
                Version,
                person_id=pid,
                revision=1,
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
                document_id=insert(db, Document),
                revision=1,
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
                    category="经历" if i == 0 and not edges else "作品与贡献",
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
                if d["slug"] in ("fan-zhongyan", "wang-anshi") and i < 2:
                    names = {"fan-zhongyan": ["岳阳楼", "洞庭湖"], "wang-anshi": ["入洞", "碑文"]}
                    links.append({"claim_id": str(cid), "label": names[d["slug"]][i]})
                if when:
                    insert(db, Timeline, claim_id=cid, label=when)
                for a, b, kind in edges:
                    insert(db, Edge, source=nodes[a], target=nodes[b], kind=kind, claim_id=cid)
            insert(db, Review, subject=d["slug"], action="初始化", note="古籍原文短摘 · v1")
        index_claims(db)
        glossary = json.loads(
            (Path(__file__).resolve().parents[2] / "seed" / "glosses.json").read_text("utf8")
        )
        row = db.scalar(select(Setting).where(Setting.key == "glosses:en"))
        if row is None:
            insert(db, Setting, key="glosses:en", data=glossary)
        elif row.data != glossary:
            row.data = glossary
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
                        Version.revision == 1,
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


if __name__ == "__main__":
    seed()
