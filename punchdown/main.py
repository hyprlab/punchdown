"""The dashboard: what runs where, what was worked on lately, the dates that
are near, and what nothing is written about yet. A library with nothing in it
says how to start instead."""

from collections import defaultdict
from datetime import date
from typing import NamedTuple

from flask import Blueprint
from flask_login import login_required
from sqlalchemy.orm import joinedload

from . import shell
from .library import Artwork, Asset, Document, document_assets
from .models import db, utcnow

bp = Blueprint("main", __name__)

HOSTS = 6
RECENT = 8
UNWRITTEN = 5
# How many days before a date it is worth knowing, and how long after.
AHEAD, BEHIND = 60, 30


class Due(NamedTuple):
    asset: Asset
    label: str
    on: str
    days: int


@bp.get("/")
@login_required
def index():
    assets, running = what_runs_where()
    hosts = [asset for asset in assets if running[asset.id]]
    recent = _recent(assets)
    return shell.page(
        "dashboard.html",
        fresh=not recent,
        hosts=hosts[:HOSTS],
        more_hosts=hosts[HOSTS:],
        running=running,
        recent=recent,
        due=_due(assets),
        unwritten=unwritten(assets, running),
        hardware=sum(asset.spec.family == "hardware" for asset in assets),
        software=sum(asset.spec.family == "software" for asset in assets),
        documents=Document.live().count(),
    )


def what_runs_where() -> tuple[list[Asset], dict[int, list[Asset]]]:
    """Every asset, those with the most on them first, and what is on each."""
    # An icon's drawing is a request of its own, so it isn't read here.
    icons = joinedload(Asset.artwork).defer(Artwork.data)
    assets = sorted(Asset.live().options(icons), key=lambda asset: asset.name.lower())
    running = defaultdict(list)
    for asset in assets:
        if asset.host_id:
            running[asset.host_id].append(asset)
    # sorted() keeps those with as many in the order of their names.
    return sorted(assets, key=lambda asset: -len(running[asset.id])), running


def _recent(assets: list[Asset]) -> list[Asset | Document]:
    documents = Document.live().order_by(Document.updated_at.desc()).limit(RECENT)
    return sorted([*documents, *assets], key=lambda record: record.updated_at, reverse=True)[:RECENT]


def _due(assets: list[Asset]) -> list[Due]:
    """The dates that are near, the nearest first."""
    today, found = utcnow().date(), []
    for asset in assets:
        for field in asset.spec.fields:
            on = asset.details.get(field.key) if field.due else None
            days = _days(on, today) if on and not _retired(asset) else None
            if days is not None and -BEHIND <= days <= AHEAD:
                found.append(Due(asset, field.label, on, days))
    return sorted(found, key=lambda due: due.days)


def _days(on: str, today: date) -> int | None:
    try:
        return (date.fromisoformat(on) - today).days
    except ValueError:  # an import can bring words
        return None


def unwritten(assets: list[Asset], running: dict) -> list[Asset]:
    """Hardware, and what others run on, that no document is about."""
    query = db.select(document_assets.c.asset_id).join(Document).where(Document.deleted_at.is_(None))
    written = set(db.session.scalars(query))
    return [
        asset
        for asset in assets
        if asset.id not in written
        and not _retired(asset)
        and (running[asset.id] or asset.spec.family == "hardware")
    ][:UNWRITTEN]


def _retired(asset: Asset) -> bool:
    return asset.details.get("status") == "Retired"
