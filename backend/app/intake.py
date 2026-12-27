"""Private, review-first intake. Only explicit approval creates a library edition."""

import hashlib
import json
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
from amqp.exceptions import AMQPError
from fastapi import APIRouter, Body, HTTPException, Query, Request
from kombu.exceptions import KombuError, OperationalError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from . import collect, embedding
from .auth import DB, Admin, limited
from .db import Claim, DenseVector, Document, Intake, Person, Review, Version, now
from .editor import Book, Short, Snippet, new_book, reject, save
from .operations import options

router = APIRouter(prefix="/admin/intake")
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
MAX_BYTES = 8 * 1024 * 1024


class Manuscript(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: Short
    author: Text = ""
    url: str = Field("", max_length=2048)
    license: str = Field("", max_length=2000)
    original_date: Text = ""
    edition: Text = ""
    formed_year: int | None = Field(None, ge=-9999, le=9999)
    accessed: date = Field(default_factory=date.today)
    passages: list[Snippet] = Field(min_length=1, max_length=50)


class Receipt(BaseModel):
    id: UUID
    duplicate: bool
    state: str


class Entry(BaseModel):
    id: UUID
    title: str
    method: str
    source: str
    created_at: datetime
    count: int
    state: str
    revision: int
    ai: str
    edition_id: UUID | None


class IntakePage(BaseModel):
    total: int
    rows: list[Entry]


class Detail(BaseModel):
    id: UUID
    source: str
    digest: str
    method: str
    draft: Manuscript
    state: str
    revision: int
    assistance: dict


class Collection(BaseModel):
    title: Short


class Edit(BaseModel):
    revision: int
    draft: Manuscript


class Confirm(BaseModel):
    revision: int
    reviewed: Literal[True]
    book: Book


class IndexInfo(BaseModel):
    model: str
    indexed: int
    missing: int
    available: bool


def check(draft):
    if len({p.locator for p in draft.passages}) != len(draft.passages):
        reject("同一文献内的定位不能重复")
    if any(
        "\0" in s
        for s in [
            draft.title,
            draft.author,
            draft.url,
            draft.license,
            draft.edition,
            draft.original_date,
            *(x for p in draft.passages for x in (p.locator, p.content)),
        ]
    ):
        reject("文献包含无效控制字符")
    if draft.url:
        from urllib.parse import urlsplit

        try:
            url = urlsplit(draft.url)
            if url.scheme not in ("https", "http") or not url.hostname or "@" in url.netloc:
                reject("出处必须为无凭据的 HTTP(S) 地址")
        except ValueError:
            reject("出处链接无效")


def stage(db, user, method, source, draft, raw):
    check(draft)
    digest = hashlib.sha256(raw).hexdigest()
    row = db.scalar(
        insert(Intake)
        .values(
            owner_id=user.id,
            digest=digest,
            method=method,
            source=source,
            draft=draft.model_dump(mode="json"),
        )
        .on_conflict_do_nothing(index_elements=["owner_id", "digest"])
        .returning(Intake)
    )
    duplicate = row is None
    if duplicate:
        row = db.scalar(select(Intake).where(Intake.owner_id == user.id, Intake.digest == digest))
    else:
        db.add(Review(reviewer_id=user.id, action="导入待审", subject=str(row.id), note=method))
    return Receipt(id=row.id, state=row.state, duplicate=duplicate)


def snippets(parts):
    result = []
    for label, body in parts:
        for i in range(0, len(body), 1800):
            value = body[i : i + 1800].strip()
            if value:
                result.append(
                    Snippet(
                        locator=label + (f" · {i // 1800 + 1}" if len(body) > 1800 else ""),
                        content=value,
                    )
                )
            if len(result) > 50:
                reject("正文超过 50 个片段，请分拆后导入")
    if not result:
        reject("未读取到有效文字")
    return result


@router.post("/batch")
def batch(
    data: Annotated[list[Manuscript], Body(min_length=1, max_length=20)], db: DB, user: Admin
) -> list[Receipt]:
    results = []
    for item in data:
        raw = json.dumps(
            item.model_dump(mode="json", exclude={"accessed"}),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        results.append(stage(db, user, "JSON", item.title, item, raw))
    db.commit()
    return results


@router.post("/wiki")
def wiki(data: Collection, db: DB, user: Admin) -> Receipt:
    limited("wiki:" + str(user.id), 12, 60)
    db.commit()
    url, parts = collect.fetch(data.title)
    draft = Manuscript(
        title=data.title,
        url=url,
        edition="中文维基文库 · 页面正文",
        passages=snippets((f"正文第 {i} 段", p) for i, p in enumerate(parts, 1)),
    )
    raw = json.dumps([url, *parts], ensure_ascii=False).encode()
    receipt = stage(db, user, "文库", url, draft, raw)
    db.commit()
    return receipt


@router.post(
    "/file",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload(
    request: Request,
    db: DB,
    user: Admin,
    name: str = Query(min_length=1, max_length=160),
    force: bool = False,
    language: Literal["simplified", "traditional", "english"] = "simplified",
) -> Receipt:
    limited("files:" + str(user.id), 24, 60)
    if "\0" in name or not name.strip() or "/" in name or "\\" in name:
        reject("请使用有效文件名")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "文件最大 8 MiB")
    if not raw.startswith((b"%PDF-", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        reject("请上传 PDF、PNG 或 JPEG")
    previous = db.scalar(
        select(Intake).where(
            Intake.owner_id == user.id, Intake.digest == hashlib.sha256(raw).hexdigest()
        )
    )
    if previous:
        return Receipt(id=previous.id, duplicate=True, state=previous.state)
    db.commit()  # Release the connection during CPU-heavy OCR.
    try:
        async with httpx.AsyncClient(timeout=85, trust_env=False) as client:
            res = await client.post(
                embedding.READER + "/extract",
                params={"force": force, "language": language},
                content=bytes(raw),
            )
        if res.status_code in (413, 422, 429):
            raise HTTPException(res.status_code, res.json()["detail"])
        pages = res.raise_for_status().json()
    except httpx.HTTPError, ValueError, KeyError:
        raise HTTPException(503, "识别服务不可用，请稍后重试")
    method = "OCR" if any(p["method"] == "ocr" for p in pages) else "PDF"
    draft = Manuscript(
        title=name.rsplit(".", 1)[0].strip() or name,
        passages=snippets(
            (f"第 {p['page']} 页 · " + ("OCR" if p["method"] == "ocr" else "文本"), p["text"])
            for p in pages
        ),
    )
    receipt = stage(db, user, method, name, draft, raw)
    db.commit()
    return receipt


@router.get("")
def listing(
    db: DB,
    user: Admin,
    state: Literal["pending", "approved"] = "pending",
    page: int = Query(1, ge=1, le=100000),
) -> IntakePage:
    cond = (Intake.owner_id == user.id, Intake.state == state)
    stmt = select(
        Intake.id,
        Intake.method,
        Intake.source,
        Intake.created_at,
        Intake.revision,
        Intake.state,
        Intake.edition_id,
        Intake.draft["title"].astext.label("title"),
        func.jsonb_array_length(Intake.draft["passages"]).label("count"),
        func.coalesce(Intake.assistance["state"].astext, "").label("ai"),
    ).where(*cond)
    return IntakePage(
        total=db.scalar(select(func.count(Intake.id)).where(*cond)),
        rows=[
            Entry(**row)
            for row in db.execute(
                stmt.order_by(Intake.created_at.desc(), Intake.id).limit(20).offset((page - 1) * 20)
            ).mappings()
        ],
    )


@router.get("/index")
def status(db: DB, user: Admin) -> IndexInfo:
    count = db.scalar(
        select(func.count(DenseVector.id))
        .join(Claim)
        .join(Version)
        .join(Person)
        .where(*embedding.visible(), DenseVector.model == embedding.MODEL)
    )
    try:
        available = httpx.get(embedding.READER + "/health", timeout=2, trust_env=False).is_success
    except httpx.HTTPError, ValueError:
        available = False
    return IndexInfo(
        indexed=count, missing=embedding.missing(db), model=embedding.MODEL, available=available
    )


@router.post("/index")
def rebuild(db: DB, user: Admin) -> IndexInfo:
    count = embedding.index_missing(db)
    save(db, user, "补建向量索引", embedding.MODEL, str(count))
    return status(db, user)


def owned(db, user, iid, revision=None):
    stmt = select(Intake).where(Intake.id == iid, Intake.owner_id == user.id)
    row = db.scalar(stmt.with_for_update() if revision is not None else stmt)
    if not row:
        raise HTTPException(404, "未找到导入记录")
    if revision is not None and (row.state != "pending" or revision != row.revision):
        raise HTTPException(409, "记录已变更，请重新打开")
    return row


@router.get("/{iid}")
def detail(iid: UUID, db: DB, user: Admin) -> Detail:
    return Detail.model_validate(owned(db, user, iid), from_attributes=True)


@router.put("/{iid}")
def amend(iid: UUID, data: Edit, db: DB, user: Admin) -> Detail:
    row = owned(db, user, iid, data.revision)
    check(data.draft)
    row.draft = data.draft.model_dump(mode="json")
    row.assistance = {}
    row.revision += 1
    save(db, user, "校订待审稿", iid)
    return Detail.model_validate(row, from_attributes=True)


@router.delete("/{iid}")
def discard(iid: UUID, revision: int, db: DB, user: Admin) -> bool:
    db.delete(owned(db, user, iid, revision))
    save(db, user, "丢弃待审稿", iid)
    return True


@router.post("/{iid}/approve")
def approve(iid: UUID, data: Confirm, db: DB, user: Admin) -> UUID:
    row = owned(db, user, iid, data.revision)
    if not data.book.allowed:
        reject("请先确认出处及公开和模型使用许可")
    draft = Manuscript.model_validate(data.book.model_dump(mode="json", exclude={"allowed"}))
    check(draft)
    row.draft = draft.model_dump(mode="json")
    row.assistance = {}
    doc = Document()
    db.add(doc)
    return new_book(db, user, data.book, doc, intake=row)


class Consent(BaseModel):
    revision: int
    permit_model: Literal[True]


@router.post("/{iid}/assist")
def assist(iid: UUID, data: Consent, db: DB, user: Admin) -> Detail:
    from workers.agent import organize

    row = owned(db, user, iid, data.revision)
    limited("assist:" + str(user.id), 6, 60)
    policy = options(db).policy
    if not policy.model:
        reject("请先配置大模型")
    if (
        row.assistance.get("state") in ("queued", "running")
        and now().timestamp() < row.assistance["until"]
    ):
        raise HTTPException(409, "已有任务正在处理")
    job = str(uuid4())
    row.assistance = {
        "state": "queued",
        "job": job,
        "until": now().timestamp() + policy.timeout + 90,
        "model": policy.model,
        "tokens": min(600, policy.tokens),
        "timeout": min(60, policy.timeout),
    }
    save(db, user, "申请 AI 摘录", iid, policy.model)
    try:
        organize.apply_async(args=[str(iid), job], retry=False)
    except OperationalError, KombuError, AMQPError, OSError:
        from .organize import finish

        finish(iid, job, {"state": "failed", "error": "任务未入队，请重试"})
        raise HTTPException(503, "任务未入队，请重试")
    return Detail.model_validate(row, from_attributes=True)
