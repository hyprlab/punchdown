"""What the wizard ends in: services matched with records, and records made of
the rest. It runs inside one transaction the caller commits or rolls back,
which is how it is tried first."""

import secrets
from collections import Counter
from dataclasses import dataclass, field

from .. import artwork, asset_form, numbering, saving, tagging
from ..catalog import KINDS, Kind
from ..library import Asset
from ..models import db
from ..validation import Refused, refuse
from . import fields, kinds, marks
from .models import TilesLink

FILL, THEIRS, OURS = "fill", "theirs", "ours"
NEW, SKIP = "new", "skip"
ORIGIN = "tiles:"


@dataclass
class Plan:
    """What was chosen in the wizard."""

    matches: dict[str, int | str]  # service id: an asset's id, NEW or SKIP
    kinds: dict[str, str]
    differ: str = FILL
    grouped: bool = False  # a tag from the group it is in in Tiles

    @classmethod
    def of(cls, raw) -> "Plan":
        raw = raw if isinstance(raw, dict) else {}
        matches, chosen = raw.get("matches"), raw.get("kinds")
        differ = raw.get("differ")
        return cls(
            matches=matches if isinstance(matches, dict) else {},
            kinds=chosen if isinstance(chosen, dict) else {},
            differ=differ if differ in (FILL, THEIRS, OURS) else FILL,
            grouped=bool(raw.get("grouped")),
        )


@dataclass
class Report:
    batch: str = ""
    made: Counter = field(default_factory=Counter)
    matched: int = 0
    changed: int = 0
    left: int = 0
    rows: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)


def bring(services: dict[str, dict], plan: Plan, save: bool) -> Report:
    return _Bringing(services, plan, save).run()


def one(service: dict, kind: str = "", asset_id=None) -> Asset:
    """A single service: matched with an asset, or a record of its own."""
    ident = service["id"]
    plan = Plan(matches={ident: NEW if kind else asset_id}, kinds={ident: kind})
    work = _Bringing({ident: service}, plan, save=True)
    work.run()
    return work.links[0].asset


def undo(batch: str) -> int:
    """Move what was added to the trash. Its services are left out from then
    on, until the wizard is run again."""
    records = Asset.live().filter_by(origin=f"{ORIGIN}{batch}").all()
    if not records:
        refuse("There is nothing left of this to undo.", 404)
    for link in TilesLink.query.filter(TilesLink.asset_id.in_([record.id for record in records])):
        link.asset_id = None
    saving.trash(*records)
    return len(records)


