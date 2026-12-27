import os
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from .auth import DB, Admin
from .db import Conversation, Login, Run, Setting, User, Version, now
from .editor import save
from .gateway import safe_model

router = APIRouter(prefix="/admin/operations")


class UserRow(BaseModel):
    id: UUID
    email: str
    role: str
    created_at: datetime
    disabled: bool


class UsersPage(BaseModel):
    total: int
    rows: list[UserRow]


@router.get("/users")
def users(
    db: DB, admin: Admin, q: str = Query("", max_length=320), page: int = Query(1, ge=1, le=1000000)
) -> UsersPage:
    match = User.email.contains(q.strip().lower(), autoescape=True)
    rows = db.scalars(
        select(User)
        .where(match)
        .order_by(User.created_at.desc(), User.id)
        .limit(20)
        .offset((page - 1) * 20)
    )
    return UsersPage(
        total=db.scalar(select(func.count(User.id)).where(match)),
        rows=[UserRow.model_validate(r, from_attributes=True) for r in rows],
    )


class Access(BaseModel):
    disabled: bool


@router.put("/users/{uid}")
def set_access(uid: UUID, data: Access, db: DB, admin: Admin) -> bool:
    user = db.get(User, uid, with_for_update=True)
    if not user:
        raise HTTPException(404, "未找到账号")
    if user.role != "user":
        raise HTTPException(403, "此处仅可管理普通用户")
    user.disabled = data.disabled
    if user.disabled:
        db.execute(update(Login).where(Login.user_id == uid).values(revoked=True))
    save(db, admin, "停用账号" if user.disabled else "启用账号", uid)
    return True


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    model: str
    route: Literal["primary", "secondary"] = "primary"
    failover: bool = False
    tokens: int = Field(ge=64, le=4096)
    timeout: float = Field(ge=1, le=180)
    input_price: float | None = Field(default=None, ge=0, le=100000)
    output_price: float | None = Field(default=None, ge=0, le=100000)


class Options(BaseModel):
    policy: Policy
    limits: Policy
    models: list[str]
    secondary: str
    custom: bool


def options(db):
    model = os.getenv("LLM_MODEL", "").strip()
    if (model and not safe_model(model)) or os.getenv(
        "LLM_PROVIDER", "openai-compatible"
    ) != "openai-compatible":
        raise HTTPException(503, "模型配置无效，请检查供应商和模型名，密钥只能填写在密钥字段")
    try:
        default = Policy(
            model=model,
            timeout=min(max(float(os.getenv("LLM_TIMEOUT_SECONDS", "60")), 1), 180),
            tokens=min(max(int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "1200")), 64), 4096),
        )
    except ValueError:
        raise HTTPException(503, "模型超时或输出上限配置无效")
    names = [model, *os.getenv("LLM_ALLOWED_MODELS", "").split(",")]
    models = list(dict.fromkeys(v.strip() for v in names if safe_model(v.strip())))
    saved = (
        db.scalar(select(Setting.data).where(Setting.key == "model:" + model))
        if db is not None
        else None
    )
    secondary = safe_model(os.getenv("LLM_SECONDARY_MODEL", "").strip())
    custom = bool(
        saved
        and (
            saved["model"] in models
            if saved.get("route", "primary") == "primary"
            else secondary and saved["model"] == secondary
        )
        and (not saved.get("failover") or (model and secondary))
    )
    policy = Policy(**saved) if custom else default.model_copy()
    policy.timeout = min(default.timeout, policy.timeout)
    policy.tokens = min(default.tokens, policy.tokens)
    return Options(policy=policy, limits=default, models=models, secondary=secondary, custom=custom)


@router.get("/model")
def settings(db: DB, admin: Admin) -> Options:
    return options(db)


