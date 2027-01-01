"""Hosted subscriptions and reconciliation. Only the provider can move funds."""

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import stripe
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from .auth import DB, Admin, Member, limited, origin
from .db import MembershipEvent as Event
from .db import Setting, User, now
from .membership import DAYS, Redemption, configured, grant, lock, service

router = APIRouter()
PRODUCT = "origins-recurring"


def customer(db, uid):
    return db.scalar(
        select(Setting)
        .where(Setting.key == "customer:" + str(uid))
        .execution_options(populate_existing=True)
    )


def active_checkout(client, row):
    subscriptions = client.subscriptions.list(
        {"customer": row.data["id"], "status": "all", "limit": 100}
    )
    if subscriptions.has_more or any(
        x.status not in ("canceled", "incomplete_expired") for x in subscriptions.data
    ):
        raise HTTPException(409, "请先在订阅管理中处理已有订阅，等待当前订阅结束")
    if pending := row.data.get("pending"):
        checkout = client.checkout.sessions.retrieve(pending)
        if checkout.status == "open":
            return checkout.url
        if (
            checkout.status == "complete"
            and checkout.subscription
            and client.subscriptions.retrieve(checkout.subscription).status
            not in ("canceled", "incomplete_expired")
        ):
            raise HTTPException(409, "已有订阅，请刷新")
    return None


def verify_closure(db, uid):
    if row := customer(db, uid):
        if not configured():
            raise HTTPException(409, "请先联系管理员核对订阅")
        try:
            if active_checkout(service(), row):
                raise HTTPException(409, "请等待未完成的订阅结账页失效")
        except stripe.StripeError:
            raise HTTPException(502, "无法核实订阅状态，请稍后重试")


@router.post("/membership/subscribe")
def subscribe(db: DB, user: Member, data: Redemption) -> str:
    price = os.getenv("STRIPE_SUBSCRIPTION_PRICE_ID", "")
    if not configured() or not price.startswith("price_"):
        raise HTTPException(503, "订阅未开放")
    limited("subscribe:" + str(user.id), 5, 60)
    lock(db, user.id)
    if db.get(User, user.id, populate_existing=True).disabled:
        raise HTTPException(403, "账号已停用")
    try:
        client = service()
        row = customer(db, user.id)
        if not row:
            key = "customer:" + str(user.id)
            created = client.customers.create(
                {"metadata": {"account": str(user.id)}}, options={"idempotency_key": key}
            )
            row = Setting(key=key, data={"id": created.id})
            db.add(row)
            db.flush()
        url = active_checkout(client, row)
        if not url:
            result = client.checkout.sessions.create(
                {
                    "mode": "subscription",
                    "customer": row.data["id"],
                    "line_items": [{"price": price, "quantity": 1}],
                    "client_reference_id": str(user.id),
                    "subscription_data": {"metadata": {"product": PRODUCT, "account": str(user.id)}},
                    "success_url": origin + "/me?checkout=returned",
                    "cancel_url": origin + "/me",
                },
                options={"idempotency_key": f"sub:{user.id}:{data.request_id}"},
            )
            row.data = {**row.data, "pending": result.id}
            url = result.url
        if not url or not url.startswith("https://checkout.stripe.com/"):
            raise HTTPException(502, "结账链接无效")
        db.commit()
        return url
    except stripe.StripeError:
        raise HTTPException(502, "订阅服务暂不可用")


@router.post("/membership/portal")
def portal(db: DB, user: Member) -> str:
    row = customer(db, user.id)
    if not configured() or not row:
        raise HTTPException(409, "无可管理的订阅")
    limited("portal:" + str(user.id), 8, 60)
    try:
        url = (
            service()
            .billing_portal.sessions.create({"customer": row.data["id"], "return_url": origin + "/me"})
            .url
        )
        if not url.startswith("https://billing.stripe.com/"):
            raise HTTPException(502, "管理地址无效")
        return url
    except stripe.StripeError:
        raise HTTPException(502, "订阅管理暂不可用")


def settle_invoice(db, identifier):
    client = service()
    invoice = client.invoices.retrieve(identifier)
    details = invoice.parent and invoice.parent.subscription_details
    if not details or not details.metadata or details.metadata.get("product") != PRODUCT:
        return True
    uid = UUID(details.metadata["account"])
    row = customer(db, uid)
    if not row or invoice.customer != row.data["id"] or invoice.id != identifier:
        raise ValueError
    if invoice.status != "paid" or invoice.amount_paid <= 0:
        return True
    sub = client.subscriptions.retrieve(details.subscription)
    if (
        sub.customer != invoice.customer
        or sub.metadata.account != str(uid)
        or sub.metadata.product != PRODUCT
    ):
        raise ValueError
    if sub.status == "canceled":
        return True
    if sub.status != "active":
        raise HTTPException(503, "等待订阅状态同步")
    if invoice.lines.has_more or len(invoice.lines.data) != 1:
        raise ValueError
    line = invoice.lines.data[0]
    if (
        line.quantity != 1
        or line.pricing.price_details.price != os.environ["STRIPE_SUBSCRIPTION_PRICE_ID"]
    ):
        raise ValueError
    payments = client.invoice_payments.list({"invoice": identifier, "status": "paid"})
    if payments.has_more or len(payments.data) != 1:
        raise ValueError
    payment = payments.data[0].payment
    if payment.type != "payment_intent":
        raise ValueError
    until = datetime.fromtimestamp(line.period.end, UTC)
    verify_payment(
        db,
        uid,
        "invoice:" + identifier,
        payment.payment_intent,
        invoice.amount_paid,
        invoice.currency,
        until,
    )
    return True


