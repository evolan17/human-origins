from test_catalog import account, client, csrf
from test_editor import admin


def test_studio():
    c = client()
    cred = account(c)
    a = admin()
    path = "admin/studio"
    assert c.get(path).status_code == 403
    assert a.put(path + "/role", json={"role": "editor", "email": cred["email"]}).status_code == 200
    c = client()
    csrf(c)
    assert c.post("auth/login", json=cred).status_code == 200
    csrf(c)
    desk = c.get(path).json()
    assert desk["maps"]["draft"]["routes"]
    assert c.get("admin/persons").status_code == 403
    data = {
        "content": {"slug": "test-book", "title": "校样", "era": "明", "intro": "测试", "events": []},
        "revision": 0,
        "action": "submit",
    }
    assert c.put(path, json=data).status_code == 200
    data.update(revision=1, action="publish")
    assert c.put(path, json=data).status_code == 403
    assert "校样" not in c.get("library/volumes").text
    assert a.put(path, json=data).status_code == 200
    assert a.put(path, json=data).status_code == 409
    assert "校样" in c.get("library/volumes").text
    data.update(revision=2, action="hide")
    assert a.put(path, json=data).status_code == 200
    assert "校样" not in c.get("library/volumes").text
    assert (
        a.put(
            path, json={"content": desk["maps"]["draft"], "revision": 0, "action": "submit"}
        ).status_code
        == 200
    )


def test_selection():
    import pytest

    from app.biographer import select_bio
    from app.gateway import Invalid

    assert select_bio({"ids": [1, 0]}, ["甲", "乙"]) == "乙甲"
    with pytest.raises(Invalid):
        select_bio({"ids": [2]}, ["甲"])


def test_batch_draft_and_restore(monkeypatch):
    import json

    from app import biographer
    from workers.agent import biography

    a = admin()
    person = a.get("persons/han-yu").json()
    other = a.get("persons/du-fu").json()
    path = "admin/studio/" + other["id"]
    old = next(p for p in a.get(path + "/versions").json() if p["state"] == "historical")
    restored = a.post(path + "/restore/" + old["version_id"]).json()
    assert restored["state"] == "draft" and restored["bio"] == old["bio"]
    assert a.post(path + "/restore/" + old["version_id"]).status_code == 409
    assert a.get("persons/du-fu").json()["version_id"] == other["version_id"]
    monkeypatch.setenv("LLM_MODEL", "test-only")

    class Picker:
        def __init__(self, run):
            assert run.model == "test-only"

        async def stream(self, messages):
            choices = json.loads(messages[1]["content"])
            assert all(x in {c["body"] for c in person["claims"]} for x in choices)
            yield {"ids": [1, 0]}

    monkeypatch.setattr(biographer, "ModelGateway", Picker)
    queued = []
    monkeypatch.setattr(biography, "apply_async", lambda args, retry: queued.append(args))
    data = {"people": [person["id"], other["id"]], "consent": True}
    a.post("admin/biographies", json=data).raise_for_status()
    assert len(queued) == 2
    for job in queued:
        biography.run(*job)
    results = a.get("admin/biographies").json()["results"]
    assert results[person["id"]] == "草稿待审"
    assert "已有草稿" in results[other["id"]]
    preview = a.get("admin/persons/" + person["id"] + "/preview").json()
    assert preview["state"] == "draft" and preview["bio"] != person["bio"]
    assert a.get("persons/han-yu").json()["bio"] == person["bio"]
