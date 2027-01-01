from uuid import UUID, uuid4

from test_catalog import account, client, csrf
from test_runtime import setup_chat

from app import personal
from app.db import Conversation, Session
from app.runtime import reader_note


def test_memory_and_recommendations():
    a, cid, _ = setup_chat()
    b, bid, _ = setup_chat()
    data = {"cid": cid, "note": "偏爱听黄州的作品"}
    assert b.put("account/memory", json=data).status_code == 404
    a.put("account/memory", json=data).raise_for_status()
    assert not b.get("account").json()["memories"]
    rows = a.get("account").json()["recommendations"]
    assert rows and all(x["slug"] != "su-shi" for x in rows)
    profile = a.get("persons/su-shi").json()

    def start(i):
        return UUID(
            a.post(
                "conversations",
                json={"person_id": profile["id"], "stage_id": profile["stages"][i]["id"]},
            ).json()["id"]
        )

    same, other = start(-1), start(0)
    with Session() as db:
        c = db.get(Conversation, same)
        assert reader_note(db, c) == data["note"]
        assert reader_note(db, db.get(Conversation, other)) is None
        assert reader_note(db, db.get(Conversation, UUID(bid))) is None
        c.room_id = uuid4()
        assert reader_note(db, c) is None
    a.delete("account/memory/" + profile["stages"][-1]["id"]).raise_for_status()
    assert not a.get("account").json()["memories"]
    assert "苏轼" in a.get("conversations/" + cid + "/export").json()
    assert b.get("conversations/" + cid + "/export").status_code == 404


def test_private_study_and_password(monkeypatch):
    a, b = client(), client()
    cred = account(a)
    account(b)
    data = {"slug": "han-yu", "state": "finished"}
    a.put("account/reading", json=data).raise_for_status()
    assert a.get("account").json()["history"][0]["name"] == "韩愈"
    assert not b.get("account").json()["history"]
    box = []
    monkeypatch.setattr(personal, "mail_enabled", lambda: True)
    monkeypatch.setattr(personal, "send_code", lambda mail, code, action: box.append(code))
    a.post("account/request").raise_for_status()
    a.post("account/confirm", json={"code": box.pop()}).raise_for_status()
    assert a.get("account").json()["verified"]
    a.post("auth/recover", json={"email": cred["email"]}).raise_for_status()
    data = {"code": box.pop(), "password": "changed-" + cred["password"]}
    a.post("auth/reset", json=data).raise_for_status()
    assert a.post("auth/reset", json=data).status_code == 400
    assert a.get("account").status_code == 401
    csrf(a)
    a.post("auth/login", json={**cred, "password": data["password"]}).raise_for_status()
    csrf(a)
    a.put(
        "account/password", json={"password": data["password"], "new_password": cred["password"]}
    ).raise_for_status()
    csrf(a)
    a.post("auth/login", json=cred).raise_for_status()
    csrf(a)
    a.request("DELETE", "account", json={"password": cred["password"]}).raise_for_status()
    assert a.get("account").status_code == 401
