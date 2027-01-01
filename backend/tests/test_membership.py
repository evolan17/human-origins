import hashlib
import hmac
import json
import time
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

from test_catalog import account, client

from app import billing, membership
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
        currency="cny",
        payment_intent="pi_" + uuid4().hex,
        client_reference_id=uid,
        line_items=ns(has_more=False, data=[ns(quantity=1, price=price)]),
    )

    def create(params, options):
        assert params["payment_method_options"]["wechat_pay"]["client"] == "web"
        assert params["client_reference_id"] == uid and options["idempotency_key"].startswith(uid)
        return ns(url="https://checkout.stripe.com/example")

    monkeypatch.setattr(
        membership, "sessions", lambda: ns(create=create, retrieve=lambda sid, params: item)
    )
    monkeypatch.setenv("STRIPE_PAYMENT_METHODS", "card,alipay,wechat_pay")
    charge = ns(
        id="ch_test", currency="cny", amount=1000, amount_refunded=0, payment_intent=item.payment_intent
    )
    pi = ns(
        id=item.payment_intent,
        currency="cny",
        status="succeeded",
        amount_received=1000,
        latest_charge=charge,
    )
    monkeypatch.setattr(
        billing,
        "service",
        lambda: ns(
            payment_intents=ns(retrieve=lambda *args: pi), charges=ns(retrieve=lambda cid: charge)
        ),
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
    assert a.get("admin/billing").status_code == 403
    original = body
    body = json.dumps(
        {
            "object": "event",
            "id": "evt_refund",
            "type": "charge.refunded",
            "data": {"object": {"object": "charge", "id": charge.id}},
        }
    )
    charge.amount_refunded = 100
    assert post().status_code == 200
    assert a.get("membership").json()["active"]
    charge.amount_refunded = 1000
    assert post().status_code == 200
    assert post().status_code == 200
    body = original
    assert post().status_code == 200
    assert not a.get("membership").json()["active"]


def test_recurring(monkeypatch):
    ns = SimpleNamespace
    a = client()
    cred = account(a)
    uid = a.get("auth/me").json()["id"]
    for key, value in {
        "SECRET_KEY": "sk_test_local",
        "WEBHOOK_SECRET": "whsec_local",
        "PRICE_ID": "price_once",
        "SUBSCRIPTION_PRICE_ID": "price_month",
    }.items():
        monkeypatch.setenv("STRIPE_" + key, value)
    customer = "cus_" + uuid4().hex
    pid = "pi_" + uuid4().hex
    result = ns(id="cs_sub", url="https://checkout.stripe.com/test", status="open")
    details = ns(subscription="sub_test", metadata={"product": billing.PRODUCT, "account": uid})
    sub = ns(customer=customer, metadata=ns(**details.metadata), status="active")
    line = ns(
        quantity=1,
        pricing=ns(price_details=ns(price="price_month")),
        period=ns(end=int((now() + timedelta(days=28)).timestamp())),
    )
    invoice = ns(
        id="in_" + uuid4().hex,
        customer=customer,
        parent=ns(subscription_details=details),
        status="paid",
        amount_paid=500,
        currency="usd",
        lines=ns(has_more=False, data=[line]),
    )
    pi = ns(
        id=pid,
        currency="usd",
        status="succeeded",
        amount_received=500,
        latest_charge=ns(currency="usd", amount=500, amount_refunded=0, payment_intent=pid),
    )
    subscriptions = []
    monkeypatch.setattr(
        billing,
        "service",
        lambda: ns(
            customers=ns(create=lambda *args, **kwargs: ns(id=customer)),
            subscriptions=ns(
                list=lambda p: ns(data=subscriptions, has_more=False), retrieve=lambda sid: sub
            ),
            checkout=ns(sessions=ns(create=lambda *args, **kwargs: result, retrieve=lambda key: result)),
            invoices=ns(retrieve=lambda iid: invoice),
            invoice_payments=ns(
                list=lambda p: ns(
                    has_more=False, data=[ns(payment=ns(type="payment_intent", payment_intent=pid))]
                )
            ),
            payment_intents=ns(retrieve=lambda *args: pi),
        ),
    )
    data = {"request_id": str(uuid4())}
    assert a.post("membership/subscribe", json=data).json() == result.url
    assert a.post("membership/subscribe", json=data).json() == result.url
    subscriptions.append(sub)
    assert a.post("membership/subscribe", json=data).status_code == 409
    assert a.request("DELETE", "account", json={"password": cred["password"]}).status_code == 409
    with Session() as db:
        for _ in range(2):
            assert billing.settle_invoice(db, invoice.id)
    record = a.get("membership").json()
    assert record["active"] and record["portal"] and len(record["recent"]) == 1
