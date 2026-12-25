"""The page around every screen: the sidebar's counts, pinned records and
tags, and the settings window. A screen renders through page(), which sends
the content pane alone when the client asks for only that (?partial=1)."""

from flask import render_template, request
from flask_login import current_user

from . import admin, tagging
from .catalog import FAMILIES, KINDS, of_family
from .library import Asset, Document
from .models import db
from .tiles.models import TilesItem

SIDEBAR_TAGS = 14
SIDEBAR_PINS = 12


def page(template: str, **context) -> str:
    if request.args.get("partial") == "1":
        return render_template(template, shell="partial.html", **context)
    return render_template(template, shell="app.html", **sidebar(), **context, **admin.pane_context())


def _tiles() -> int:
    """What waits on the page for it, for those who can do something about it."""
    return TilesItem.waiting().count() if current_user.may_edit else 0


def sidebar() -> dict:
    kinds = dict(
        db.session.query(Asset.kind, db.func.count()).filter(Asset.deleted_at.is_(None)).group_by(Asset.kind)
    )
    counts = {family: sum(kinds.get(kind.key, 0) for kind in of_family(family)) for family in FAMILIES}
    trashed = sum(model.query.filter(model.deleted_at.isnot(None)).count() for model in (Document, Asset))
    tags = tagging.counts()
    pins = [record for model in (Asset, Document) for record in model.live().filter(model.pinned.is_(True))]
    return {
        "counts": {
            "document": Document.live().count(),
            "tag": len(tags),
            "trash": trashed,
            **counts,
            "tiles": _tiles(),
        },
        "side_tags": list(tags.items())[:SIDEBAR_TAGS],
        "side_pins": sorted(pins, key=lambda record: record.title.lower())[:SIDEBAR_PINS],
        "may_edit": current_user.may_edit,
        "all_tags": tagging.everything() if current_user.may_edit else {},
        "kinds": KINDS,
    }
