"""Settings > Tiles, for admins: connecting, the wizard that matches services
with what is here, and what is done with changes."""

from flask import Blueprint, jsonify, request

from ..library import Asset
from ..models import db, set_setting
from ..security import admin_required
from ..validation import json_body, refuse
from . import bring, client, kinds, loop, matching, sync
from .client import ASK, AUTO, IN, OUT, WAYS, Client
from .models import TilesItem, TilesLink

bp = Blueprint("tiles_settings", __name__, url_prefix="/admin/tiles")

SHOWN = 200  # rows a report lists
STATES = ("changed", "new", "same")  # in the order they are worth a look
KEYS = {"tiles": IN, "here": OUT}
# What the wizard starts with: changing the dashboard's own file is asked about.
USUAL = {"tiles": AUTO, "here": ASK}


def pane() -> dict:
    """What the section shows."""
    if not client.connected():
        return {"url": ""}
    links = TilesLink.query.order_by(db.func.lower(TilesLink.name)).all()
    return {
        "url": client.get_setting(client.URL),
        "ways": client.ways(),
        "ready": client.ready(),
        "state": sync.state(),
        "matched": [link for link in links if link.asset_id],
        "left": sum(link.asset_id is None for link in links),
        "waiting": TilesItem.waiting().count(),
    }


@bp.post("/connect")
@admin_required
def connect():
    """Use a link made in Tiles. The matches of an earlier connection to the
    same Tiles still stand."""
    tiles = Client.of_link(json_body().get("link"))
    tiles.hello(request.url_root.rstrip("/"))
    with sync.LOCK:
        known = tiles.services().keys()
        links = TilesLink.query.all()
        if not any(link.service_id in known for link in links):
            for link in links:
                db.session.delete(link)
            TilesItem.query.delete()
        tiles.save()
    return jsonify(ok=True, url=tiles.url, may_change=tiles.may_change)


@bp.post("/disconnect")
@admin_required
def disconnect():
    with sync.LOCK:
        client.forget()
        TilesItem.waiting().delete()
        db.session.commit()
    return jsonify(ok=True)


# ———— The wizard ————


def _service(service: dict, match, left: bool) -> dict:
    said = service["fields"]
    return {
        "id": service["id"],
        "name": said["name"],
        "group": service["group"],
        "about": said["url"] or said["ip"] or "",
        "kind": kinds.guess(service),
        "left": left,
        "match": match.asset_id if match else None,
        "sure": bool(match and match.sure),
        "why": match.why if match else [],
    }


@bp.get("/review")
@admin_required
def review():
    """The services not matched yet, each with what it likely is."""
    tiles = Client.saved()
    services = tiles.services()
    links = {link.service_id: link for link in TilesLink.query}
    open_ = [s for s in services.values() if s["id"] not in links or links[s["id"]].asset_id is None]
    free = matching.free()
    found = matching.suggest(open_, free)
    return jsonify(
        ok=True,
        services=[_service(s, found.get(s["id"]), s["id"] in links) for s in open_],
        assets=[
            {"id": a.id, "name": a.name, "about": " · ".join(filter(None, (a.spec.label, _where(a))))}
            for a in free
        ],
        kinds=kinds.offered(),
        ways=USUAL | {side: way for side, way in client.ways().items() if way},
        may_change=tiles.may_change,
    )


def _where(asset: Asset) -> str:
    return asset.address or asset.details.get("url", "")


@bp.post("/bring")
@admin_required
def bring_in():
    """Try what was chosen, or with save make it."""
    data, tiles = json_body(), Client.saved()
    ways = _checked(data.get("ways") or {})
    save = bool(data.get("save"))
    with sync.LOCK:
        try:
            report = bring.bring(tiles.services(), bring.Plan.of(data.get("plan")), save)
            if save:
                db.session.commit()
                _keep(ways)
        finally:
            db.session.rollback()
    if save:
        loop.nudge()
    return jsonify(
        ok=True,
        saved=save,
        batch=report.batch,
        made=[{"what": what, "count": count} for what, count in report.made.most_common()],
        total=sum(report.made.values()),
        matched=report.matched,
        changed=report.changed,
        left=report.left,
        rows=sorted(report.rows, key=lambda row: STATES.index(row["state"]))[:SHOWN],
        more_rows=max(0, len(report.rows) - SHOWN),
        notes=report.notes[:SHOWN],
    )


@bp.post("/undo")
@admin_required
def undo():
    with sync.LOCK:
        return jsonify(ok=True, count=bring.undo(str(json_body().get("batch") or "")))


# ———— Afterwards ————


def _checked(ways) -> dict[str, str]:
    if not isinstance(ways, dict) or ways.keys() - KEYS.keys() or set(ways.values()) - set(WAYS):
        refuse("Choose from the list.")
    return ways


def _keep(ways: dict[str, str]) -> None:
    for side, way in ways.items():
        set_setting(KEYS[side], way)


@bp.post("/ways")
@admin_required
def set_ways():
    _keep(_checked(json_body()))
    loop.nudge()
    return jsonify(ok=True)


@bp.post("/sync")
@admin_required
def sync_now():
    said = sync.run()
    if said.problem:
        refuse(said.problem, client.DOWN)
    return jsonify(ok=True, waiting=TilesItem.waiting().count())


@bp.post("/links/<int:link_id>/unlink")
@admin_required
def unlink(link_id):
    """The two go their own ways. Nobody is asked about it as a new service."""
    with sync.LOCK:
        db.get_or_404(TilesLink, link_id).asset_id = None
        db.session.commit()
    return jsonify(ok=True)
