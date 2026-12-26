"""The connection of one record: how it differs from its service in Tiles, and
bringing one to the other when someone says so (partials/tiles_sync.html)."""

from flask_login import current_user

from ..library import Asset
from ..models import db
from ..validation import Refused, refuse
from . import client, fields, sync
from .client import Client, Moved
from .compare import OWN_WAYS, THERE, Pair, Waiting
from .models import TilesItem, TilesLink

# How one record can be kept in sync (compare.OWN_WAYS), as it says so.
WAYS = (
    ("", "As in Settings"),
    ("both", "Both ways, by itself"),
    ("ask", "Both ways, ask first"),
    ("pull", "Only from Tiles to here"),
    ("push", "Only from here to Tiles"),
    ("hand", "Only when I say so"),
)
GONE = "It isn't in Tiles any more."


def of(asset: Asset) -> TilesLink | None:
    """What connects it, while Tiles is connected at all."""
    return TilesLink.query.filter_by(asset_id=asset.id).first() if client.ready() else None


def waiting(link: TilesLink) -> int:
    return TilesItem.waiting().filter_by(service_id=link.service_id).count()


def _found(asset_id: int) -> TilesLink:
    link = TilesLink.query.filter_by(asset_id=asset_id).first() if client.ready() else None
    return link or refuse("It isn't connected to Tiles any more.", 409)


def _pair(link: TilesLink) -> Pair | None:
    tiles = Client.saved()
    service = tiles.services().get(link.service_id)
    who = current_user.display_name[:120]
    return Pair(tiles, link, service, Waiting(), who) if service else None


def _differs(pair: Pair) -> list[str]:
    ours = fields.ours(pair.asset, pair.link)
    return [
        name
        for name, theirs in ((name, pair.theirs[name]) for name in fields.LABELS)
        if None not in (theirs, ours[name]) and not fields.same(name, theirs, ours[name])
    ]


def look(asset_id: int) -> dict:
    """What there is to say of it right now."""
    link = _found(asset_id)
    pair = _pair(link)
    differs = [] if pair is None else [(name, pair.theirs[name], pair.ours(name)) for name in _differs(pair)]
    return {
        "name": link.name,
        "gone": pair is None,
        "waiting": waiting(link),
        "differs": [
            {
                "field": name,
                "label": fields.LABELS[name],
                "theirs": theirs,
                "ours": ours,
                "may_push": pair.sendable(name, ours),
            }
            for name, theirs, ours in differs
        ],
    }


def act(asset_id: int, data: dict) -> dict:
    """One of the popover's buttons. Says whether the record was changed."""
    with sync.LOCK:
        link = _found(asset_id)
        do = DO.get(str(data.get("do") or "")) or refuse("Choose what to do from the list.")
        version = link.asset.version
        said = do(link, data) or {}
        db.session.commit()
        asset = db.session.get(Asset, asset_id)
        return {"changed": asset.version != version, **said}


# ———— What the buttons do ————


def _sync(link: TilesLink, _data) -> None:
    sync.one(link)


def _bring(link: TilesLink, side: str, only: str) -> dict:
    """Give one side what the other has: a single field, or every one that
    differs. All at once, nothing is emptied."""
    pair, done, problem = _pair(link) or refuse(GONE, 409), 0, ""
    with db.session.no_autoflush:
        for name in _differs(pair):
            value = pair.theirs[name] if side == THERE else pair.ours(name)
            if only != name if only else not value or side != THERE and not pair.sendable(name, value):
                continue
            try:
                pair.put(name, side, value)
                done += 1
            except Refused as refused:
                if only or isinstance(refused, Moved) or refused.status == client.DOWN:
                    raise
                problem = problem or refused.message
        pair.follow()
    pair.finish()
    return {"count": done, "problem": problem}


def _pull(link: TilesLink, data: dict) -> dict:
    return _bring(link, THERE, str(data.get("field") or ""))


def _push(link: TilesLink, data: dict) -> dict:
    return _bring(link, "here", str(data.get("field") or ""))


def _choose(link: TilesLink, data: dict) -> None:
    """How it is kept in sync, whatever Settings says for the rest."""
    way = data.get("way")
    if way not in OWN_WAYS:
        refuse("Choose from the list.")
    link.way = way
    _forget(link)
    db.session.commit()
    try:
        sync.one(link)
    except Refused:  # it is kept, and the next round goes by it
        db.session.rollback()


def _forget(link: TilesLink) -> None:
    TilesItem.waiting().filter_by(service_id=link.service_id).delete()


def part(link: TilesLink, _data=None) -> dict:
    """The two go their own ways. Nobody is asked about it as a new service."""
    link.asset_id = None
    _forget(link)
    return {"link": link.id}


def join(asset_id: int, link_id) -> None:
    """Take that back."""
    with sync.LOCK:
        link = db.session.get(TilesLink, link_id) if isinstance(link_id, int) else None
        asset = Asset.live().filter_by(id=asset_id).first()
        taken = TilesLink.query.filter_by(asset_id=asset_id).first()
        if link is None or asset is None or taken or link.asset_id is not None:
            refuse("It can't be connected again from here. Match it in Settings > Tiles.", 409)
        link.asset_id = asset_id
        db.session.commit()


DO = {"sync": _sync, "pull": _pull, "push": _push, "way": _choose, "part": part}
