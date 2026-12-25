from uuid import UUID, uuid4

import pytest
from test_catalog import account, client, csrf
from test_editor import admin
from test_runtime import setup_chat

from app.conversations import accept, snapshot
from app.db import Session

root = "admin/operations/"


def test_accounts():
    a = admin()
    u = client()
    creds = account(u)
    assert u.get(root + "users").status_code == 403
    assert u.get(root + "usage").status_code == 403
    rows = a.get(root + "users", params={"q": creds["email"]}).json()
    assert rows["total"] == 1 and "password" not in str(rows)
    path = root + "users/"
    assert a.put(path + a.get("auth/me").json()["id"], json={"disabled": True}).status_code == 403
    target = path + rows["rows"][0]["id"]
    assert a.put(target, json={"disabled": True}).json() is True
    assert u.get("auth/me").json() is None
    csrf(u)
    assert u.post("auth/login", json=creds).status_code == 403
    assert a.put(target, json={"disabled": False}).json() is True
    assert u.get("auth/me").json() is None
    assert u.post("auth/login", json=creds).status_code == 200


def test_policy(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test-only")
    monkeypatch.setenv("LLM_ALLOWED_MODELS", "test-b,sk-example-secret")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "512")
    a = admin()
    u, cid, _ = setup_chat()
    path = root + "model"
    opts = a.get(path).json()
    assert opts["models"] == ["test-only", "test-b"]
    data = {**opts["policy"], "model": "test-b", "tokens": 256, "input_price": 1, "output_price": 2}
    assert u.put(path, json=data).status_code == 403
    for bad in [{"model": "other"}, {"tokens": 1024}, {"output_price": None}, {"key": "no"}]:
        assert a.put(path, json={**data, **bad}).status_code == 422
    assert a.put(path, json=data).json()["policy"] == data
    with Session() as db:
        run, _ = accept(db, UUID(u.get("auth/me").json()["id"]), UUID(cid), uuid4(), "用量")
        assert run.model == "test-b" and run.budget["tokens"] == 256
        assert "input_price" not in snapshot(db, run).budget
        run.state = "completed"
        run.budget = {**run.budget, "usage": {"input": 100, "output": 50, "attempts": 1, "reports": 1}}
        db.commit()
        assert a.delete(path).json()["policy"] == opts["limits"]

        def report():
            return next(r for r in a.get(root + "usage").json() if r["model"] == "test-b")

        assert report()["estimate"] == pytest.approx(0.0002)
        run.budget = {**run.budget, "usage": {"input": 100, "output": 50, "attempts": 2, "reports": 1}}
        db.commit()
        assert report()["incomplete"] == 1 and report()["estimate"] is None
    assert u.delete("conversations/" + cid).is_success
