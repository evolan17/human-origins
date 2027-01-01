from io import BytesIO

from PIL import Image
from test_catalog import account, client
from test_editor import admin


def test_portrait_lifecycle():
    a = admin()
    u = client()
    account(u)
    p = u.get("persons/du-fu").json()

    def locations():
        return {
            pt["name"]
            for pt in u.get("library/places").json()
            if pt["record"]["person"]["slug"] == "du-fu"
        }

    before = locations()
    assert before
    base = "admin/persons/" + p["id"]
    raw = BytesIO()
    Image.new("RGB", (200, 250), "red").save(raw, "PNG")
    headers = {"content-type": "application/octet-stream"}

    def draft():
        vid = a.post(base + "/draft").json()["version_id"]
        return base + "/portrait?kind=licensed&credit=sample&version_id=" + vid

    url = draft()

    def put(c, data):
        return c.put(url, content=data, headers=headers)

    assert put(u, raw.getvalue()).status_code == 403
    assert put(a, b"<svg/>").status_code == 422
    first = put(a, raw.getvalue()).json()["portrait"]
    assert first["kind"] == "licensed"
    public = "portraits/" + first["id"]
    assert u.get(public).status_code == 404
    assert u.get("admin/" + public).status_code == 403
    response = a.get("admin/" + public)
    assert response.headers["content-type"] == "image/webp"
    assert Image.open(BytesIO(response.content)).size == (200, 250)
    assert a.post(base + "/publish", json={}).status_code == 200
    assert u.get(public).status_code == 200
    assert u.get("persons/du-fu").json()["portrait"] == first
    assert locations() == before
    stale = url
    url = draft()
    assert a.delete(stale).status_code == 409
    next_image = put(a, raw.getvalue()).json()["portrait"]
    assert next_image["id"] != first["id"] and u.get(public).status_code == 200
    assert a.delete(url).json()["portrait"] is None
    assert a.get("admin/portraits/" + next_image["id"]).status_code == 404
    assert a.post(base + "/publish", json={}).status_code == 200
    assert u.get(public).status_code == 404
