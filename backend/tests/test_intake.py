import os
from uuid import UUID

import pytest
from sqlalchemy import select
from test_catalog import account, client
from test_editor import admin

from app import collect, embedding
from app.db import Claim, DenseVector, Document, Edition, Session
from app.gateway import Invalid
from app.organize import excerpt_input, validate
from app.runtime import known


def draft(title="编研校验稿"):
    return {
        "title": title,
        "author": "编研测试",
        "edition": "独立校样",
        "original_date": "未定年",
        "license": "测试授权",
        "url": "https://example.org/source",
        "accessed": "2026-12-26",
        "passages": [{"locator": "第一段", "content": "用于人工复核的一段材料。"}],
    }


root = "admin/intake"


def test_private_batch_review():
    a, b = admin(), admin()
    public = client()
    account(public)
    assert public.get(root).status_code == 403
    assert a.post(root + "/batch", json=[draft(), {"title": "没有片段"}]).status_code == 422
    assert a.get(root).json()["total"] == 0
    resp = a.post(root + "/batch", json=[draft(), draft("另一文献"), draft()])
    assert resp.status_code == 200, resp.text
    first, second, third = resp.json()
    assert not first["duplicate"] and third["duplicate"] and first["id"] == third["id"]
    assert a.get(root).json()["total"] == 2
    assert not any(s["title"] == draft()["title"] for s in a.get("admin/sources").json())
    path = root + "/" + first["id"]
    assert b.get(path).status_code == 404
    assert b.delete(path + "?revision=1").status_code == 404
    assert a.put(path, json={"draft": draft(), "revision": 1}).json()["revision"] == 2
    payload = {"book": {**draft(), "allowed": True}, "reviewed": True, "revision": 1}
    assert a.post(path + "/approve", json=payload).status_code == 409
    payload["revision"] = 2
    payload["book"]["allowed"] = False
    assert a.post(path + "/approve", json=payload).status_code == 422
    payload["book"]["allowed"] = True
    saved = a.post(path + "/approve", json=payload)
    assert saved.status_code == 200, saved.text
    assert a.post(path + "/approve", json=payload).status_code == 409
    assert a.get(root + "?state=approved").json()["rows"][0]["edition_id"] == saved.json()
    assert not public.get("library/works", params={"q": draft()["title"]}).json()
    assert public.get("sources/" + saved.json()).status_code == 404
    assert a.delete(root + "/" + second["id"] + "?revision=1").status_code == 200
    assert a.get(root).json()["total"] == 0


def test_auto_collection(monkeypatch):
    a = admin()
    for title in ["https://example.org", "..", "/path", "File:example", "a?b"]:
        assert a.post(root + "/wiki", json={"title": title}).status_code == 422
    parser = collect.Paragraphs()
    parser.feed(
        '<p>导航</p><div class="mw-parser-output"><p>书<sup>注</sup>中</p><div class="licensetpl"><div><p>许可</p></div></div><p>正文</p></div>'
    )
    assert parser.parts == ["书中", "正文"]
    monkeypatch.setattr(
        collect, "fetch", lambda title: ("https://zh.wikisource.org/w/index.php?oldid=1", parser.parts)
    )
    result = a.post(root + "/wiki", json={"title": "师说"}).json()
    detail = a.get(root + "/" + result["id"]).json()
    assert detail["draft"]["author"] == ""
    assert detail["draft"]["passages"][1]["content"] == "正文"
    assert detail["source"].endswith("oldid=1")
    assert a.post(root + "/file?name=bad.pdf", content=b"html").status_code == 422


def test_extractive_only():
    parts = excerpt_input([{"content": "晨雾将散。"}, {"content": "花木扶疏。"}])
    good = {"number": 2, "quote": "花木扶疏", "keywords": ["花木"]}
    assert validate(good, parts) == good
    for change in [{"keywords": ["伪引"]}, {"number": 1}, {"quote": "并不存在的花木"}, {"number": True}]:
        with pytest.raises(Invalid):
            validate({**good, **change}, parts)


def test_explicit_ai_consent_and_revision_guard():
    from unittest.mock import patch

    from app.organize import finish

    a = admin()
    iid = a.post(root + "/batch", json=[draft()]).json()[0]["id"]
    path = root + "/" + iid
    assert a.post(path + "/assist", json={"revision": 1, "permit_model": False}).status_code == 422
    with (
        patch.dict(os.environ, LLM_MODEL="test-only"),
        patch("workers.agent.organize.apply_async") as enqueue,
    ):
        request = {"revision": 1, "permit_model": True}
        task = a.post(path + "/assist", json=request)
        assert task.status_code == 200
        assert a.post(path + "/assist", json=request).status_code == 409
        enqueue.assert_called_once()
        a.put(path, json={"revision": 1, "draft": draft("新版本")}).raise_for_status()
        finish(UUID(iid), task.json()["assistance"]["job"], {"state": "ready"})
        assert a.get(path).json()["assistance"] == {}


def test_search_without_reader(monkeypatch):
    monkeypatch.setattr(embedding, "READER", "")
    results = client().get("library/search", params={"q": "师说"}).json()
    assert results[0]["person"]["slug"] == "han-yu"
    assert client().get("library/search", params={"q": "深空飞船"}).json() == []


def test_essay_seeds():
    c = client()
    for slug in [
        "han-yu",
        "li-bai",
        "du-mu",
        "wu-jun",
        "tao-yuanming",
        "tao-hongjing",
        "ouyang-xiu",
        "zhuge-liang",
        "zhou-dunyi",
        "liu-yuxi",
    ]:
        profile = c.get("persons/" + slug).json()
        assert len(profile["claims"]) >= 8
        assert len(profile["stages"]) == 4
        assert all(item["english"] and item["evidence"] for item in profile["claims"])
        with Session() as db:
            from app.db import Stage

            s = db.get(Stage, UUID(profile["stages"][0]["id"]))
            claims = [db.get(Claim, UUID(item["id"])) for item in profile["claims"]]
            assert [x.category for x in claims if known(x, s)] == ["作品与贡献"] * 2
            assert all(not known(x, s) for x in claims[2:])


@pytest.mark.skipif(not os.getenv("READER_URL"), reason="requires local reader")
def test_dense_and_revocation():
    with Session() as db:
        assert embedding.missing(db) == 0
        assert db.scalar(select(DenseVector.id))
        q = "谁认为学习需要有人教导"
        matches = embedding.neural(db, q)
        cid = max(matches, key=matches.get)
        assert "韩愈" in db.get(Claim, cid).body
        edition = db.scalar(select(Edition).where(Edition.title == "师说"))
        db.get(Document, edition.document_id).withdrawn = True
        db.flush()
        assert cid not in embedding.neural(db, q)
        db.rollback()
    assert admin().get(root + "/index").json()["available"]
