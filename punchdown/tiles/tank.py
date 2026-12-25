"""What waits for someone: showing it, and doing what they decide."""

from flask_login import current_user

from .. import saving
from ..library import Asset
from ..models import db, utcnow
from ..validation import Refused, refuse
from . import bring, fields, sync
from .client import Client
from .compare import BOTH, HERE, THERE, Pair, Waiting
from .models import APPLIED, KEPT, WAITING, TilesItem, TilesLink

DECIDED = "That was decided already."
GONE = "It isn't in Tiles any more."


def waiting() -> int:
    return TilesItem.waiting().count()


def latest(count: int = 20) -> list[TilesItem]:
    done = TilesItem.query.filter(TilesItem.status == APPLIED, TilesItem.kind == "change")
    return done.order_by(TilesItem.done_at.desc(), TilesItem.id.desc()).limit(count).all()


def decide(item_id: int, do: str, data: dict) -> None:
    """Do one thing a person chose of what an item offers."""
    with sync.LOCK:
        item = db.session.get(TilesItem, item_id)
        if item is None or item.status != WAITING:
            refuse(DECIDED, 409)
        choices = CHOICES[item.kind]
        if do not in choices:
            refuse("Choose what to do from the list.")
        tiles = Client.saved()
        choices[do](item, tiles, tiles.services(), data)
        item.done_at, item.who = utcnow(), current_user.display_name[:120]
        item.status = KEPT if do in ("keep", "leave", "unlink") else APPLIED
        db.session.commit()


def everything() -> tuple[int, str]:
    """Apply every change that has one side to it: how many went, and why the
    first that didn't was refused."""
    rows = TilesItem.waiting().filter(TilesItem.kind == "change", TilesItem.side != BOTH)
    done, problem = 0, ""
    for item_id, side in [(item.id, item.side) for item in rows.order_by(TilesItem.id)]:
        try:
            decide(item_id, "theirs" if side == THERE else "ours", {})
            done += 1
        except Refused as refused:
            db.session.rollback()
            problem = problem or refused.message
    return done, problem


# ———— A change ————


def _pair(item: TilesItem, tiles: Client, services: dict) -> Pair:
    link = TilesLink.matched().filter_by(service_id=item.service_id).first() or refuse(DECIDED, 409)
    service = services.get(item.service_id) or refuse(GONE, 409)
    return Pair(tiles, link, service, Waiting())


def _settled(item: TilesItem, pair: Pair, side: str, was: tuple, now: str) -> None:
    """The item stays as what was done; the pair starts from here."""
    pair.waiting.items.pop((item.service_id, item.kind, item.field), None)
    pair.agree(item.field)
    pair.follow()
    pair.finish()
    item.side = side
    item.theirs, item.ours = {THERE: (now, was[1]), HERE: (was[0], now), BOTH: (now, now)}[side]


def _was(item: TilesItem, pair: Pair) -> tuple[str, str]:
    return pair.theirs[item.field] or "", pair.ours(item.field) or ""


def _use_theirs(item, tiles, services, _data) -> None:
    pair = _pair(item, tiles, services)
    was = _was(item, pair)
    pair.take(item.field, was[0])
    _settled(item, pair, THERE, was, was[0])


def _use_ours(item, tiles, services, _data) -> None:
    pair = _pair(item, tiles, services)
    was = _was(item, pair)
    pair.send(item.field, was[1])
    _settled(item, pair, HERE, was, was[1])


def _use_another(item, tiles, services, data) -> None:
    """Neither: what the person typed goes to both, where Tiles takes it."""
    pair, value = _pair(item, tiles, services), " ".join(str(data.get("value") or "").split())
    was = _was(item, pair)
    pair.take(item.field, value)
    written = pair.ours(item.field) or ""
    if pair.sendable(item.field, written) and not fields.same(item.field, written, was[0]):
        pair.send(item.field, written)
    _settled(item, pair, BOTH, was, written)


def _stay_apart(item, tiles, services, _data) -> None:
    pair = _pair(item, tiles, services)
    pair.waiting.items.pop((item.service_id, item.kind, item.field), None)
    pair.agree(item.field)


# ———— A service that is new or gone, a record in the trash ————


def _service(item: TilesItem, services: dict) -> dict:
    if TilesLink.query.filter_by(service_id=item.service_id).first():
        refuse(DECIDED, 409)
    return services.get(item.service_id) or refuse(GONE, 409)


def _add(item, _tiles, services, data) -> None:
    item.asset_id = bring.one(_service(item, services), kind=str(data.get("kind") or "")).id


def _match(item, _tiles, services, data) -> None:
    item.asset_id = bring.one(_service(item, services), asset_id=data.get("asset_id")).id


def _leave_out(item, _tiles, services, _data) -> None:
    _service(item, services)
    db.session.add(TilesLink(service_id=item.service_id, name=item.name))


def _link(item: TilesItem) -> TilesLink:
    return TilesLink.query.filter_by(service_id=item.service_id).first() or refuse(DECIDED, 409)


def _unlink(item, _tiles, _services, _data) -> None:
    db.session.delete(_link(item))


def _trash(item, _tiles, _services, _data) -> None:
    link = _link(item)
    asset = link.asset
    db.session.delete(link)
    if isinstance(asset, Asset) and asset.deleted_at is None:
        saving.trash(asset)


def _remove(item, tiles, services, _data) -> None:
    link = _link(item)
    if item.service_id in services:
        tiles.remove(item.service_id)
    db.session.delete(link)


def _leave_there(item, _tiles, _services, _data) -> None:
    _link(item).asset_id = None


CHOICES = {
    "change": {"theirs": _use_theirs, "ours": _use_ours, "value": _use_another, "keep": _stay_apart},
    "new": {"add": _add, "match": _match, "leave": _leave_out},
    "gone": {"unlink": _unlink, "trash": _trash},
    "trashed": {"remove": _remove, "leave": _leave_there},
}
