"""What the operations do (operations.py lists them): each takes its checked
arguments and gives an object back. Creating and changing records is
library.py's."""

from collections.abc import Callable

from flask import current_app
from flask_login import current_user

from .. import index, search, tagging
from ..catalog import KINDS, Field, of_family
from ..library import Asset, Document
from ..models import db
from ..query import parse
from ..records import KEEP_DAYS
from ..saving import restore, trash
from ..validation import refuse
from . import library

PAGE = 50  # what a page of a list has unless asked for otherwise


# ———— Reading ————


def whoami(_given: dict) -> dict:
    from .. import __version__

    return {
        "app": current_app.config["APP_NAME"],
        "version": __version__,
        "user": current_user.display_name,
        "role": current_user.role,
        "documents": Document.live().count(),
        "assets": Asset.live().count(),
    }


def _paged(given: dict, found: list) -> dict:
    """One more than a page was asked for, to know whether there is another."""
    size = given.get("limit", PAGE)
    return {"found": found[:size], "page": given.get("page", 1), "more": len(found) > size}


def _span(given: dict) -> tuple[int, int]:
    size = given.get("limit", PAGE)
    return size + 1, (given.get("page", 1) - 1) * size


def find(given: dict) -> dict:
    results = search.run(parse(given["query"][:500]), *_span(given))
    hits = [library.brief(h.record) | {"excerpt": h.snippet.striptags()} for h in results.hits]
    found = _paged(given, hits)
    return found | ({"did_you_mean": results.suggestion} if results.suggestion else {})


def _list(given: dict, query, model, order) -> dict:
    if "tag" in given:
        query = query.filter(tagging.tagged(model, tagging.clean(given["tag"])))
    size, start = _span(given)
    return _paged(given, [library.brief(r) for r in query.order_by(order).offset(start).limit(size)])


def list_assets(given: dict) -> dict:
    query = Asset.live()
    if "family" in given:
        query = query.filter(Asset.kind.in_([kind.key for kind in of_family(given["family"])]))
    if "kind" in given:
        query = query.filter_by(kind=library.kind_named(given["kind"]).key)
    if "runs_on" in given:
        query = query.filter_by(host_id=given["runs_on"])
    return _list(given, query, Asset, db.func.lower(Asset.name))


def list_documents(given: dict) -> dict:
    query = Document.live()
    if "asset_id" in given:
        query = query.filter(Document.assets.any(Asset.id == given["asset_id"]))
    return _list(given, query, Document, db.func.lower(Document.title))


def list_kinds(_given: dict) -> dict:
    return {
        "kinds": [{"kind": k.key, "name": k.label, "family": k.family, "for": k.hint} for k in KINDS.values()]
    }


HOW = {
    "date": "a date, 2026-03-14",
    "url": "an address that starts with http:// or https://",
    "number": "a number",
    "choices": "any number of things, with commas between them",
    "lines": "text, which can have several lines",
    "drives": "a drive a line: 2 × 1 TB NVMe, Mirrored, VMs; notes",
    "map": "one a line: 1: what is there",
    "hostname": "a hostname; left out, it is made from the name",
}


def _field(field: Field) -> dict:
    found = {"field": field.key, "name": field.label, "takes": HOW.get(field.type, "text")}
    if field.options:
        found |= {"takes": "one of options", "options": list(field.options)}
    return found | ({"unit": field.unit} if field.unit else {})


def describe_kind(given: dict) -> dict:
    kind = library.kind_named(given["kind"])
    fields = [_field(field) for field in kind.fields]
    return {"kind": kind.key, "name": kind.label, "family": kind.family, "tag": kind.tag, "details": fields}


# ———— Changing ————


def delete(record_type: str) -> Callable[[dict], dict]:
    def does(given: dict) -> dict:
        record = library.find(record_type, given["id"])
        trash(record)
        return {"deleted": record.title, "id": record.id, "restorable_for_days": KEEP_DAYS}

    return does


def bring_back(record_type: str) -> Callable[[dict], dict]:
    def does(given: dict) -> dict:
        record = library.find(record_type, given["id"], trashed=True)
        restore(record)
        return library.full(record)

    return does


def change_tag(old: str, new: str) -> dict:
    name, wanted = tagging.clean(old), tagging.clean(new)
    if name not in tagging.everything():
        refuse(f"There is no tag called {old}.", 404)
    if new and (not wanted or len(wanted) > tagging.MAX_TAG):
        refuse("Give the tag a name with at least one letter in it.")
    changed = tagging.rename(name, wanted)
    index.put(*changed)
    tagging.sweep()
    db.session.commit()
    return {"tag": wanted or None, "was": name, "records_changed": len(changed)}


def list_tags(_given: dict) -> dict:
    return {"tags": [{"tag": name, "records": count} for name, count in tagging.everything().items()]}


def read(record_type: str) -> Callable[[dict], dict]:
    return lambda given: library.full(library.find(record_type, given["id"]))
