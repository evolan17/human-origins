from secrets import token_urlsafe
from uuid import uuid4

from fastapi.testclient import TestClient

from app.auth import origin
from app.main import app
from app.seed import seed


def client():
    return TestClient(app, base_url=origin + "/api/v1/", headers={"origin": origin})


def csrf(c):
    c.get("auth/me")
    c.headers["x-csrf-token"] = c.cookies["csrf"]


def account(c):
    data = {"email": f"{uuid4()}@example.org", "password": token_urlsafe(16)}
    csrf(c)
    assert c.post("auth/register", json=data).status_code == 200
    csrf(c)
    return data


def test_seed():
    c = client()
    seed()
    names = ["苏轼", "李清照", "毕昇"]
    people = c.get("persons").json()
    seed()
    assert people == c.get("persons").json()
    assert [p["name"] for p in people[:3]] == names
    assert "资料有限" in c.get("persons/bi-sheng").json()["coverage"]
    assert c.get("persons", params={"q": "苏軾"}).json() == people[:1]
    assert c.get("persons", params={"q": "苏轼"}).json() == people[:1]
    for term, slug in [
        ("淋雨", "su-shi"),
        ("岳陽樓記", "fan-zhongyan"),
        ("先天下之憂", "fan-zhongyan"),
        ("褒禅山", "wang-anshi"),
    ]:
        assert [item["slug"] for item in c.get("persons", params={"q": term}).json()] == [slug]
    assert c.get("persons", params={"q": "苏軾", "era": "北宋", "identity": "词人"}).json() == people[:1]
    assert {"杜甫", "司马光", "苏辙", "林肯", "达尔文"} <= {p["name"] for p in people}
    for p in people:
        profile = c.get("persons/" + p["slug"]).json()
        assert profile["unknowns"] and profile["stages"]
        for f in profile["claims"]:
            proof = f["evidence"][0]
            assert c.get(f"claims/{f['id']}/evidence").json()[0] == proof
            assert proof["content"] in c.get("sources/" + proof["edition_id"]).text
    graph = c.get("origins/printing").json()
    assert len(graph["nodes"]) == 6 and len(graph["edges"]) >= 6


def test_auth():
    c = client()
    assert c.post("auth/register", json={}).status_code == 403
    data = account(c)
    assert c.get("admin/persons").status_code == 403
    assert c.post("auth/logout", headers={"origin": "https://outside.invalid"}).status_code == 403
    assert c.post("auth/logout").status_code == 200
    assert c.get("auth/me").json() is None
    csrf(c)
    assert c.post("auth/login", json=data).json()["role"] == "user"
    assert c.get("auth/me").json()["email"] == data["email"]
