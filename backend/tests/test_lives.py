from uuid import UUID

from sqlalchemy import select
from test_catalog import client

from app.db import Claim, Person, Session, Stage, Version
from app.dialogue import intent
from app.runtime import known, validate


def test_lives():
    c = client()
    ming = c.get("persons", params={"era": "明"}).json()
    assert {"zheng-he", "yu-qian", "qi-jiguang", "zhang-juzheng", "xu-guangqi"} <= {
        p["slug"] for p in ming
    }
    with Session() as db:
        versions = db.scalars(
            select(Version).join(Person).where(Person.slug == "han-yu").order_by(Version.revision)
        ).all()
        assert [v.state for v in versions] == ["historical", "historical", "published"]
        assert len(db.scalars(select(Claim).where(Claim.version_id == versions[0].id)).all()) == 2
        lives = 0
        for p in c.get("persons").json():
            v = UUID(p["version_id"])
            ss = db.scalars(
                select(Stage)
                .where(Stage.version_id == v, Stage.boundary.like("life:%"))
                .order_by(Stage.created_at)
            ).all()
            if not ss:
                continue
            lives += 1
            assert len(ss) == 3
            claims = db.scalars(select(Claim).where(Claim.version_id == v)).all()
            previous = set()
            for i, s in enumerate(ss, 1):
                assert s.boundary == f"life:{p['slug']}:{i}"
                keys = set()
                for claim in claims:
                    if not known(claim, s):
                        continue
                    assert claim.boundary and int(claim.boundary[-1]) <= i
                    cid = str(claim.id)
                    keys.add(cid)
                    obj = {
                        "kind": "simulation",
                        "speaker": "person",
                        "claim_ids": [cid],
                        "text": claim.memory,
                    }
                    assert (
                        validate(obj, {cid: claim.memory}, {cid: [{"body": claim.body}]})["text"]
                        == claim.memory
                    )
                assert previous < keys
                previous = keys
            assert all(not known(x, ss[-1]) for x in claims if x.category == "身后与追述")
            if p["slug"] == "zheng-he":
                assert intent("1430年你接到什么旨意？", ss[0]) == "later"
                assert intent("1430年你接到什么旨意？", ss[-1]) == "specific"
        assert lives == 15
