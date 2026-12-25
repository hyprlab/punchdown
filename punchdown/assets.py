"""Hardware and software: the lists, an asset's page with its documents, its
form in the panel, and its sign-ins."""

from flask import Blueprint, abort, jsonify, render_template, request
from flask_login import login_required
from sqlalchemy import func

from . import (
    asset_form,
    encryption,
    hostname,
    links,
    listing,
    markdown,
    numbering,
    offers,
    saving,
    shell,
    tagging,
    vault,
)
from .catalog import FAMILIES, KINDS, Kind, of_family
from .library import Asset, Document
from .models import db
from .security import editor_required
from .tiles import client
from .tiles.models import TilesLink
from .validation import json_body

bp = Blueprint("assets", __name__)

SORTS = {
    "name": ("Name, A to Z", (func.lower(Asset.name),)),
    "kind": ("Kind", (Asset.kind, func.lower(Asset.name))),
    "edited": ("Last edited", (Asset.updated_at.desc(),)),
    "newest": ("Newest first", (Asset.created_at.desc(),)),
}


@bp.get("/hardware")
@login_required
def hardware():
    return _family("hardware")


@bp.get("/software")
@login_required
def software():
    return _family("software")


def _family(family: str) -> str:
    kinds = of_family(family)
    every = Asset.live().filter(Asset.kind.in_([kind.key for kind in kinds]))
    counts = dict(every.with_entities(Asset.kind, func.count()).group_by(Asset.kind).all())
    kind = listing.choice("kind", counts, "")
    return shell.page(
        "assets.html",
        family=family,
        title=FAMILIES[family],
        listing=listing.of(every.filter_by(kind=kind) if kind else every, SORTS),
        sorts=SORTS,
        kind=KINDS.get(kind),
        kind_counts=[(k, counts[k.key]) for k in kinds if k.key in counts],
        total=sum(counts.values()),
    )


@bp.get("/assets/<int:record_id>")
@login_required
def page(record_id):
    asset = saving.find("asset", record_id)
    documents = [d for d in asset.documents if d.deleted_at is None]
    documents.sort(key=lambda d: (not d.pinned, d.title.lower()))
    return shell.page(
        "asset.html",
        record=asset,
        documents=documents,
        below=_below(asset, {d.id for d in documents}),
        notes=markdown.render(asset.notes),
        logins=[(c, vault.peek(c.username)) for c in asset.credentials],
        in_tiles=_in_tiles(asset),
        backlinks=[r for r in links.linked_from(asset) if r not in documents],
    )


def _in_tiles(asset: Asset) -> str:
    """What the service is called that is matched with it."""
    link = TilesLink.query.filter_by(asset_id=asset.id).first() if client.ready() else None
    return link.name if link else ""


def _below(asset: Asset, shown: set[int]) -> list[tuple[Document, Asset]]:
    """The documents of what runs on this asset: a server's page also leads
    to the ones about its virtual machines and services."""
    found, queue, seen = {}, list(asset.live_guests), {asset.id}
    while queue:
        guest = queue.pop(0)
        if guest.id in seen:
            continue
        seen.add(guest.id)
        queue += guest.live_guests
        for document in guest.documents:
            if document.deleted_at is None and document.id not in shown:
                found.setdefault(document.id, (document, guest))
    return sorted(found.values(), key=lambda row: row[0].title.lower())


# ———— The panel ————


@bp.get("/assets/new")
@editor_required
def choose():
    """The first step of adding: what kind of thing it is."""
    family = listing.choice("family", FAMILIES, "hardware")
    return render_template(
        "panels/kinds.html",
        family=family,
        groups=[(name, label, of_family(name)) for name, label in FAMILIES.items()],
        name=request.args.get("name", ""),
    )


def _kind_or_404(key: str | None) -> Kind:
    kind = KINDS.get(key or "")
    return kind or abort(404)


