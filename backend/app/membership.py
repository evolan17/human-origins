"""Membership events serialize on the owning account. Browser redirects never grant access."""

import os
from datetime import datetime, timedelta
from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .auth import DB, Member, limited, origin
from .db import MembershipEvent as Event
from .db import Notebook, Setting, User, now

router = APIRouter(prefix="/membership")
callbacks = APIRouter()
DAYS = 30
COST = 70
REWARD = 10


class MemberEntry(BaseModel):
    refunded: int | None = None
    kind: str
    points: int
    created_at: datetime


class Membership(BaseModel):
    points: int
    checked: bool
    expires: datetime | None
    active: bool
    checkout: bool
    subscription: bool
    portal: bool
    reward: int = REWARD
    cost: int = COST
    days: int = DAYS
    recent: list[MemberEntry]
    notebook: str
    revision: int


class MemberNote(BaseModel):
    body: str = Field(max_length=10000)
    revision: int = Field(ge=0)


def configured():
    return bool(
        os.getenv("STRIPE_PRICE_ID", "").startswith("price_")
        and os.getenv("STRIPE_WEBHOOK_SECRET", "").startswith("whsec_")
        and os.getenv("STRIPE_SECRET_KEY", "").startswith(
            ("sk_test_", "sk_live_", "rk_live_", "rk_test_")
        )
    )


def checkin_id(uid):
    return f"day:{uid}:{now().date()}"


def balance(db, uid):
    points, expires = db.execute(
        select(func.sum(Event.points), func.max(Event.expires)).where(
            Event.user_id == uid, (Event.amount.is_(None)) | (Event.refunded < Event.amount)
        )
    ).one()
    return points or 0, expires


@router.get("")
def status(db: DB, user: Member) -> Membership:
    points, expires = balance(db, user.id)
    note = db.scalar(select(Notebook).where(Notebook.user_id == user.id))
    recent = db.scalars(
        select(Event).where(Event.user_id == user.id).order_by(Event.created_at.desc()).limit(8)
    )
    return Membership(
        points=points,
        checked=bool(db.scalar(select(Event.id).where(Event.reference == checkin_id(user.id)))),
        expires=expires,
        active=bool(expires and expires > now()),
        checkout=configured(),
        subscription=configured() and os.getenv("STRIPE_SUBSCRIPTION_PRICE_ID", "").startswith("price_"),
        portal=bool(db.scalar(select(Setting.id).where(Setting.key == "customer:" + str(user.id)))),
        recent=[MemberEntry.model_validate(r, from_attributes=True) for r in recent],
        notebook=note.body if note else "",
        revision=note.revision if note else 0,
    )


def lock(db, uid):
    if not db.get(User, uid, with_for_update=True):
        raise HTTPException(404, "未找到账号")


@router.post("/checkin")
def checkin(db: DB, user: Member) -> Membership:
    lock(db, user.id)
    ref = checkin_id(user.id)
    if not db.scalar(select(Event.id).where(Event.reference == ref)):
        db.add(Event(user_id=user.id, reference=ref, kind="checkin", points=REWARD))
    db.commit()
    return status(db, user)


def grant(db, uid, reference, paid, *, until=None, payment=None, amount=None, currency=None):
    lock(db, uid)
    if db.scalar(select(Event.id).where(Event.reference == reference)):
        return
    points, expires = balance(db, uid)
    if not paid and points < COST:
        raise HTTPException(409, "积分不足")
    start = now()
    db.add(
        Event(
            user_id=uid,
            reference=reference,
            kind="subscription" if until else "checkout" if paid else "redeem",
            points=0 if paid else -COST,
            expires=until or max(start, expires or start) + timedelta(days=DAYS),
            payment_id=payment,
            amount=amount,
            currency=currency,
            refunded=0 if amount else None,
        )
    )
    if payment:
        db.flush()
    else:
        db.commit()


class Redemption(BaseModel):
    request_id: UUID


@router.post("/redeem")
def redeem(data: Redemption, db: DB, user: Member) -> Membership:
    grant(db, user.id, f"redeem:{user.id}:{data.request_id}", False)
    return status(db, user)