class _Bringing:
    def __init__(self, services: dict[str, dict], plan: Plan, save: bool):
        self.services, self.plan, self.save = services, plan, save
        self.report = Report(batch=secrets.token_hex(8))
        self.known = {link.service_id: link for link in TilesLink.query}
        self.links: list[TilesLink] = []
        self.touched: list[Asset] = []
        self.renamed: dict[Asset, str] = {}
        self.new: list[tuple[Asset, dict]] = []

    def run(self) -> Report:
        chosen = {ident: what for ident, what in self.plan.matches.items() if ident in self.services}
        if self.save:
            icons = (fields.theirs(self.services[ident])["icon"] for ident in chosen)
            artwork.fetch(sorted(set(filter(None, icons))))
        with db.session.no_autoflush:
            for ident, what in chosen.items():
                service = self.services[ident]
                if what == SKIP:
                    self._left(ident, service)
                elif what != NEW:
                    self._matched(service, what)
            # Hardware first, so what runs on it finds it.
            wanted = [ident for ident, what in chosen.items() if what == NEW]
            for ident in sorted(wanted, key=lambda ident: self._kind(ident).hosted):
                self._added(self.services[ident])
        self._finish()
        return self.report

    def _link(self, service: dict, asset: Asset | None) -> TilesLink:
        link = self.known.get(service["id"])
        if link is None:
            link = TilesLink(service_id=service["id"], base={}, spot=[])
            db.session.add(link)
        elif link.asset_id is not None:
            refuse(f"{link.name} is matched already.", 409)
        link.name = str(service["fields"].get("name") or "")[:200]
        link.asset, link.base, link.spot = asset, {}, []
        if asset is not None:
            self.links.append(link)
        return link

    def _left(self, ident: str, service: dict) -> None:
        self.report.left += 1
        if ident not in self.known:
            self._link(service, None)

    # ———— Something here already ————

    def _matched(self, service: dict, asset_id) -> None:
        asset = Asset.live().filter_by(id=asset_id).first() if isinstance(asset_id, int) else None
        if asset is None:
            refuse(f"What {service['fields']['name']} was matched with isn't here any more.", 409)
        if any(link.asset is asset for link in (*self.known.values(), *self.links)):
            refuse(f"{asset.name} is matched with two services. Choose one.", 409)
        link, name_was = self._link(service, asset), asset.name
        filled = [fields.LABELS[name] for name in fields.LABELS if self._joined(name, link, service)]
        self._spot(link)
        self.report.matched += 1
        if filled:
            self.report.changed += 1
            asset.version += 1
            self.touched.append(asset)
        if asset.name != name_was:
            self.renamed[asset] = name_was
        self._row(asset, "changed" if filled else "same", ", ".join(filled))

    def _joined(self, name: str, link: TilesLink, service: dict) -> bool:
        """One field of a match: whether it was written here."""
        theirs, asset = fields.theirs(service)[name], link.asset
        ours = fields.ours(asset, link)[name]
        written, start = False, [theirs, ours]
        if theirs and ours is not None and not fields.same(name, theirs, ours):
            if not ours or self.plan.differ == THEIRS:
                written = self._written(link, name, theirs)
                start[1] = fields.ours(asset, link)[name]
            elif self.plan.differ == OURS:
                start[1] = theirs  # as if it was changed here just now, so it goes to Tiles
        link.base = {**link.base, name: start}
        return written

    def _written(self, link: TilesLink, name: str, value: str) -> bool:
        if name == "icon" and not self.save:
            return True  # nothing is fetched for a try
        try:
            fields.write(link.asset, link, name, value)
        except Refused as refused:
            self.report.notes.append({"name": link.asset.name, "text": refused.message})
            return False
        return True

    def _spot(self, link: TilesLink) -> None:
        at = fields.spot(link.asset, link)
        if at is not None and at >= 0:
            link.spot = [at, len(link.asset.interfaces)]

    # ———— A record of its own ————

    def _kind(self, ident: str) -> Kind:
        return KINDS.get(self.plan.kinds.get(ident) or "") or KINDS[kinds.guess(self.services[ident])]

    def _added(self, service: dict) -> None:
        kind, said = self._kind(service["id"]), fields.theirs(service)
        asset = Asset(kind="", name="", version=1, origin=f"{ORIGIN}{self.report.batch}")
        asset_form.apply(asset, _form(kind, said, service))
        db.session.add(asset)
        link = self._link(service, asset)
        if said["icon"]:
            self._written(link, "icon", said["icon"])
        now = fields.ours(asset, link)
        link.base = {name: [said[name], now[name]] for name in fields.LABELS}
        self._spot(link)
        self.report.made[kind.plural] += 1
        self.new.append((asset, service))
        self._row(asset, "new", " · ".join(filter(None, (kind.label, asset.address or said["url"]))))

    def _runs_on(self) -> None:
        """The hardware or virtual machine at the address of the machine."""
        at = {}
        for asset in Asset.live().order_by(Asset.id):
            if asset.spec.network:
                for row in asset.interfaces:
                    at.setdefault(fields.numbered(row.get("ip")), asset)
        for asset, service in self.new:
            machine = service.get("machine") or {}
            where = (machine.get("ip"), machine.get("address"), service["fields"].get("ip"))
            host = next((at[ip] for ip in map(fields.numbered, where) if ip and ip in at), None)
            if asset.spec.hosted and host is not None and host is not asset:
                asset.host = host

    # ———— The end ————

    def _row(self, asset: Asset, state: str, says: str) -> None:
        self.report.rows.append({"name": asset.name, "says": says, "state": state})

    def _finish(self) -> None:
        db.session.flush()
        self._runs_on()
        numbering.assign(*(asset for asset, _service in self.new))
        for asset, service in self.new:
            tags = [asset.spec.tag, tagging.clean(service["group"]) if self.plan.grouped else ""]
            tagging.tag_asset(asset, sorted({tag for tag in tags if tag}))
        for asset, before in self.renamed.items():
            saving.settle(asset, renamed_from=before)
        rest = [asset for asset in self.touched if asset not in self.renamed]
        saving.settle(*rest, *(asset for asset, _service in self.new))


def _form(kind: Kind, said: dict, service: dict) -> dict:
    """The panel's form, filled in with what Tiles knows."""
    keys, found = {each.key for each in kind.fields}, service.get("found") or {}
    details = {
        "status": "In use",
        "purpose": said["description"],
        "url": said["url"] if asset_form.WEB.fullmatch(said["url"] or "") else "",
        "hostname": marks.of_service(service).bare,
        "install": ("Docker Compose" if found.get("stack") else "Docker")
        * (found.get("source") == "container"),
    }
    row = {"name": "", "ip": said["ip"], "mac": said["mac"]}
    container = said["container"] if kind.hosted else ""
    return {
        "kind": kind.key,
        "name": said["name"],
        "details": {key: value for key, value in details.items() if key in keys and value},
        "extras": [{"label": fields.CONTAINER, "value": container}] if container else [],
        "interfaces": [row] if kind.network and (said["ip"] or said["mac"]) else [],
    }
