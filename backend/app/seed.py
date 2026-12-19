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
    Stage,
    Timeline,
    Version,
)


def insert(db, table, **fields):
    row = table(**fields)
    db.add(row)
    db.flush()
    return row.id


def seed():
    items = json.loads(
        (Path(__file__).resolve().parents[2] / "seed" / "archives.json").read_text("utf8")
    )
    with Session.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(781132)"))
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
                edition="维基文库 · 古籍短摘",
                license="古籍原作公有领域。仅录原文短摘，不含现代注释、校订权利或网页其他内容。",
                allowed=True,
                accessed=date(2026, 12, 13),
                digest=hashlib.sha256(json.dumps(d["claims"], ensure_ascii=False).encode()).hexdigest(),
                **{k: d[k] for k in ("title", "author", "original_date", "formed_year", "url")},
            )
            for label, year, description in d["stages"]:
                insert(
                    db,
                    Stage,
                    version_id=vid,
                    label=label,
                    as_of_year=year,
                    description=description,
                    boundary="type-made" if year is None else None,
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
                    precision="year" if year else "event" if edges else "unknown",
                    boundary="type-made" if memory and edges else None,
                    memory=memory,
                    keywords=words.split(),
                )
                insert(db, Evidence, claim_id=cid, passage_id=passage)
                if when:
                    insert(db, Timeline, claim_id=cid, label=when)
                for a, b, kind in edges:
                    insert(db, Edge, source=nodes[a], target=nodes[b], kind=kind, claim_id=cid)
            insert(db, Review, subject=d["slug"], action="初始化", note="古籍原文短摘 · v1")


if __name__ == "__main__":
    seed()