def verify_payment(db, uid, reference, payment, amount, currency, until=None):
    if not payment or not payment.startswith("pi_"):
        raise ValueError
    lock(db, uid)
    pi = service().payment_intents.retrieve(payment, {"expand": ["latest_charge"]})
    charge = pi.latest_charge
    if (
        pi.id != payment
        or pi.status != "succeeded"
        or pi.amount_received != amount
        or pi.currency != currency
        or charge.payment_intent != payment
        or charge.amount != amount
        or charge.currency != currency
    ):
        raise ValueError
    prior = db.scalar(select(Event).where(Event.reference == reference))
    if not prior:
        grant(db, uid, reference, True, until=until, payment=payment, amount=amount, currency=currency)
    elif prior.user_id != uid or prior.payment_id not in (payment, None):
        raise ValueError
    elif not prior.payment_id:
        prior.payment_id = payment
        prior.amount = amount
        prior.currency = currency
        prior.refunded = 0
        db.flush()
    if charge.amount_refunded:
        apply_refund(db, charge)
    db.commit()


def apply_refund(db, charge):
    if not charge.payment_intent:
        return
    uid = db.scalar(select(Event.user_id).where(Event.payment_id == charge.payment_intent))
    if not uid:
        return
    lock(db, uid)
    row = db.scalar(
        select(Event)
        .where(Event.payment_id == charge.payment_intent)
        .execution_options(populate_existing=True)
    )
    if (
        charge.currency != row.currency
        or charge.amount != row.amount
        or charge.amount_refunded > row.amount
    ):
        raise ValueError
    if charge.amount_refunded <= row.refunded:
        return
    row.refunded = charge.amount_refunded
    if row.refunded != row.amount:
        return
    # Remove only unspent time. Preserve later passes, including point redemptions.
    start = now()
    previous = db.scalar(
        select(Event.expires)
        .where(
            Event.user_id == uid,
            Event.id != row.id,
            Event.expires <= row.expires,
            (Event.amount.is_(None)) | (Event.refunded < Event.amount),
        )
        .order_by(Event.expires.desc())
    )
    floor = max(start, previous or start)
    if row.kind == "checkout":
        floor = max(floor, row.expires - timedelta(days=DAYS))
    if row.expires <= floor:
        return
    for item in db.scalars(
        select(Event)
        .where(
            Event.user_id == uid,
            Event.expires > row.expires,
            (Event.amount.is_(None)) | (Event.refunded < Event.amount),
        )
        .order_by(Event.expires)
    ):
        if item.kind == "subscription":
            floor = max(floor, item.expires)
        else:
            item.expires = min(item.expires, floor + timedelta(days=DAYS))
            floor = item.expires


def refund(db, charge_id):
    charge = service().charges.retrieve(charge_id)
    if charge.id != charge_id:
        raise ValueError
    apply_refund(db, charge)
    db.commit()
    return True


@router.get("/admin/billing")
def ledger(db: DB, admin: Admin, offset: int = 0) -> list[dict]:
    rows = db.scalars(
        select(Event)
        .where(Event.kind.in_(["checkout", "subscription"]))
        .order_by(Event.created_at.desc(), Event.id)
        .limit(50)
        .offset(max(0, offset))
    )
    return [
        {
            "id": str(r.id),
            "ref": r.reference,
            "kind": r.kind,
            "time": r.created_at.isoformat(),
            "payment": r.payment_id,
            "amount": r.amount,
            "currency": r.currency,
            "refunded": r.refunded,
        }
        for r in rows
    ]


@router.post("/admin/billing/{eid}")
def reconcile(eid: UUID, db: DB, admin: Admin) -> bool:
    row = db.get(Event, eid)
    if not row or not row.payment_id or not configured():
        raise HTTPException(404, "无可核对的支付流水")
    limited("reconcile:" + str(admin.id), 30, 60)
    try:
        verify_payment(db, row.user_id, row.reference, row.payment_id, row.amount, row.currency)
    except stripe.StripeError:
        raise HTTPException(502, "暂时无法连接支付服务")
    except AttributeError, KeyError, TypeError, ValueError:
        raise HTTPException(409, "订单信息不匹配")
    return True
