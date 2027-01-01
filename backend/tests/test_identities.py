from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from test_catalog import account, client, csrf

from app import identities


def test_verified_external_links(monkeypatch):
    a = client()
    creds = account(a)
    root = "auth/links"
    monkeypatch.setenv("IDENTITY_PEPPER", "")
    assert not a.get(root).json()["sms"]
    for var in (
        "IDENTITY_PEPPER",
        "WECHAT_APP_ID",
        "WECHAT_APP_SECRET",
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "TWILIO_VERIFY_SID",
    ):
        monkeypatch.setenv(var, "x" * 36)
    phone = "+12025550123"

    def verify(method, data):
        if method == "Verifications":
            return {"status": "pending", "sid": "VE1"}
        return {
            "status": "approved" if data["Code"] == "123456" else "pending",
            "to": phone,
            "sid": "VE1",
        }

    monkeypatch.setattr(identities, "twilio", verify)

    def sms(bind=False):
        payload = {"phone": phone}
        if bind:
            payload["password"] = creds["password"]
        token = a.post(root + "/sms", json=payload).json()
        proof = {"challenge": token, "code": "123456"}
        assert a.post(root + "/confirm", json={**proof, "code": "000000"}).status_code == 400
        a.post(root + "/confirm", json=proof).raise_for_status()
        csrf(a)
        assert a.post(root + "/confirm", json=proof).status_code == 400

    sms(True)

    def wechat(bind=False):
        auth = {"password": creds["password"]} if bind else {}
        link = a.post(root + "/wechat", json=auth).json()
        state = parse_qs(urlparse(link).query)["state"][0]
        callback = root + "/wechat/callback?code=test&state=" + state
        response = a.get(callback, follow_redirects=False)
        assert response.status_code == 303
        assert a.get(callback, follow_redirects=False).status_code == 400
        csrf(a)

    monkeypatch.setattr(
        identities.httpx,
        "get",
        lambda *args, **kw: SimpleNamespace(
            raise_for_status=lambda: None, json=lambda: {"access_token": "t", "openid": "wx001"}
        ),
    )
    wechat(True)
    assert set(a.get(root).json()["linked"]) == {"sms", "wechat"}
    for method in (wechat, sms):
        a.post("auth/logout").raise_for_status()
        csrf(a)
        method()
        assert a.get("auth/me").json()["email"] == creds["email"]
    a.request("DELETE", root + "/wechat", json={"password": creds["password"]}).raise_for_status()
    assert a.get(root).json()["linked"] == ["sms"]
