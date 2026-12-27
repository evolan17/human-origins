import hashlib
import hmac
import json
import time
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

from test_catalog import account, client

from app import membership
from app.db import MembershipEvent, Session, now


def test_points_and_notes(monkeypatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "")
    a, b = client(), client()
    account(a)
    account(b)
    uid = UUID(a.get("auth/me").json()["id"])
    req = {"request_id": str(uuid4())}
    assert a.post("membership/checkout", json=req).status_code == 503
    for _ in range(2):
        assert a.post("membership/checkin").json()["points"] == 10
    assert a.post("membership/redeem", json=req).status_code == 409
    note = {"body": "私密笔记", "revision": 0}
    assert a.put("membership/note", json=note).status_code == 403
    with Session.begin() as db:
        db.add(MembershipEvent(user_id=uid, points=60, kind="checkin", reference=str(uuid4())))
    data = a.post("membership/redeem", json=req).json()
    assert data["active"] and data["points"] == 0
    assert a.post("membership/redeem", json=req).json() == data
    assert a.put("membership/note", json=note).json()["notebook"] == note["body"]
    assert a.put("membership/note", json=note).status_code == 409
    assert b.get("membership").json()["notebook"] == ""
    assert not b.get("membership").json()["active"]
    monkeypatch.setattr(membership, "now", lambda: now() + timedelta(days=31))
    assert not a.get("membership").json()["active"]
    assert a.get("membership").json()["notebook"] == note["body"]
    assert a.put("membership/note", json={"body": "", "revision": 1}).status_code == 200


def test_payment(monkeypatch):
    ns = SimpleNamespace
    a = client()
    account(a)
    uid = a.get("auth/me").json()["id"]
    for key, value in {
        "SECRET_KEY": "sk_test_unit",
        "WEBHOOK_SECRET": "whsec_unit",
        "PRICE_ID": "price_unit",
    }.items():
        monkeypatch.setenv("STRIPE_" + key, value)
    price = ns(id="wrong")
    item = ns(
        id="cs_" + uuid4().hex,
        metadata=ns(product="origins-membership-30"),
        payment_status="unpaid",
        status="complete",
        mode="payment",
        amount_total=1000,
        client_reference_id=uid,
        line_items=ns(has_more=False, data=[ns(quantity=1, price=price)]),
    )

    def create(params, options):
        assert params["client_reference_id"] == uid and options["idempotency_key"].startswith(uid)
        return ns(url="https://checkout.stripe.com/example")

    monkeypatch.setattr(
        membership, "sessions", lambda: ns(create=create, retrieve=lambda sid, params: item)
    )
    assert a.post("membership/checkout", json={"request_id": str(uuid4())}).status_code == 200
    callback = client()
    body = json.dumps(
        {
            "object": "event",
            "id": "evt_example",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": item.id,
                    "object": "checkout.session",
                    "metadata": {"product": "origins-membership-30"},
                }
            },
        }
    )

    def post(signed=True):
        ts = int(time.time())
        sig = (
            hmac.new(b"whsec_unit", f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
            if signed
            else "bad"
        )
        return callback.post(
            "payments/stripe", content=body, headers={"stripe-signature": f"t={ts},v1={sig}"}
        )

    assert post(False).status_code == 400
    assert post().status_code == 200
    assert not a.get("membership").json()["active"]
    item.payment_status = "paid"
    assert post().status_code == 400
    price.id = "price_unit"
    assert post().status_code == 200
    assert post().status_code == 200
    result = a.get("membership").json()
    assert result["active"] and len(result["recent"]) == 1
