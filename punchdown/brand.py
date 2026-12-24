"""What brands a printed label: whose equipment it is ("Property of ...") and
a logo. An admin sets both in Settings > Asset tags.

The name is a setting. The logo has a one-row table, so a copy of the database
carries it. A PNG, JPEG or WebP is made a PNG no larger than prints sharp. An
SVG is kept as it is once it is known to be one, and only ever shown as a
picture.
"""

from flask import url_for

from . import pictures
from .models import db, get_setting, set_setting, utcnow
from .validation import clean_text

OWNER_MAX = 80
MAX_MB = 2
REFUSAL = "The logo must be a PNG, JPEG, WebP or SVG image."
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


def save_logo(upload) -> None:
    data = pictures.read(upload, MAX_MB, "a logo")
    is_svg = pictures.is_svg(data)
    found = logo() or LabelLogo(id=1)
    found.mime = "image/svg+xml" if is_svg else "image/png"
    found.data = pictures.svg(data) if is_svg else pictures.raster(data, FIT, "PNG", REFUSAL)
    found.updated_at = utcnow()
    db.session.add(found)
    db.session.commit()


def remove_logo() -> None:
    LabelLogo.query.delete()
    db.session.commit()
