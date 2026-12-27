"""Neural recall for immutable evidence only. Never embed drafts, chat transcripts or private notes."""

import json
import logging
import math
import os

import httpx
from sqlalchemy import Float, cast, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from .db import Claim, DenseVector, Document, Edition, Evidence, Passage, Person, PGVector, Version

MODEL = "bge-small-zh-v1.5:75c43b0:q8:cls:1"
READER = os.getenv("READER_URL", "").rstrip("/")
logger = logging.getLogger(__name__)


def encode(texts):
    if not READER:
        return None
    try:
        result = httpx.post(
            READER + "/embed", json={"texts": texts}, timeout=8 if len(texts) > 1 else 2, trust_env=False
        )
        data = result.raise_for_status().json()
        if len(data) == len(texts) and all(
            len(v) == 512
            and all(type(x) in (float, int) and math.isfinite(x) for x in v)
            and 0.99 < sum(x * x for x in v) < 1.01
            for v in data
        ):
            return [json.dumps(v) for v in data]
    except httpx.HTTPError, ValueError, TypeError, OverflowError:
        pass
    logger.warning("Embedding service unavailable or invalid, using lexical retrieval")
    return None


def visible(version_id=None):
    eligible = (
        select(Evidence.claim_id)
        .join(Passage)
        .join(Edition)
        .join(Document)
        .where(
            Evidence.claim_id == Claim.id,
            Evidence.relation == "supports",
            Edition.allowed,
            ~Document.withdrawn,
        )
    )
    return (
        ~Person.archived,
        Claim.status == "verified",
        eligible.exists(),
        Version.state == "published"
        if version_id is None
        else (Version.id == version_id) & Version.state.in_(["published", "historical"]),
    )


def candidates():
    return (
        select(Claim, Version.name)
        .join(Version, Version.id == Claim.version_id)
        .join(Person, Person.id == Version.person_id)
        .outerjoin(DenseVector, DenseVector.claim_id == Claim.id)
        .where(*visible(), or_(DenseVector.model.is_(None), DenseVector.model != MODEL))
    )


def missing(db):
    return db.scalar(select(func.count()).select_from(candidates().subquery()))


def index_missing(db):
    if not READER:
        return 0
    count = 0
    while count < 256:
        batch = db.execute(candidates().order_by(Claim.id).limit(16)).all()
        if not batch:
            break
        texts = [" ".join([name, claim.body, *claim.keywords])[:1000] for claim, name in batch]
        vectors = encode(texts)
        if not vectors:
            break
        values = [
            {"claim_id": claim.id, "model": MODEL, "embedding": v}
            for (claim, _), v in zip(batch, vectors, strict=True)
        ]
        stmt = insert(DenseVector).values(values)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["claim_id"], set_={"embedding": stmt.excluded.embedding, "model": MODEL}
            )
        )
        count += len(values)
    return count


def neural(db, q, version_id=None):
    if not q.strip() or not (vec := encode([q[:512]])):
        return {}
    distance = DenseVector.embedding.op("<=>", return_type=Float)(cast(vec[0], PGVector()))
    stmt = (
        select(Claim.id, distance)
        .select_from(DenseVector)
        .join(Claim)
        .join(Version)
        .join(Person)
        .where(*visible(version_id), DenseVector.model == MODEL)
        .order_by(distance)
        .limit(12)
    )
    # Character dialogue is more conservative than discovery. All normal evidence and stage
    # checks still apply to every candidate returned here.
    floor = 0.64 if version_id else 0.55
    return {cid: round(1 - d, 5) for cid, d in db.execute(stmt) if 1 - d >= floor}
