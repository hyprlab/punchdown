"""The page of what waits, for those who may change the library."""

from flask import Blueprint, jsonify

from .. import shell
from ..security import editor_required
from ..validation import json_body
from . import client, fields, kinds, matching, sync, tank
from .client import Client
from .compare import BOTH
from .models import TilesItem

bp = Blueprint("tiles", __name__, url_prefix="/tiles")


@bp.get("")
@editor_required
def page():
    items = TilesItem.waiting().order_by(TilesItem.name, TilesItem.id).all()
    changes: dict[str, list[TilesItem]] = {}
    for item in items:
        if item.kind == "change":
            changes.setdefault(item.service_id, []).append(item)
    return shell.page(
        "tiles.html",
        changes=list(changes.values()),
        clear=sum(item.kind == "change" and item.side != BOTH for item in items),
        gone=[item for item in items if item.kind == "gone"],
        trashed=[item for item in items if item.kind == "trashed"],
        fresh=[item for item in items if item.kind == "new"],
        done=tank.latest(),
        labels=fields.LABELS,
        state=sync.state(),
        url=client.get_setting(client.URL),
    )


@bp.get("/new")
@editor_required
def new():
    """What to offer for each service that is new in Tiles."""
    services = Client.saved().services()
    asked = [item.service_id for item in TilesItem.waiting().filter_by(kind="new")]
    waiting, free = [services[ident] for ident in asked if ident in services], matching.free()
    scored = matching.scores(waiting, free)
    found = matching.suggest(scored)
    return jsonify(
        ok=True,
        offers={
            s["id"]: {
                "kind": kinds.guess(s),
                "match": found[s["id"]].asset_id if s["id"] in found else None,
                "alike": matching.alike(scored[s["id"]]),
                "about": s["fields"]["url"] or s["fields"]["ip"] or "",
            }
            for s in waiting
        },
        assets=matching.listed(free),
        kinds=kinds.offered(),
    )


@bp.post("/<int:item_id>")
@editor_required
def decide(item_id):
    data = json_body()
    tank.decide(item_id, str(data.get("do") or ""), data)
    return jsonify(ok=True, waiting=tank.waiting())


@bp.post("/apply")
@editor_required
def apply():
    done, problem = tank.everything()
    return jsonify(ok=True, count=done, problem=problem, waiting=tank.waiting())
