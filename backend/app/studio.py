"""Shared exhibition proposals, review and reversible profile revisions."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import delete, select

from .auth import DB, Admin, Member
from .catalog import Profile, fact, profile, published, require
from .db import Claim, Login, Person, PortraitAsset, Setting, User, Version
from .editor import make_draft, reject, save
from .library import Journey, Waypoint
from .topics import supported
from .volumes import Volume

router = APIRouter(prefix="/admin/studio")


def staff(user: Member):
    if user.role not in ("admin", "editor"):
        raise HTTPException(403, "需要编研权限")
    return user


Staff = Annotated[User, Depends(staff)]
Text = Annotated[str, Field(min_length=1, max_length=320)]


class PlaceDraft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    claim_id: UUID
    name: Text
    note: Text
    source: HttpUrl
    location: HttpUrl
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Stop(Waypoint):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=320)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Route(Journey):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, str_max_length=500)
    url: HttpUrl
    stops: list[Stop] = Field(min_length=2, max_length=100)


class Maps(BaseModel):
    places: list[PlaceDraft] = Field(max_length=500)
    routes: list[Route] = Field(max_length=80)


class Proposal(BaseModel):
    revision: int = Field(ge=0)
    content: Volume | Maps
    action: Literal["submit", "publish", "return", "hide"]


def info(db, key):
    return db.scalar(select(Setting).where(Setting.key == key).with_for_update())


@router.get("")
def desk(db: DB, user: Staff) -> dict:
    books = [r.data for r in db.scalars(select(Setting).where(Setting.key.like("volume:%")))]
    live = {"places": info(db, "atlas").data, "routes": info(db, "journeys").data}
    draft = info(db, "studio:maps")
    return {
        "volumes": books,
        "maps": draft.data if draft else {"draft": live, "live": live, "revision": 0},
        "choices": [
            {"id": c.id, "pid": p.id, "name": v.name, "slug": p.slug, "body": c.body}
            for p, v, c in db.execute(supported.order_by(Person.created_at, Claim.created_at))
            if fact(db, c)
        ],
    }


@router.put("")
def propose(data: Proposal, db: DB, user: Staff) -> bool:
    maps = isinstance(data.content, Maps)
    key = "studio:maps" if maps else "volume:" + data.content.slug
    row = info(db, key)
    old = row.data if row else {"revision": 0}
    if data.revision != old["revision"]:
        raise HTTPException(409, "资料已更新，请重新载入")
    if data.action != "submit" and user.role != "admin":
        raise HTTPException(403, "需要管理员复核")
    if not row and data.action != "submit":
        reject("请先提交草稿")
    new = data.content.model_dump(mode="json")
    if data.action in ("publish", "return") and (new != old.get("draft") or not old.get("pending")):
        reject("请先保存修改并提交复核")
    if data.action in ("submit", "publish"):
        people = {p.slug: v.era for p, v in db.execute(published)}
        if maps:
            ids = {c.id for _, _, c in db.execute(supported) if fact(db, c)}
            if any(pt.claim_id not in ids for pt in data.content.places) or any(
                route.slug not in people for route in data.content.routes
            ):
                reject("有点位或航线缺少在架依据")
        elif any(e.slug and people.get(e.slug) != data.content.era for e in data.content.events):
            reject("关联人物未发布或与时期不符")
    state = {**old, "revision": data.revision + 1, "pending": data.action == "submit"}
    if data.action == "submit":
        state.update(draft=new, author=str(user.id))
    if data.action == "publish":
        state.update(live=new)
        if maps:
            info(db, "atlas").data = new["places"]
            info(db, "journeys").data = new["routes"]
    if data.action == "hide":
        if maps:
            reject("请通过删除点位并复核的方式下架")
        state.update(live=None)
    if row:
        row.data = state
    else:
        db.add(Setting(key=key, data=state))
    save(
        db,
        user,
        {"submit": "提交编研", "publish": "审核发布", "return": "退回编研", "hide": "下架分卷"}[
            data.action
        ],
        key,
        "修订 " + str(state["revision"]),
    )
    return True


class Grant(BaseModel):
    email: str
    role: Literal["user", "editor"]


@router.put("/role")
def assign(data: Grant, db: DB, user: Admin) -> bool:
    target = require(
        db.scalar(select(User).where(User.email == data.email.strip().lower()).with_for_update())
    )
    if target.role == "admin" or target.disabled:
        reject("不可修改此账号")
    target.role = data.role
    db.execute(delete(Login).where(Login.user_id == target.id))
    save(db, user, "调整分卷编研权限", target.id, data.role)
    return True


@router.get("/assets")
def assets(db: DB, user: Admin) -> list[dict]:
    return [
        {
            "id": a.id,
            "name": v.name,
            "version": v.revision,
            "state": v.state,
            "credit": a.credit,
            "kind": a.kind,
            "person": v.person_id,
        }
        for a, v in db.execute(
            select(PortraitAsset, Version)
            .join(Version, Version.portrait_id == PortraitAsset.id)
            .join(Person, Person.id == Version.person_id)
            .where(~Person.archived)
            .order_by(PortraitAsset.created_at.desc())
        )
    ]


@router.get("/{pid}/versions")
def history(pid: UUID, db: DB, user: Admin) -> list[Profile]:
    p = require(db.get(Person, pid))
    return [
        profile(db, p, v)
        for v in db.scalars(
            select(Version)
            .where(Version.person_id == pid, Version.state.in_(["published", "historical", "draft"]))
            .order_by(Version.revision.desc())
        )
    ]


@router.post("/{pid}/restore/{vid}")
def restore(pid: UUID, vid: UUID, db: DB, user: Admin) -> Profile:
    p = require(db.get(Person, pid, with_for_update=True))
    src = require(db.get(Version, vid))
    if src.person_id != p.id or p.archived or src.state != "historical":
        reject("只允许恢复本人的历史版本")
    if db.scalar(select(Version.id).where(Version.person_id == pid, Version.state == "draft")):
        raise HTTPException(409, "已有草稿，请先处理，以免丢失编辑")
    if not all(
        fact(db, c)
        for c in db.scalars(select(Claim).where(Claim.version_id == vid, Claim.status == "verified"))
    ):
        reject("历史版本依赖已撤回的史料")
    v = make_draft(db, p, src)
    save(db, user, "历史版本转草稿", pid, f"v{src.revision}")
    return profile(db, p, v)
