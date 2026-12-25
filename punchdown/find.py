"""The search page, and the suggestions the editor and the form's pickers
type ahead with."""

from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import func

from . import links, listing, search, shell, tagging
from .catalog import FAMILIES, KINDS
from .library import Asset, Document
from .query import parse

bp = Blueprint("search", __name__)

SUGGESTIONS = 8


@bp.get("/search")
@login_required
def page():
    query = parse(request.args.get("q", "")[:500])
    page_number, size = listing.page_number(), listing.page_size()
    results = search.run(query, size + 1, (page_number - 1) * size)
    return shell.page(
        "search.html",
        query=query,
        results=results,
        hits=results.hits[:size],
        page=page_number,
        has_more=len(results.hits) > size,
        recent=_recent() if query.empty else [],
        known_tags=list(tagging.counts())[:12] if query.empty else [],
    )


def _recent() -> list:
    """What was edited last, for a search nothing has been typed in yet."""
    found = [r for m in (Document, Asset) for r in m.live().order_by(m.updated_at.desc()).limit(6)]
    return sorted(found, key=lambda record: record.updated_at, reverse=True)[:6]


# ———— Suggestions ————


@bp.get("/suggest/<what>")
@login_required
def suggest(what):
    text = request.args.get("q", "").strip().lower()
    make = {"tag": _tags, "asset": _assets, "document": _documents, "link": _links}.get(what, lambda _t: [])
    return jsonify(ok=True, found=make(text)[:SUGGESTIONS])


def _ranked(records, text: str) -> list:
    """Names that start with the text, then those with a word that does, then
    the rest."""

    def rank(record):
        name = record.title.lower()
        return (0 if name.startswith(text) else 1 if f" {text}" in name else 2, name)

    return sorted(records, key=rank)


def _named(model, column, text: str) -> list:
    rows = model.live()
    if text:
        rows = rows.filter(func.lower(column).contains(text, autoescape=True))
        return _ranked(rows.limit(200), text)
    return rows.order_by(model.updated_at.desc()).limit(SUGGESTIONS).all()


def _tags(text: str) -> list[dict]:
    # The most used first, and what nothing has yet last.
    known = [*tagging.counts(), *tagging.everything()]
    names = [name for name in dict.fromkeys(known) if tagging.clean(text) in name]
    start = tagging.clean(text)
    names.sort(key=lambda name: not name.startswith(start))
    return [{"value": name, "label": name} for name in names]


def _assets(text: str) -> list[dict]:
    return [
        {"value": a.id, "label": a.name, "hint": a.spec.label, "icon": a.icon}
        for a in _named(Asset, Asset.name, text)
    ]


def _documents(text: str) -> list[dict]:
    hint = "Document"
    return [
        {"value": d.id, "label": d.title, "hint": hint, "icon": "document"}
        for d in _named(Document, Document.title, text)
    ]


def _links(text: str) -> list[dict]:
    """Anything a [[link]] can name, with what to write for it."""
    records = _named(Document, Document.title, text) + _named(Asset, Asset.name, text)
    return [
        {
            "value": links.insertion(record),
            "label": record.title,
            "hint": "Document" if record.type == "document" else record.spec.label,
            "icon": "document" if record.type == "document" else record.icon,
        }
        for record in _ranked(records, text)[:SUGGESTIONS]
    ]


def operators() -> list[tuple[str, str]]:
    """What can be typed, for the search page to show."""
    kind = next(iter(KINDS))
    return [
        ('"zfs send"', "Those words together"),
        ("-draft", "Without a word"),
        ("tag:backup", "With a tag, or #backup"),
        ("on:pve1", "Connected to one piece of hardware or software"),
        (f"kind:{kind}", "One kind of thing"),
        (f"type:{next(iter(FAMILIES))}", "Documents, hardware or software"),
        ("title:restore", "In the title"),
        ("edited:7d", "Changed in the last 7 days"),
        ("is:pinned", "Pinned, untagged or loose (attached to nothing)"),
    ]