@bp.get("/assets/form")
@editor_required
def new_form():
    kind = _kind_or_404(request.args.get("kind"))
    host = Asset.live().filter_by(id=request.args.get("host", type=int)).first()
    blank = Asset(kind=kind.key, name=request.args.get("name", "")[:200], version=0, host=None)
    values = {"hostname": hostname.of(blank.name)}
    return _form(blank, kind, values, [], host, [kind.tag] if kind.tag else [])


@bp.get("/assets/<int:record_id>/form")
@editor_required
def form(record_id):
    """The form of an existing asset. ?kind= is its form as another kind,
    with the values carried over; nothing changes until it is saved."""
    asset = saving.find("asset", record_id)
    kind = _kind_or_404(request.args.get("kind") or asset.kind)
    values, extras, tags = asset.details, asset.extras, [tag.name for tag in asset.tags]
    if kind.key != asset.kind:
        values, extras = asset_form.carried(asset, kind)
        tags = retagged(tags, asset.spec.tag, kind.tag)
    return _form(asset, kind, values, extras, asset.live_host, tags)


def retagged(tags: list[str], old: str, new: str) -> list[str]:
    """The tag of the old kind made that of the new one, if it is still there."""
    if old not in tags:
        return tags
    return [tag for tag in dict.fromkeys(new if tag == old else tag for tag in tags) if tag]


def _form(asset: Asset, kind: Kind, values: dict, extras: list, host: Asset | None, tags: list) -> str:
    library = offers.Library(but=asset.id)
    return render_template(
        "panels/asset.html",
        record=asset,
        kind=kind,
        kinds=of_family(kind.family),
        values=values,
        extras=extras,
        host=host,
        interfaces=asset.interfaces or [],
        logins=[(c, vault.peek(c.username)) for c in asset.credentials],
        tags=tags,
        offers=offers.for_asset(kind, library),
        domains=library.domains(),
        web_port=offers.web_port(kind),
        next_tag="" if asset.id else numbering.upcoming(),
    )


@bp.get("/assets/models/<kind>/<field>")
@editor_required
def models(kind, field):
    """What a make, a model or a part can be, for what is typed in its list."""
    words, maker = (request.args.get(name, "")[:200] for name in ("q", "maker"))
    return jsonify(offers.found(_kind_or_404(kind), field, words, maker))


# ———— Saving ————


def store(asset: Asset, data: dict, renamed_from: str = "") -> None:
    """Put a form's values on an asset and save it. The API's way in too."""
    with db.session.no_autoflush:
        asset_form.apply(asset, data)
        if asset.id is None:
            numbering.assign(asset)
        db.session.add(asset)
    tagging.tag_asset(asset, tagging.clean_list(data.get("tags")))
    saving.saved(asset, renamed_from=renamed_from)


def _save(asset: Asset, data: dict, renamed_from: str = ""):
    store(asset, data, renamed_from)
    return jsonify(ok=True, url=links.url_of(asset), id=asset.id, version=asset.version)


@bp.post("/assets")
@editor_required
def create():
    return _save(Asset(kind="", name="", version=1), json_body())


@bp.post("/assets/<int:record_id>")
@editor_required
def update(record_id):
    asset, data = saving.find("asset", record_id), json_body()
    saving.check_version(asset, data)
    old = asset.name
    asset.version += 1
    return _save(asset, data, renamed_from=old)


@bp.post("/assets/<int:record_id>/logins/<int:login_id>")
@editor_required
def reveal(record_id, login_id):
    """One password, decrypted for the person who asked to see or copy it."""
    asset = saving.find("asset", record_id)
    login = next((c for c in asset.credentials if c.id == login_id), None) or abort(404)
    password = vault.decrypt(login.password)
    encryption.record(asset, login)
    return jsonify(ok=True, password=password)


@bp.post("/assets/<int:record_id>/documents")
@editor_required
def attach(record_id):
    """Connect an existing document, or take it off."""
    asset, data = saving.find("asset", record_id), json_body()
    document = saving.find("document", data.get("document_id") or 0)
    if data.get("attached", True) and asset not in document.assets:
        document.assets.append(asset)
    elif not data.get("attached", True) and asset in document.assets:
        document.assets.remove(asset)
    document.version += 1
    saving.saved(document)
    return jsonify(ok=True)
