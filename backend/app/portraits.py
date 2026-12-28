"""Versioned, non-executable portrait uploads with a separate private preview."""

from io import BytesIO
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Body, HTTPException, Query, Response
from PIL import Image, ImageOps
from sqlalchemy import select

from .auth import DB, Admin, limited
from .catalog import Profile, profile, require
from .db import Person, PortraitAsset, Version
from .editor import draft, save

router = APIRouter()
MAX_BYTES = 8 * 1024 * 1024


def encode(data):
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "文件不能超过 8 MiB")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as img:
            if (
                min(img.size) < 128
                or max(img.size) > 6000
                or img.width * img.height > 16000000
                or getattr(img, "is_animated", False)
            ):
                raise HTTPException(422, "单张静态图片的边长需在 128–6000 像素，且不超过 1600 万像素")
            img = ImageOps.exif_transpose(img)
            img.thumbnail((1200, 1600), Image.Resampling.LANCZOS)
            pixels = img.convert("RGBA")
            canvas = Image.new("RGB", pixels.size, "#142936")
            canvas.paste(pixels, mask=pixels.getchannel("A"))
            out = BytesIO()
            canvas.save(out, "WEBP", quality=88)
            return out.getvalue()
    except OSError, ValueError, Image.DecompressionBombError, SyntaxError, OverflowError:
        raise HTTPException(422, "请使用有效的 JPEG、PNG 或 WebP 静态图片")


def assign(db, admin, pid, version_id, asset):
    p = require(db.get(Person, pid, with_for_update=True))
    v = draft(db, pid)
    if p.archived or v.id != version_id:
        raise HTTPException(409, "人物已归档或草稿已更新，请重新打开")
    old = v.portrait
    v.portrait = asset
    db.flush()
    if old and not db.scalar(select(Version.id).where(Version.portrait_id == old.id)):
        db.delete(old)
    save(db, admin, "设置草稿肖像" if asset else "恢复默认肖像", pid, asset.credit if asset else "")
    return profile(db, p, v)


@router.put("/admin/persons/{pid}/portrait")
def upload(
    pid: UUID,
    version_id: UUID,
    db: DB,
    admin: Admin,
    kind: Literal["ai", "licensed"],
    credit: Annotated[str, Query(min_length=1, max_length=180)],
    data: Annotated[bytes, Body(media_type="application/octet-stream")],
) -> Profile:
    limited("portrait:" + str(admin.id), 30, 60)
    if not credit.strip():
        raise HTTPException(422, "请填写图片出处或制作说明")
    asset = PortraitAsset(person_id=pid, kind=kind, credit=credit.strip(), data=encode(data))
    return assign(db, admin, pid, version_id, asset)


@router.delete("/admin/persons/{pid}/portrait")
def remove(pid: UUID, version_id: UUID, db: DB, admin: Admin) -> Profile:
    return assign(db, admin, pid, version_id, None)


def read_asset(db, aid, preview):
    stmt = (
        select(PortraitAsset.data)
        .join(Version, Version.portrait_id == PortraitAsset.id)
        .join(Person, Person.id == Version.person_id)
        .where(PortraitAsset.id == aid, PortraitAsset.person_id == Person.id, ~Person.archived)
    )
    if not preview:
        stmt = stmt.where(Version.state == "published")
    return Response(
        require(db.scalar(stmt)), media_type="image/webp", headers={"X-Content-Type-Options": "nosniff"}
    )


@router.get("/portraits/{aid}", response_class=Response)
def image(aid: UUID, db: DB) -> Response:
    return read_asset(db, aid, False)


@router.get("/admin/portraits/{aid}", response_class=Response)
def preview(aid: UUID, db: DB, admin: Admin) -> Response:
    return read_asset(db, aid, True)
