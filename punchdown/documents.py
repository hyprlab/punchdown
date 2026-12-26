"""Documents: their list, a document's own page, its form in the panel, the
live preview, and saving."""

from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required
from sqlalchemy import func

from . import files, links, listing, markdown, offers, saving, shell, tagging
from .library import Asset, Document, DocumentPhoto
from .markdown_guide import GUIDE
from .markdown_rules import TASK
from .models import db
from .security import editor_required
from .starters import STARTERS
from .validation import check, clean_text, json_body, refuse

bp = Blueprint("documents", __name__, url_prefix="/docs")

MAX_BODY = 1_000_000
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


@bp.get("")
@login_required
def index():
    """Every document, pinned ones first."""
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
    )


@bp.get("/<int:record_id>")
@login_required
def page(record_id):
    document = saving.find("document", record_id)
    backlinks = links.linked_from(document)
    shown = {record.ref for record in backlinks} | {
        target.record.ref for target in _links_out(document).values() if target.record
    }
    return shell.page(
        "document.html",
        record=document,
        rendered=markdown.render(document.body),
        backlinks=backlinks,
        related=tagging.related(document, shown),
    )


def _links_out(document: Document) -> dict:
    return links.resolve({m.group(1) for m in links.WIKI.finditer(document.body)})


@bp.get("/form")
@bp.get("/<int:record_id>/form")
@editor_required
def form(record_id=None):
    """The form, for the panel. A new document can come with a title, a
    starter, tags and what it is about."""
    if record_id is not None:
        document = saving.find("document", record_id)
        assets, tags = document.live_assets, tagging.given_tags(document)
        return render_template(
            "panels/document.html", record=document, assets=assets, tags=tags, offers=offers.for_document()
        )
    ids = request.args.getlist("asset", type=int)
    assets = Asset.live().filter(Asset.id.in_(ids)).all()
    draft = Document(title=request.args.get("title", "")[:200], body="", version=0)
    return render_template(
        "panels/document.html",
        record=draft,
        assets=assets,
        tags=tagging.clean_list(request.args.getlist("tag")),
        starters=STARTERS,
        offers=offers.for_document(),
    )


@bp.get("/markdown")
@login_required
def guide():
    examples = [(heading, source, markdown.render(source).html) for heading, source in GUIDE]
    return shell.page("markdown_guide.html", examples=examples)


@bp.post("/preview")
@login_required
def preview():
    """The text as it will look, and what it links to for "Connected to"."""
    text = str(json_body().get("body") or "")[:MAX_BODY]
    linked = [{"value": a.id, "label": a.name, "icon": a.icon} for a in links.linked_assets(text)]
    return jsonify(ok=True, html=markdown.render(text).html, linked=linked)


def apply(document: Document, data: dict) -> None:
    document.title = clean_text(data.get("title"), 200, "The title")
    check(None if document.title else "Give it a title.")
    document.body = str(data.get("body") or "").replace("\r\n", "\n").rstrip()
    if len(document.body) > MAX_BODY:
        refuse("This is too long for one document. Split it into several and link them.")
    if "cover" in data:
        document.cover_id = files.photo_id(data["cover"])
    if "photos" in data:
        found = files.photo_ids(data["photos"])
        document.gallery = [DocumentPhoto(upload_id=photo, position=at) for at, photo in enumerate(found)]
    ids = [value for value in data.get("assets") or [] if isinstance(value, int)]
    # One in the trash isn't in the form. It stays, for when it is restored.
    trashed = [asset for asset in document.assets if asset.deleted_at is not None]
    document.assets = Asset.live().filter(Asset.id.in_(ids)).all() + trashed


def store(document: Document, data: dict, renamed_from: str = "") -> None:
    """Put a form's values on a document and save it. The API's way in too."""
    db.session.add(document)
    apply(document, data)
    db.session.flush()
    tagging.tag_document(document, tagging.clean_list(data.get("tags")))
    saving.saved(document, renamed_from=renamed_from)


def _save(document: Document, data: dict, renamed_from: str = ""):
    store(document, data, renamed_from)
    return jsonify(ok=True, url=links.url_of(document), id=document.id, version=document.version)


@bp.post("")
@editor_required
def create():
    data = json_body()
    return _save(Document(title="", body="", version=1), data)


@bp.post("/<int:record_id>")
@editor_required
def update(record_id):
    document, data = saving.find("document", record_id), json_body()
    saving.check_version(document, data)
    old = document.title
    document.version += 1
    return _save(document, data, renamed_from=old)


@bp.post("/<int:record_id>/task")
@editor_required
def task(record_id):
    """Tick or untick one checkbox from the page: line is the one its item
    starts on, which the renderer put on the checkbox."""
    document, data = saving.find("document", record_id), json_body()
    saving.check_version(document, data)
    lines, at = document.body.split("\n"), data.get("line")
    if not isinstance(at, int) or not 0 <= at < len(lines) or not TASK.search(lines[at]):
        refuse("That checkbox isn't there any more. Reload the page.", 409)
    mark = "[x] " if data.get("done") else "[ ] "
    lines[at] = TASK.sub(mark, lines[at], count=1)
    document.body = "\n".join(lines)
    document.version += 1
    saving.saved(document)
    return jsonify(ok=True, version=document.version)
