"""What brands a printed label: whose equipment it is ("Property of ...") and
a logo. An admin sets both in Settings > Asset tags.

The name is a setting. The logo has a one-row table, so a copy of the database
carries it. A PNG, JPEG or WebP is made a PNG no larger than prints sharp. An
SVG is kept as it is once it is known to be one, and only ever shown as a
picture.
"""

import io
import xml.etree.ElementTree as ET

from flask import url_for
from PIL import Image, UnidentifiedImageError

from .models import db, get_setting, set_setting, utcnow
from .validation import clean_text, refuse

OWNER_MAX = 80
MAX_BYTES = 2 * 1024 * 1024
# A raster logo is scaled down to fit this, in pixels: over 600 dpi on a label.
FIT = (1200, 600)


class LabelLogo(db.Model):
    __tablename__ = "label_logo"

    id = db.Column(db.Integer, primary_key=True)
    mime = db.Column(db.String(40), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)


def owner() -> str:
    return get_setting("label_owner") or ""


def set_owner(name) -> None:
    set_setting("label_owner", clean_text(name, OWNER_MAX, "The name"))


def logo() -> LabelLogo | None:
    return db.session.get(LabelLogo, 1)


def logo_url() -> str:
    """Changed with each new logo, so a browser doesn't print the old one."""
    found = logo()
    return url_for("labels.logo", v=int(found.updated_at.timestamp())) if found else ""


def _svg(data: bytes) -> bytes:
    # No DOCTYPE, so no entities: nothing to expand and nothing to fetch.
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        refuse("The SVG can't have a DOCTYPE. Save it again as plain SVG.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        refuse("That SVG can't be read.")
    if root.tag not in ("svg", "{http://www.w3.org/2000/svg}svg"):
        refuse("That file is not an SVG image.")
    return data


def _raster(data: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            picture = image.convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        refuse("The logo must be a PNG, JPEG, WebP or SVG image.")
    picture.thumbnail(FIT)
    out = io.BytesIO()
    picture.save(out, "PNG", optimize=True)
    return out.getvalue()


def save_logo(upload) -> None:
    data = upload.read(MAX_BYTES + 1)
    if not data:
        refuse("Choose a logo.")
    if len(data) > MAX_BYTES:
        refuse("The logo can be at most 2 MB.")
    is_svg = data.lstrip()[:5] in (b"<?xml", b"<svg ")
    found = logo() or LabelLogo(id=1)
    found.mime = "image/svg+xml" if is_svg else "image/png"
    found.data = _svg(data) if is_svg else _raster(data)
    found.updated_at = utcnow()
    db.session.add(found)
    db.session.commit()


def remove_logo() -> None:
    LabelLogo.query.delete()
    db.session.commit()
