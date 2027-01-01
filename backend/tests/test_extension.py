import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from test_catalog import account, client
from test_editor import admin
from test_runtime import queue, setup_chat  # noqa: F401

from app.conversations import accept
from app.db import Session
from app.gateway import ModelGateway
from app.translation import perform
from workers.agent import translate


def test_public_graph():
    c = client()
    page = c.get("library/network").json()
    assert len(page["paths"]) == 8 and page["more"]
    data = c.get("library/network?q=达尔文").json()
    assert len(data["paths"]) == 5
    item = data["paths"][0]
    eid = item["claim"]["evidence"][0]["edition_id"]
    single = c.get(f"library/network?edition={eid}").json()
    assert single["paths"] == [
        row for row in data["paths"] if row["claim"]["evidence"][0]["edition_id"] == eid
    ]
    assert c.get("library/network?slug=no-person").json()["paths"] == []
    journey = c.get("library/journeys").json()[0]
    assert journey["slug"] == "charles-darwin" and len(journey["stops"]) == 5
    assert journey["stops"][1]["date"] == "1832-01-06"


def test_dashboard(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "first")
    monkeypatch.setenv("LLM_SECONDARY_MODEL", "second")
    a = admin()
    u, cid, _ = setup_chat()
    url = "admin/operations/"
    assert u.get(url + "dashboard").status_code == 403
    policy = a.get(url + "model").json()["policy"]
    assert a.put(url + "model", json={**policy, "route": "secondary"}).status_code == 422
    data = {**policy, "route": "secondary", "model": "second", "failover": True}
    assert a.put(url + "model", json=data).json()["policy"] == data
    with Session() as db:
        run, _ = accept(db, UUID(u.get("auth/me").json()["id"]), UUID(cid), uuid4(), "问题测试")
        assert run.budget["route"] == "secondary" and run.budget["failover"]
    stats = a.get(url + "dashboard").json()
    assert stats["daily"][0]["users"] and stats["people"]
    assert "问题测试" not in str(stats)
    assert u.delete("conversations/" + cid).status_code == 200
    a.delete(url + "model")


@pytest.mark.parametrize(
    "code,partial,switched",
    [(503, False, True), (429, False, True), (401, False, False), (200, True, False)],
)
def test_fallback(monkeypatch, code, partial, switched):
    import json

    from app.gateway import GatewayError

    calls = []

    def reply(request):
        body = json.loads(request.content)
        calls.append((request.url.host, body["max_tokens"]))
        if len(calls) == 1 and not partial:
            return httpx.Response(code)
        line = json.dumps({"choices": [{"delta": {"content": '{"kind":"unknown"}\n'}}]})
        return httpx.Response(
            200, text="data: " + line + "\n\n" + ("" if partial else "data: [DONE]\n\n")
        )

    client_type = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: client_type(transport=httpx.MockTransport(reply), **kw)
    )
    for prefix, name in [("LLM_", "first"), ("LLM_SECONDARY_", "second")]:
        monkeypatch.setenv(prefix + "API_KEY", "testkey")
        monkeypatch.setenv(prefix + "BASE_URL", "https://" + name + ".invalid")
        monkeypatch.setenv(prefix + "MODEL", name)
    gateway = ModelGateway(
        SimpleNamespace(
            model="first",
            provider="openai-compatible",
            budget={"timeout": 2, "tokens": 600, "failover": True},
        )
    )

    async def go():
        return [x async for x in gateway.stream([])]

    if switched:
        assert asyncio.run(go()) == [{"kind": "unknown"}]
        assert calls[1][0] == "second.invalid" and sum(n for _, n in calls) <= 600
    else:
        with pytest.raises(GatewayError):
            asyncio.run(go())
        assert len(calls) == 1
    assert gateway.switched == switched


@pytest.mark.usefixtures("queue")
def test_translate(monkeypatch):
    a = client()
    b = client()
    account(a)
    account(b)
    data = {"text": "你好", "target": "en"}
    monkeypatch.setattr(translate, "apply_async", lambda args, **kwargs: asyncio.run(perform(*args)))
    response = a.post("translations", json=data)
    assert response.status_code == 200
    path = "translations/" + response.json()["id"]
    assert b.get(path).status_code == 404
    assert a.get(path).json()["text"] == "Test translation"
    assert a.post("translations", json={**data, "target": "bad"}).status_code == 422
