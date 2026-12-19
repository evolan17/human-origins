import json
import time
from datetime import timedelta

from amqp.exceptions import AMQPError
from kombu.exceptions import KombuError, OperationalError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.conversations import LIVE, transition
from app.db import Outbox, Run, Session, now

from .agent import answer


def deliver(queue="agent"):
    with Session.begin() as db:
        pending = db.scalar(
            select(Outbox)
            .where(~Outbox.delivered, Outbox.next_attempt <= now())
            .order_by(Outbox.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not pending:
            return False
        pending.attempts += 1
        run = db.get(Run, pending.run_id)
        if run.state != "queued":
            pending.delivered = True
            return True
        try:
            answer.apply_async(args=[str(run.id)], queue=queue, retry=False)
            pending.delivered = True
        except OperationalError, KombuError, AMQPError, OSError:
            pending.next_attempt = now() + timedelta(seconds=min(30, 2 ** min(5, pending.attempts)))
            print(json.dumps({"action": "delivery_retry", "attempt": pending.attempts}))
    return True


def recover():
    with Session() as db:
        runs = db.scalars(select(Run).where(Run.state.in_(LIVE))).all()
        for r in runs:
            elapsed = (now() - (r.started_at or r.created_at)).total_seconds()
            if elapsed > r.budget["timeout"] + 30 or (r.cancel_requested and r.state == "queued"):
                transition(r.id, "interrupted", "任务中断，请重新发送")


if __name__ == "__main__":
    last = 0
    while True:
        try:
            if time.monotonic() - last > 3:
                recover()
                last = time.monotonic()
            if not deliver():
                time.sleep(0.35)
        except SQLAlchemyError, OSError:
            print(json.dumps({"action": "relay_unavailable"}))
            time.sleep(2)