@router.put("/note")
def write_note(data: MemberNote, db: DB, user: Member) -> Membership:
    lock(db, user.id)
    _, expires = balance(db, user.id)
    if data.body and (not expires or expires <= now()):
        raise HTTPException(403, "会员到期后可查看或清空笔记")
    note = db.scalar(select(Notebook).where(Notebook.user_id == user.id))
    if data.revision != (note.revision if note else 0):
        raise HTTPException(409, "笔记已有更新，请复制保留修改后刷新")
    if note:
        note.body = data.body
        note.revision += 1
    else:
        db.add(Notebook(user_id=user.id, body=data.body, revision=1))
    db.commit()
    return status(db, user)


def service():
    return stripe.StripeClient(
        os.environ["STRIPE_SECRET_KEY"],
        http_client=stripe.RequestsClient(timeout=10),
        max_network_retries=0,
    ).v1


def sessions():
    return service().checkout.sessions


def payment_methods():
    selected = list(
        dict.fromkeys(x.strip() for x in os.getenv("STRIPE_PAYMENT_METHODS", "").split(",") if x.strip())
    )
    if not selected:
        return {}
    if set(selected) - {"card", "alipay", "wechat_pay"}:
        raise HTTPException(503, "支付方式配置有误")
    params = {"payment_method_types": selected}
    if "wechat_pay" in selected:
        params["payment_method_options"] = {"wechat_pay": {"client": "web"}}
    return params


@router.post("/checkout")
def checkout(user: Member, data: Redemption) -> str:
    if not configured():
        raise HTTPException(503, "未开放在线支付")
    limited("checkout:" + str(user.id), 5, 60)
    try:
        result = sessions().create(
            {
                "mode": "payment",
                **payment_methods(),
                "line_items": [{"price": os.environ["STRIPE_PRICE_ID"], "quantity": 1}],
                "metadata": {"product": "origins-membership-30"},
                "client_reference_id": str(user.id),
                "success_url": origin + "/me?checkout=returned",
                "cancel_url": origin + "/me",
            },
            options={"idempotency_key": f"{user.id}:{data.request_id}"},
        )
    except stripe.StripeError:
        raise HTTPException(502, "结账服务暂不可用")
    if not result.url or not result.url.startswith("https://checkout.stripe.com/"):
        raise HTTPException(502, "结账链接无效")
    return result.url


async def verified_session(request: Request):
    if not configured():
        raise HTTPException(503, "未开放在线支付")
    try:
        event = stripe.Webhook.construct_event(
            await request.body(),
            request.headers.get("stripe-signature", ""),
            os.environ["STRIPE_WEBHOOK_SECRET"],
        )
        if event.type == "invoice.paid":
            return "invoice:" + event.data.object.id
        if event.type == "charge.refunded":
            return "refund:" + event.data.object.id
        if event.type not in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            return None
        item = event.data.object
        if not item.metadata or getattr(item.metadata, "product", None) != "origins-membership-30":
            return None
        return item.id
    except ValueError, KeyError, AttributeError, stripe.StripeError:
        raise HTTPException(400, "无效回调")


@callbacks.post("/payments/stripe")
def settle(db: DB, sid: str | None = Depends(verified_session)) -> bool:
    if not sid:
        return True
    from .billing import refund, settle_invoice, verify_payment

    try:
        if sid.startswith("invoice:"):
            return settle_invoice(db, sid[8:])
        if sid.startswith("refund:"):
            return refund(db, sid[7:])
        session = sessions().retrieve(sid, {"expand": ["line_items"]})
        if session.payment_status != "paid":
            return True
        items = session.line_items
        if (
            session.id != sid
            or session.status != "complete"
            or session.mode != "payment"
            or session.amount_total <= 0
            or session.metadata.product != "origins-membership-30"
            or items.has_more
            or len(items.data) != 1
            or items.data[0].quantity != 1
            or items.data[0].price.id != os.environ["STRIPE_PRICE_ID"]
        ):
            raise ValueError
        uid = UUID(session.client_reference_id)
        verify_payment(
            db, uid, "stripe:" + sid, session.payment_intent, session.amount_total, session.currency
        )
    except stripe.StripeError:
        raise HTTPException(502, "无法核对订单")
    except AttributeError, TypeError, ValueError, KeyError:
        raise HTTPException(400, "订单不匹配")
    return True
