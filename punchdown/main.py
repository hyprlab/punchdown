"""The home page: every document, pinned ones first."""

from flask import Blueprint
from flask_login import login_required
from sqlalchemy import func

from . import listing, shell
from .library import Asset, Document

bp = Blueprint("main", __name__)

SORTS = {
    "edited": ("Last edited", (Document.updated_at.desc(),)),
    "title": ("Title, A to Z", (func.lower(Document.title),)),
    "newest": ("Newest first", (Document.created_at.desc(),)),
    "oldest": ("Oldest first", (Document.created_at,)),
}
FILTERS = {
    "pinned": ("Pinned", lambda: Document.pinned.is_(True)),
    "loose": ("Not attached", lambda: ~Document.assets.any(Asset.deleted_at.is_(None))),
    "untagged": ("Untagged", lambda: ~Document.tags.any()),
}


@bp.get("/")
@login_required
def index():
    name = listing.choice("filter", FILTERS, "")
    query = Document.live()
    counts = {key: query.filter(condition()).count() for key, (_label, condition) in FILTERS.items()}
    return shell.page(
        "documents.html",
        listing=listing.of(query.filter(FILTERS[name][1]()) if name else query, SORTS),
        sorts=SORTS,
        filter=name,
        filters=[(key, label, counts[key]) for key, (label, _condition) in FILTERS.items()],
        total=query.count(),
        # Nothing at all yet: the page says how to start instead.
        fresh=not name and Document.live().first() is None and Asset.live().first() is None,
    )
