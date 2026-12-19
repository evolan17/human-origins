from secrets import token_urlsafe
from uuid import uuid4

from test_catalog import account, client, csrf

from app.bootstrap import create


def admin():
    a = client()
    data = {"email": f"{uuid4()}@example.org", "password": token_urlsafe(20)}
    create(**data)
    csrf(a)
    assert a.post("auth/login", json=data).json()["role"] == "admin"
    csrf(a)
    return a


def test_publish():
    a = admin()
    c = client()
    account(c)
    book = {
        "title": "校验用文献",
        "author": "测试",
        "edition": "初版",
        "license": "测试许可",
        "allowed": True,
        "url": "https://example.org",
        "accessed": "2026-12-13",
        "original_date": "未详",
        "passages": [{"locator": "第一段", "content": "仅作测试"}],
    }
    eid = a.post("admin/sources", json=book).json()
    assert c.get(f"sources/{eid}").status_code == 404
    doc = a.get("admin/sources").json()[0]
    bio = {
        "name": "测试人物",
        "slug": "test" + uuid4().hex,
        "era": "测试",
        "identity": "测试",
        "coverage": "仅作测试",
        "bio": "初始内容",
        "stages": [{"label": "早期", "description": "阶段", "as_of_year": 1}],
    }
    p = a.post("admin/persons", json=bio).json()
    pid = p["id"]
    base = f"admin/persons/{pid}"
    links = f"admin/claims?person_id={pid}"
    claim = {
        "body": "测试主张",
        "status": "verified",
        "category": "经历",
        "precision": "year",
        "timeline": "首年",
    }
    cid = a.post(links, json=claim).json()
    assert not c.get("persons?q=测试人物").json()
    assert a.post(base + "/publish", json={}).status_code == 422
    claim["links"] = [{"passage_id": doc["passages"][0]["id"]}]
    assert a.put(f"admin/claims/{cid}", json=claim).status_code == 200
    assert a.post(base + "/publish", json={}).status_code == 200
    url = "persons/" + p["slug"]
    assert c.get(url).json()["claims"][0]["evidence"][0]["content"] == "仅作测试"
    old_stage = c.get(url).json()["stages"][0]["id"]
    chat = c.post("conversations", json={"person_id": pid, "stage_id": old_stage}).json()
    assert c.post("favorites", json={"person_id": pid}).json()
    assert c.get("favorites").json()[0]["id"] == pid
    assert a.get("favorites").json() == []
    assert c.delete(f"favorites/{pid}").json()
    assert not c.get("favorites").json()
    bio["bio"] = "第二版"
    assert a.put(base, json=bio).status_code == 200
    assert a.get(base + "/preview").json()["bio"] == "第二版"
    assert c.get(url).json()["bio"] == "初始内容"
    assert a.post(base + "/publish", json={"note": "通过"}).json()["revision"] == 2
    assert c.get(url).json()["bio"] == "第二版"
    assert c.get("conversations/" + chat["id"]).json()["person"]["bio"] == "初始内容"
    assert c.post("conversations", json={"person_id": pid, "stage_id": old_stage}).status_code == 409
    assert a.get("admin/reviews").json()[0]["action"] == "发布"
    assert a.put("admin/sources/" + doc["document_id"], json={**book, "title": "新版"}).json() != eid
    assert c.get(f"sources/{eid}").json()["title"] == book["title"]
    a.delete("admin/sources/" + doc["document_id"])
    assert c.get(f"sources/{eid}").status_code == 404
    assert c.get(url).status_code == 404
    assert not c.get("conversations/" + chat["id"]).json()["available"]
