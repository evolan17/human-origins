"""Enrich only known seed editions, leaving old chats and editorial versions intact."""

import hashlib
import json
from datetime import date

from sqlalchemy import select

from .db import (
    Claim,
    Document,
    Edition,
    Evidence,
    Passage,
    Person,
    Review,
    Stage,
    Timeline,
    Version,
)
from .editor import make_draft, rebind_links

SCENES = {
    "su-shi": "1082 年 · 沙湖雨歇",
    "li-qingzhao": "新婚 · 太学与碑帖",
    "bi-sheng": "活字工坊 · 排印与收字",
    "fan-zhongyan": "1046 年 · 古仁人之心",
    "wang-anshi": "1054 年 · 出洞以后",
    "du-fu": "761 年 · 茅屋秋雨",
    "sima-guang": "1070 年 · 致书介甫",
    "su-zhe": "执信 · 为兄作铭",
    "charles-darwin": "1844 年 · 研究纲要",
    "abraham-lincoln": "1863 年 · 自由与民治",
}


def enrich(db, root, items, lives):
    from .seed import insert

    readings = json.loads((root / "readings.json").read_text("utf8"))
    refs = {p["slug"]: p for p in [*items, *lives]}
    mapping = {}
    for slug, rows in readings.items():
        p = db.scalar(select(Person).where(Person.slug == slug, ~Person.archived).with_for_update())
        if not p:
            continue
        versions = db.scalars(
            select(Version).where(Version.person_id == p.id).order_by(Version.revision)
        ).all()
        if not versions or versions[-1].state != "published":
            continue
        v = versions[-1]
        base = refs[slug]
        expected = base.get("claims", base.get("records"))
        digest = hashlib.sha256(json.dumps(expected, ensure_ascii=False).encode()).hexdigest()
        existing = db.scalars(
            select(Claim).where(Claim.version_id == v.id).order_by(Claim.created_at)
        ).all()
        if any(c.body == rows[0]["body"] for c in existing):
            # Repair the previous seed's over-broad substitution, without touching edited text.
            if (
                slug == "bi-sheng"
                and v.revision == 2
                and v.coverage
                == base["coverage"].replace("有限", "有选录") + f" 本版另收{len(rows)}条原文补读。"
            ):
                v.coverage = v.coverage.replace("有选录", "有限")
            continue
        if v.portrait_id or (
            v.revision != 1
            and (
                v.revision != 2
                or slug not in {"charles-darwin", *[i["slug"] for i in items if i.get("literary")]}
            )
        ):
            continue
        # Both v2 seed upgrades have a single previous version.
        if v.revision > 1 and not db.scalar(
            select(Review.id).where(
                Review.subject == slug, Review.action.in_(["补录人物生平", "补充作品正文"])
            )
        ):
            continue
        e = db.scalar(
            select(Edition)
            .join(Document)
            .join(Passage)
            .join(Evidence)
            .join(Claim)
            .where(
                Claim.version_id == v.id, Edition.digest == digest, Edition.allowed, ~Document.withdrawn
            )
        )
        if not e or db.scalar(
            select(Edition.id).where(Edition.document_id == e.document_id, Edition.revision > e.revision)
        ):
            continue
        new = make_draft(db, p)
        v.state = "historical"
        db.flush()
        new.state = "published"
        clones = {c.body: str(c.id) for c in db.scalars(select(Claim).where(Claim.version_id == new.id))}
        mapping.update({str(c.id): clones[c.body] for c in existing})
        edition = insert(
            db,
            Edition,
            document_id=insert(db, Document),
            revision=1,
            title=e.title + " · 补读",
            author=e.author,
            url=e.url,
            license=e.license,
            original_date=e.original_date,
            formed_year=e.formed_year,
            edition=e.edition,
            allowed=True,
            accessed=date.today(),
            digest=hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest(),
        )
        new.coverage = (
            new.coverage.replace("限《", "选录《").replace("两处短摘", "选段")
            + f" 本版另收{len(rows)}条原文补读。"
        )
        if slug in SCENES:
            insert(
                db,
                Stage,
                version_id=new.id,
                label=SCENES[slug],
                precision="event",
                boundary="read:" + slug,
                description="以这段经历为界，只谈本段可核实的细节。",
            )
        for num, r in enumerate(rows, 1):
            phase = r["phase"]
            year = None if phase else base["claims"][0][6]
            if slug == "charles-darwin":
                year = [1837, 1842, 1844][num - 1]
            if slug == "li-qingzhao" and num == 3:
                year = None
            if phase:
                boundary = f"life:{slug}:{phase}"
            elif year:
                boundary = None
            elif slug == "li-qingzhao":
                boundary = "read:" + slug
            else:
                boundary = "type-made" if slug == "bi-sheng" else "written-" + slug
            passage = insert(
                db,
                Passage,
                edition_id=edition,
                locator=f"补读 {num} · {r['keywords'][0]}",
                content=r["quote"],
            )
            cid = insert(
                db,
                Claim,
                version_id=new.id,
                body=r["body"],
                category="补读",
                event_start=year,
                event_end=year,
                known_start=year,
                known_end=year,
                precision="year" if year else "event",
                boundary=boundary,
                memory=r["memory"],
                keywords=r["keywords"],
            )
            insert(db, Evidence, claim_id=cid, passage_id=passage)
            if slug == "charles-darwin":
                insert(db, Timeline, claim_id=cid, label=str(year) + " 年 · 研究回顾")
        insert(db, Review, subject=slug, action="原文补读", note=e.title)

    rebind_links(db, mapping)
    return {r["body"]: r["en"] for rs in readings.values() for r in rs}
