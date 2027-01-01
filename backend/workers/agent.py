import asyncio
import os
from uuid import UUID

from celery import Celery

from app.runtime import execute

celery = Celery("origins", broker=os.getenv("BROKER_URL", "amqp://origins:local@localhost:55672//"))
celery.conf.update(
    task_default_queue="agent",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_transport_options={"confirm_publish": True},
    task_ignore_result=True,
    task_publish_retry=False,
    broker_connection_timeout=4,
    accept_content=["json"],
    task_serializer="json",
    worker_hijack_root_logger=False,
)


@celery.task(name="origins.answer")
def answer(rid):
    asyncio.run(execute(UUID(rid)))


@celery.task(name="origins.biography")
def biography(key, job, pid):
    from app.biographer import perform

    asyncio.run(perform(key, job, pid))


@celery.task(name="origins.organize")
def organize(iid, job):
    from app.organize import run

    asyncio.run(run(UUID(iid), job))


@celery.task(name="origins.translate")
def translate(uid, jid):
    from app.translation import perform

    asyncio.run(perform(uid, jid))
