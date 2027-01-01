"""Reviewed exhibition metadata. Only published entries are public."""

import json

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select

from .auth import DB
from .catalog import published
from .db import Setting
from .topics import Slug

router = APIRouter()


class Reign(BaseModel):
    name: str
    era: str
    start: int
    end: int
    line: str
    url: HttpUrl


class Event(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    year: int = Field(ge=-10000, le=2200)
    theme: str = Field(min_length=1, max_length=24)
    title: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=500)
    slug: str = Field(default="", max_length=56)
    source: str = Field(min_length=1, max_length=120)
    url: HttpUrl


class Volume(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    slug: Slug
    era: str = Field(min_length=1, max_length=30)
    title: str = Field(min_length=1, max_length=40)
    intro: str = Field(min_length=1, max_length=250)
    events: list[Event] = Field(max_length=500)


def seed_volumes(db, root):
    from .db import Claim, Person
    from .topics import supported

    if not db.scalar(select(Setting.id).where(Setting.key == "maritime-v1")):
        content = json.loads((root / "maritime.json").read_text("utf-8"))
        journeys = db.scalar(select(Setting).where(Setting.key == "journeys"))
        atlas = db.scalar(select(Setting).where(Setting.key == "atlas"))
        if journeys and atlas:
            points = []
            for pt in content["points"]:
                row = db.execute(
                    supported.where(Person.slug == pt.pop("slug"), Claim.body.contains(pt["name"]))
                ).first()
                if row:
                    points.append(dict(pt, claim_id=str(row[2].id)))
            atlas.data = atlas.data + points
            journeys.data = journeys.data + [content["journey"]]
            db.add(Setting(key="maritime-v1", data={}))
    if not db.scalar(select(Setting.id).where(Setting.key == "topic:frontier")):
        link = db.execute(
            supported.where(Person.slug == "zhang-juzheng", Claim.body.contains("戚继光"))
        ).first()
        target = db.scalar(select(Person.id).where(Person.slug == "qi-jiguang"))
        if link and target:
            data = {
                "slug": "frontier",
                "title": "明代北防与用人",
                "question": "从张居正的用人看戚继光的蓟门守备。",
                "links": [{"claim_id": str(link[2].id), "person_id": str(target), "label": "戚继光"}],
            }
            db.add(Setting(key="topic:frontier", data={"draft": data, "live": data, "revision": 1}))
    for obj in json.loads((root / "volumes.json").read_text("utf-8")):
        key = "volume:" + obj["slug"]
        if not db.scalar(select(Setting.id).where(Setting.key == key)):
            volume = Volume.model_validate(obj).model_dump(mode="json")
            db.add(Setting(key=key, data={"live": volume, "draft": volume, "revision": 1}))
    if not db.scalar(select(Setting.id).where(Setting.key == "throne")):
        rows = json.loads((root / "throne.json").read_text("utf-8"))
        db.add(Setting(key="throne", data=[Reign(**r).model_dump(mode="json") for r in rows]))


@router.get("/library/reigns")
def reigns(db: DB) -> list[Reign]:
    return db.scalar(select(Setting.data).where(Setting.key == "throne")) or []


@router.get("/library/volumes")
def volumes(db: DB) -> list[Volume]:
    active = {p.slug for p, v in db.execute(published)}
    results = []
    for item in db.scalars(
        select(Setting).where(Setting.key.like("volume:%")).order_by(Setting.created_at)
    ):
        data = item.data.get("live")
        if data:
            v = Volume.model_validate(data)
            v.events = sorted(
                [e for e in v.events if not e.slug or e.slug in active], key=lambda e: e.year
            )
            results.append(v)
    return results
