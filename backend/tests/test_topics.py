from uuid import UUID

from sqlalchemy import select
from test_catalog import account, client
from test_editor import admin

from app.db import Document, Edition, Session


def test_topics():
    a = admin()
    c = client()
    account(c)
    assert c.get("admin/topics").status_code == 403
    graph = c.get("origins/landscapes").json()
    assert len(graph["edges"]) == 4
    assert {n["slug"] for n in graph["nodes"] if n["slug"]} == {"fan-zhongyan", "wang-anshi"}
    claim = graph["edges"][0]["claim"]
    draft = {
        "title": "验收专题",
        "slug": "topic-test",
        "question": "如何核对原文？",
        "revision": 0,
        "links": [{"label": "岳阳楼", "claim_id": claim["id"]}],
    }
    path = "admin/topics"
    assert a.post(path + "/preview", json=draft).json()["edges"][0]["claim"] == claim
    assert (
        a.put(path, json={**draft, "links": [{**draft["links"][0], "label": "题外文字"}]}).status_code
        == 422
    )
    assert a.put(path, json=draft).json()["draft"]["revision"] == 1
    assert a.put(path, json=draft).status_code == 409
    public = "origins/topic-test"
    assert c.get(public).status_code == 404

    def publish(revision, visible=True):
        return a.put(path + "/topic-test/publication", params={"revision": revision, "visible": visible})

    assert publish(1).json()["visible"]
    assert a.put(path, json={**draft, "revision": 2, "title": "尚未发布"}).json()["pending"]
    assert c.get(public).json()["title"] == draft["title"]
    assert any(t["slug"] == "topic-test" for t in c.get("origins").json())
    with Session.begin() as db:
        doc = db.scalar(
            select(Document).join(Edition).where(Edition.id == UUID(claim["evidence"][0]["edition_id"]))
        )
        doc.withdrawn = True
    try:
        assert c.get(public).status_code == 404
        assert not c.get("persons", params={"q": "屬予作文"}).json()
        assert publish(3).status_code == 422
        assert not any(t["slug"] == "topic-test" for t in c.get("origins").json())
    finally:
        with Session.begin() as db:
            db.get(Document, doc.id).withdrawn = False
    assert not publish(3, False).json()["published"]
    assert c.get(public).status_code == 404