@router.put("/model")
def configure(data: Policy, db: DB, admin: Admin) -> Options:
    opts = options(db)
    if (
        not data.model
        or data.model not in (opts.models if data.route == "primary" else [opts.secondary])
        or (data.failover and not (opts.secondary and opts.limits.model))
        or data.tokens > opts.limits.tokens
        or data.timeout > opts.limits.timeout
    ):
        raise HTTPException(422, "模型或运行预算超出部署配置")
    if (data.input_price is None) != (data.output_price is None):
        raise HTTPException(422, "请同时填写输入和输出单价，或同时留空")
    key = "model:" + opts.limits.model
    db.execute(
        insert(Setting)
        .values(key=key, data=data.model_dump())
        .on_conflict_do_update(index_elements=[Setting.key], set_={"data": data.model_dump()})
    )
    save(db, admin, "更新模型配置", key, data.model_dump_json())
    return options(db)


@router.delete("/model")
def reset(db: DB, admin: Admin) -> Options:
    key = "model:" + options(db).limits.model
    row = db.scalar(select(Setting).where(Setting.key == key))
    if row:
        db.delete(row)
        save(db, admin, "恢复模型默认值", key)
    return options(db)


class Usage(BaseModel):
    model: str
    runs: int
    failures: int
    incomplete: int
    inputs: int
    outputs: int
    priced: int
    estimate: float | None


@router.get("/usage")
def usage(db: DB, admin: Admin, days: int = Query(7, ge=1, le=90)) -> list[Usage]:
    counts = Run.budget["usage"]
    complete = (counts["attempts"].as_integer() > 0) & (
        counts["attempts"].as_integer() == counts["reports"].as_integer()
    )
    inputs = counts["input"].as_integer()
    outputs = counts["output"].as_integer()
    price = (
        inputs * Run.budget["input_price"].as_float() + outputs * Run.budget["output_price"].as_float()
    ) / 1000000
    rows = db.execute(
        select(
            Run.model,
            func.count(),
            func.count().filter(Run.state == "failed"),
            func.count().filter(complete),
            func.sum(inputs),
            func.sum(outputs),
            func.count(price).filter(complete),
            func.sum(price).filter(complete),
        )
        .where(Run.created_at >= now() - timedelta(days=days), Run.state.not_in(["queued", "running"]))
        .group_by(Run.model)
        .order_by(Run.model)
    )
    return [
        Usage(
            model=safe_model(m) or "未配置或已隐藏",
            runs=n,
            failures=f,
            incomplete=n - c,
            inputs=i or 0,
            outputs=o or 0,
            priced=p,
            estimate=est,
        )
        for m, n, f, c, i, o, p, est in rows
    ]


class Activity(BaseModel):
    day: str
    users: int
    conversations: int
    requests: int
    completed: int
    failed: int
    fallback: int
    elapsed_ms: int | None


class Popular(BaseModel):
    name: str
    requests: int
    users: int


class Dashboard(BaseModel):
    daily: list[Activity]
    people: list[Popular]


@router.get("/dashboard")
def dashboard(db: DB, admin: Admin, days: int = Query(7, ge=1, le=90)) -> Dashboard:
    start = now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    date = func.date(func.timezone("UTC", Run.created_at))
    base = (
        select(
            func.count(Conversation.user_id.distinct()).label("users"), func.count().label("requests")
        )
        .select_from(Run)
        .join(Conversation)
        .where(Run.created_at >= start)
    )
    daily = (
        base.add_columns(
            date.label("day"),
            func.count(Conversation.id.distinct()).label("conversations"),
            func.count().filter(Run.state == "completed").label("completed"),
            func.count().filter(Run.state.in_(("failed", "interrupted"))).label("failed"),
            func.count().filter(Run.budget["failover_used"].as_boolean()).label("fallback"),
            func.avg(Run.elapsed_ms).label("elapsed_ms"),
        )
        .group_by(date)
        .order_by(date.desc())
    )
    people = (
        base.join(Version, Version.id == Run.version_id)
        .add_columns(Version.name.label("name"))
        .group_by(Version.person_id, Version.name)
        .order_by(func.count().desc(), Version.name)
        .limit(10)
    )
    return Dashboard(
        daily=[
            Activity(
                **{
                    **row,
                    "day": str(row.day),
                    "elapsed_ms": round(row.elapsed_ms) if row.elapsed_ms is not None else None,
                }
            )
            for row in db.execute(daily).mappings()
        ],
        people=[Popular(**row) for row in db.execute(people).mappings()],
    )
