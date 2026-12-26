"""One service and the asset it is, field by field against what both had when
they were last compared: that says which side changed, or that both did."""

from .. import saving
from ..models import db, utcnow
from ..validation import Refused
from . import client, fields
from .client import ASK, AUTO, OFF, Client, Moved
from .models import APPLIED, WAITING, TilesItem, TilesLink

THERE, HERE, BOTH = "tiles", "here", "both"
# What one record can have instead of what Settings says for all:
# what is done with a change in Tiles, and with one here.
OWN_WAYS = {
    "": None,
    "both": (AUTO, AUTO),
    "pull": (AUTO, OFF),
    "push": (OFF, AUTO),
    "ask": (ASK, ASK),
    "hand": (OFF, OFF),
}


def ways_of(link: TilesLink, usual: dict[str, str]) -> dict[str, str]:
    own = OWN_WAYS.get(link.way)
    return {THERE: own[0], HERE: own[1]} if own else usual


class Waiting:
    """What waits for someone, read once for a round."""

    def __init__(self):
        self.items = {(item.service_id, item.kind, item.field): item for item in TilesItem.waiting()}

    def hold(self, link: TilesLink, kind: str, name="", side=THERE, theirs="", ours="") -> None:
        """Have it wait, or bring what waits already up to date."""
        key = (link.service_id, kind, name)
        item = self.items.get(key)
        if item is None:
            item = TilesItem(service_id=link.service_id, kind=kind, field=name, status=WAITING, at=utcnow())
            self.items[key] = item
            db.session.add(item)
        item.asset_id, item.name = link.asset_id, link.name
        item.side, item.theirs, item.ours = side, theirs, ours

    def drop(self, service_id: str, kind: str, name="") -> None:
        item = self.items.pop((service_id, kind, name), None)
        if item is not None:
            db.session.delete(item)


class Pair:
    """A link while its two sides are compared and written."""

    def __init__(self, tiles: Client, link: TilesLink, service: dict, waiting: Waiting, who: str = ""):
        self.tiles, self.link, self.service, self.waiting, self.who = tiles, link, service, waiting, who
        self.asset = link.asset
        self.name_was, self.touched = self.asset.name, False
        self.theirs = fields.theirs(service)
        self.followed: set[str] = set()

    def ours(self, name: str) -> str | None:
        return fields.ours(self.asset, self.link)[name]

    # ———— What is done with one field ————

    def agree(self, name: str) -> None:
        """What both have now is what later changes are told from."""
        now = [self.theirs[name], self.ours(name)]
        if self.link.base.get(name) != now:
            self.link.base = {**self.link.base, name: now}
        self.waiting.drop(self.link.service_id, "change", name)

    def take(self, name: str, value: str) -> None:
        """Write it here."""
        fields.write(self.asset, self.link, name, value)
        self.touched = True

    def send(self, name: str, value: str) -> None:
        """Write it in Tiles, where a new IP address moves the page too."""
        before = self.theirs
        self.service = self.tiles.change(self.service, {name: fields.for_tiles(name, value)})
        self.theirs = fields.theirs(self.service)
        self.followed |= {each for each in before if each != name and before[each] != self.theirs[each]}

    def sendable(self, name: str, value: str) -> bool:
        may = self.tiles.may_change and name in self.service["may"]
        return may and fields.for_tiles(name, value) is not None

    def note(self, name: str, side: str, theirs: str, ours: str) -> None:
        """Say what was changed, on the page of what waits."""
        now = utcnow()
        about = {"service_id": self.link.service_id, "asset_id": self.asset.id, "name": self.asset.name[:200]}
        values = {"kind": "change", "side": side, "field": name, "theirs": theirs, "ours": ours}
        db.session.add(TilesItem(**about, **values, status=APPLIED, at=now, done_at=now, who=self.who))

    def finish(self) -> None:
        self.link.name = (self.theirs["name"] or "")[:200]
        at = fields.spot(self.asset, self.link)
        if at is not None and at >= 0:
            self.link.spot = [at, len(self.asset.interfaces)]
        if self.touched:
            self.asset.version += 1
            saving.settle(self.asset, renamed_from=self.name_was if self.name_was != self.asset.name else "")

    # ———— A round ————

    def compare(self, ways: dict[str, str]) -> None:
        # Nothing is written while Tiles is asked, so nobody else has to wait.
        with db.session.no_autoflush:
            for name in fields.LABELS:
                self._field(name, ways)
        self.finish()

    def follow(self) -> None:
        """After a single change was sent: what it did to the rest there."""
        for name in fields.LABELS:
            if name in self.followed:
                self._field(name, {THERE: ASK, HERE: OFF})

    def _field(self, name: str, ways: dict[str, str]) -> None:
        theirs, ours = self.theirs[name], self.ours(name)
        if theirs is None or ours is None:
            return
        # One Tiles hadn't found out before is new there.
        was_there, was_here = self.link.base.get(name) or ("", ours)
        if fields.same(name, theirs, ours) or was_here is None:
            self.agree(name)
            return
        there = not fields.same(name, theirs, was_there or "")
        here = not fields.same(name, ours, was_here)
        if there or here:
            side = BOTH if there and here else THERE if there else HERE
            agreed = fields.same(name, was_there or "", was_here)
            self._changed(name, side, agreed, ways)
        else:  # put back as it was, while that waited
            self.waiting.drop(self.link.service_id, "change", name)

    def _changed(self, name: str, side: str, agreed: bool, ways: dict[str, str]) -> None:
        theirs, ours = self.theirs[name], self.ours(name)
        if side == HERE and not self.sendable(name, ours):
            if self.tiles.may_change:
                self.agree(name)  # Tiles doesn't keep that: nothing to ask
            return
        # What our own change did to the rest of the service there comes along.
        follows = side == THERE and name in self.followed
        way = AUTO if follows else ASK if side == BOTH else ways[side]
        if way == OFF:
            return
        new, old = (theirs, ours) if side == THERE else (ours, theirs)
        # Where the two differed on purpose, a change of one isn't one of the other.
        clear = bool(new) and (agreed or not old)
        if clear and way == AUTO:
            try:
                self.put(name, side, new)
                return
            except Moved:
                return  # it is read again next time
            except Refused as refused:
                if refused.status == client.DOWN:
                    raise
        self.waiting.hold(self.link, "change", name, side, theirs, ours)

    def put(self, name: str, side: str, value: str) -> None:
        """Bring one side to the other's value."""
        theirs, ours = self.theirs[name] or "", self.ours(name) or ""
        (self.take if side == THERE else self.send)(name, value)
        self.agree(name)
        self.note(name, side, theirs, ours)
