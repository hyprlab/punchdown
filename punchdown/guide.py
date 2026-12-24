"""Adding several things at once: pick kinds, fill in a row for each. The last
step of the setup, and there afterwards from the list's Add menu. A row asks
only for what is quick to give; the rest is on the thing's own form."""

from flask import Blueprint, jsonify, url_for
from flask_login import login_required

from . import asset_form, hostname, numbering, saving, shell, tagging
from .catalog import FAMILIES, KINDS, of_family
from .library import Asset
from .models import db
from .security import editor_required
from .validation import json_body, refuse

bp = Blueprint("guide", __name__)


@bp.get("/guide")
@login_required
def page():
    groups = [(name, label, of_family(name)) for name, label in FAMILIES.items()]
    hosts = Asset.live().order_by(db.func.lower(Asset.name)).all()
    return shell.page("guide.html", groups=groups, hosts=hosts)


def _asset(row: dict) -> Asset:
    kind = KINDS.get(str(row.get("kind")))
    if kind is None:
        refuse("Choose what kind of thing this is.")
    details = {"url": str(row.get("url") or "").strip(), "hostname": hostname.of(str(row.get("name") or ""))}
    asked = {field.key for field in kind.fields}
    data = {
        "name": row.get("name"),
        "details": {key: value for key, value in details.items() if key in asked},
        "interfaces": [{"name": "", "ip": row.get("ip"), "mac": ""}] if kind.network else [],
        "host_id": row.get("host_id"),
    }
    asset = Asset(kind=kind.key, name="", version=1)
    with db.session.no_autoflush:
        asset_form.apply(asset, data)
        numbering.assign(asset)
    return asset


@bp.post("/guide")
@editor_required
def add():
    """One row at a time, so a mistake in one doesn't hold up the others. A
    row is saved as it is finished, and answers with its place."""
    asset = _asset(json_body())
    tagging.tag_asset(asset, [asset.spec.tag] if asset.spec.tag else [])
    saving.saved(asset)
    return jsonify(
        ok=True,
        id=asset.id,
        name=asset.name,
        kind=asset.spec.label,
        icon=asset.icon,
        url=url_for("assets.page", record_id=asset.id),
    )
