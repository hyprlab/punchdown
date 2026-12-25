"""Records as the API gives and takes them. Saving goes the way the panel's
forms do (asset_form.py, documents.py), so a value is checked, tagged, linked
and indexed the same whoever sends it."""

from flask import request

from .. import asset_form, assets, documents, hostname, links, saving, tagging
from ..catalog import KINDS, Kind, find_kind
from ..library import Asset, Document
from ..models import db
from ..validation import refuse

NOUNS = {"asset": "hardware or software", "document": "document"}


def find(record_type: str, record_id: int, trashed: bool = False):
    model = Asset if record_type == "asset" else Document
    record = db.session.get(model, record_id)
    if record is None or (record.deleted_at is not None) != trashed:
        refuse(f"There is no {NOUNS[record_type]} with id {record_id}{' in the trash' * trashed}.", 404)
    return record


def kind_named(word: str) -> Kind:
    return find_kind(word) or refuse(f"There is no kind called {word}. The kinds are {', '.join(KINDS)}.")


# ———— Out ————


def brief(record) -> dict:
    """One line of a list."""
    found = {"id": record.id, "type": record.type, "name": record.title}
    if record.type == "asset":
        found |= {"kind": record.kind, "family": record.spec.family, "address": record.address}
    return found | {
        "tags": [tag.name for tag in record.tags],
        "updated_at": f"{record.updated_at.isoformat(timespec='seconds')}Z",
        "url": request.url_root.rstrip("/") + links.url_of(record),
    }


def _names(records) -> list[dict]:
    return [{"id": r.id, "name": r.title} for r in records if r.deleted_at is None]


def full(record) -> dict:
    """Everything but sign-ins, of which only what they are for."""
    found = brief(record) | {"pinned": record.pinned, "version": record.version}
    found["linked_from"] = [{"type": r.type, "id": r.id, "name": r.title} for r in links.linked_from(record)]
    if record.type == "document":
        return found | {"assets": _names(record.assets), "body": record.body}
    host = record.live_host
    return found | {
        "details": record.details,
        "interfaces": record.interfaces,
        "extras": record.extras,
        "runs_on": {"id": host.id, "name": host.name} if host else None,
        "runs_here": _names(record.live_guests),
        "sign_ins": [login.label or "Sign-in" for login in record.credentials],
        "documents": _names(record.documents),
        "notes": record.notes,
    }


# ———— In ————


def _details(kind: Kind, kept: dict, given: dict) -> dict:
    """What is there with what was sent over it. "" clears a field."""
    known = {field.key: field for field in kind.fields}
    if unknown := [name for name in given if name not in known]:
        refuse(f"{kind.label} has no field called {', '.join(unknown)}. Its fields are {', '.join(known)}.")
    for name, value in given.items():
        rows = isinstance(value, list) and known[name].type in asset_form.ROWS
        if not rows and not isinstance(value, str | int | float):
            refuse(f"{known[name].label} must be text.")
    return kept | given


def _asset_form(asset: Asset, kind: Kind, given: dict) -> dict:
    """The panel's form as it would be sent after these changes."""
    values, extras, tags = asset.details, asset.extras, [tag.name for tag in asset.tags]
    if asset.id and kind.key != asset.kind:
        values, extras = asset_form.carried(asset, kind)
        tags = assets.retagged(tags, asset.spec.tag, kind.tag)
    form = {
        "kind": kind.key,
        "name": given.get("name", asset.name),
        "notes": given.get("notes", asset.notes),
        "details": _details(kind, values or {}, given.get("details", {})),
        "extras": given.get("extras", extras),
        "tags": given.get("tags", tags),
    }
    if "interfaces" in given:
        form["interfaces"] = given["interfaces"]
    if "runs_on" in given:
        form["host_id"] = find("asset", given["runs_on"]).id if given["runs_on"] else None
    return form


def create_asset(given: dict) -> dict:
    """With what the form fills in by itself: the hostname and the kind's tag."""
    kind = kind_named(given["kind"])
    details = given.get("details", {})
    if any(field.type == "hostname" for field in kind.fields):
        details = {"hostname": hostname.of(given["name"])} | details
    tags = [*given.get("tags", []), *([kind.tag] if kind.tag else [])]
    asset = Asset(kind="", name="", notes="", version=1, pinned=given.get("pinned", False))
    assets.store(asset, _asset_form(asset, kind, given | {"details": details, "tags": tags}))
    return full(asset)


def _updating(record, given: dict) -> None:
    saving.check_version(record, given)
    record.version += 1
    record.pinned = given.get("pinned", record.pinned)


def update_asset(given: dict) -> dict:
    asset = find("asset", given["id"])
    kind = kind_named(given["kind"]) if "kind" in given else asset.spec
    form, old = _asset_form(asset, kind, given), asset.name
    _updating(asset, given)
    assets.store(asset, form, renamed_from=old)
    return full(asset)


def _about(document: Document, given: dict) -> list[int]:
    """What a document is connected to: what was asked for, and what its text
    links to that it didn't before, as the editor does while one is typed."""
    ids = given.get("asset_ids")
    if ids is None:
        ids = [asset.id for asset in document.live_assets]
    before = {asset.id for asset in links.linked_assets(document.body)}
    new = [asset.id for asset in links.linked_assets(given.get("body", "")) if asset.id not in before]
    return [find("asset", one).id for one in dict.fromkeys([*ids, *new])]


def _document_form(document: Document, given: dict) -> dict:
    return {
        "title": given.get("title", document.title),
        "body": given.get("body", document.body),
        "assets": _about(document, given),
        "tags": given.get("tags", tagging.given_tags(document) if document.id else []),
    }


def create_document(given: dict) -> dict:
    document = Document(title="", body="", version=1, pinned=given.get("pinned", False))
    documents.store(document, _document_form(document, given))
    return full(document)


def update_document(given: dict) -> dict:
    document = find("document", given["id"])
    form, old = _document_form(document, given), document.title
    _updating(document, given)
    documents.store(document, form, renamed_from=old)
    return full(document)
