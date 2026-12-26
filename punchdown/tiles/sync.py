"""One round: Tiles is read, and each match is compared with what it was."""

import threading
from dataclasses import dataclass
from datetime import datetime

from flask import current_app

from ..models import db, utcnow
from ..validation import Refused, refuse
from . import client
from .client import OFF, Client
from .compare import Pair, Waiting, ways_of
from .models import WAITING, TilesItem, TilesLink

KEPT = 100  # changes to look back on
EMPTY = "Tiles says it has no services, so nothing was changed here."
# A round and a person's decision never cross.
LOCK = threading.RLock()


@dataclass
class State:
    """How the last round went. The next one, a moment after a restart, says it again."""

    at: datetime | None = None
    problem: str = ""


def state() -> State:
    return current_app.extensions.setdefault("tiles-state", State())


def run() -> State:
    """A round, or why there was none."""
    said = state()
    with LOCK:
        if not client.ready():
            return said
        try:
            _round(Client.saved())
        except Refused as refused:
            db.session.rollback()
            said.problem = refused.message
        else:
            said.at, said.problem = utcnow(), ""
    return said


def _round(tiles: Client) -> None:
    services, ways, waiting = tiles.services(), client.ways(), Waiting()
    links = TilesLink.query.order_by(TilesLink.id).all()
    if not services and any(link.asset_id for link in links):
        refuse(EMPTY, client.DOWN)
    for link in links:
        _link(tiles, link, services.get(link.service_id), ways, waiting)
        if any((db.session.new, db.session.dirty, db.session.deleted)):
            db.session.commit()  # each on its own: one that fails later undoes none
    if ways["tiles"] != OFF:
        _new(services)
    _tidy(services)
    db.session.commit()


def one(link: TilesLink) -> None:
    """The same for a single match, when someone asks for it."""
    tiles = Client.saved()
    services = tiles.services()
    if not services:
        refuse(EMPTY, client.DOWN)
    _link(tiles, link, services.get(link.service_id), client.ways(), Waiting())
    db.session.commit()


def _link(tiles: Client, link: TilesLink, service: dict | None, ways: dict, waiting: Waiting) -> None:
    if link.asset_id is None:
        if service is None:
            db.session.delete(link)
        return
    ways = ways_of(link, ways)
    ident, trashed = link.service_id, link.asset.deleted_at is not None
    if service is None:
        if trashed:
            db.session.delete(link)
        elif ways["tiles"] != OFF:
            waiting.hold(link, "gone")
        return
    waiting.drop(ident, "gone")
    if trashed:
        if ways["here"] != OFF:
            waiting.hold(link, "trashed", side="here")
        return
    waiting.drop(ident, "trashed")
    Pair(tiles, link, service, waiting).compare(ways)


def _new(services: dict[str, dict]) -> None:
    known = {link.service_id for link in TilesLink.query}
    waiting = {item.service_id for item in TilesItem.waiting().filter_by(kind="new")}
    for ident, service in services.items():
        if ident not in known | waiting:
            name = str(service["fields"].get("name") or "")[:200]
            db.session.add(TilesItem(service_id=ident, name=name, kind="new", status=WAITING))


def _tidy(services: dict[str, dict]) -> None:
    """Drop what waits about nothing any more, and all but the latest that is done."""
    matched = {link.service_id for link in TilesLink.matched()}
    every = {link.service_id for link in TilesLink.query}
    for item in TilesItem.waiting():
        stale = item.service_id not in services or item.service_id in every
        if stale if item.kind == "new" else item.service_id not in matched:
            db.session.delete(item)
    done = TilesItem.query.filter(TilesItem.status != WAITING).order_by(TilesItem.id.desc())
    for item in done.offset(KEPT):
        db.session.delete(item)
