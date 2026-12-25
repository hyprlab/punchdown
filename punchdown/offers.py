"""What the forms offer to pick, so little has to be typed: values popular in
homelabs, those the library already has, records that can be named, and what
follows from the rest of the form (derive.js). A person can always add their
own. Each Offer is one popover (choices.js)."""

import re
from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

from . import drives, tagging
from .catalog import FAMILIES, KINDS, Field, Kind, makes
from .catalog.choices import DRIVE_TYPES, DRIVES, INTERFACES, OTHER, PURPOSES, SIGN_INS
from .catalog.popular import RECORDS, WEB_PORTS, texts
from .library import Asset, Credential
from .models import db

MOST_USED = 12
# What is likely the same on any kind of thing. The rest, such as a model, is
# offered only to its own kind.
SHARED = {"backup", "bought_from", "cpu", "dns", "gpu", "os", "schedule", "used_by", "vendor"}
# Made in the browser from the name, the addresses and other fields.
DERIVED = {"compose", "config", "data", "dhcp", "gateway", "path", "ssh", "subnet", "url"}
DOMAINS = ("home.arpa", "lan", "local")


class Option(NamedTuple):
    value: str | int
    label: str
    hint: str = ""
    icon: str = ""
    maker: str = ""  # of a model


class Group(NamedTuple):
    heading: str
    options: list[Option]
    column: bool = False  # beside the next one, not over it


class Offer(NamedTuple):
    name: str
    label: str
    groups: list[Group]
    single: bool = True
    derive: str = ""
    adds: bool = True  # whether something not listed can be added
    kind: str = ""
    known: int = 0  # how many more the server finds as one types (makes.py)


class Library:
    """What every record has, read once for all the fields of a form."""

    def __init__(self, but: int | None = None):
        rows = Asset.live().order_by(db.func.lower(Asset.name))
        self.assets = [asset for asset in rows if asset.id != but]

    def used(self, field: Field, kind: Kind) -> list[str]:
        found = [
            asset.details.get(field.key, "")
            for asset in self.assets
            if field.key in SHARED or asset.kind == kind.key
        ]
        return most_used(found, several=field.type == "choices")

    def named(self, kinds: tuple[str, ...]) -> list[Option]:
        return [
            Option(asset.name, asset.name, icon=asset.icon)
            for asset in self.assets
            if (asset.kind in kinds if kinds else asset.spec.family == "hardware")
        ]

    def domains(self) -> list[str]:
        names = [str(asset.details.get("hostname", "")).partition(".")[2] for asset in self.assets]
        return list(dict.fromkeys([*most_used(names)[:3], *DOMAINS]))[:4]


def most_used(values: Iterable[str], several: bool = False) -> list[str]:
    if several:
        values = [part for value in values for part in value.replace("\n", ",").split(",")]
    counted = Counter(value.strip() for value in values if value.strip())
    return [value for value, _count in counted.most_common(MOST_USED)]


def _groups(*groups: tuple[str, Iterable]) -> list[Group]:
    """The groups with something in them, and nothing in two of them."""
    seen: set[str] = set()
    made = []
    for heading, items in groups:
        options = [item if isinstance(item, Option) else Option(item, item) for item in items]
        fresh = [item for item in options if item.label.lower() not in seen]
        seen.update(item.label.lower() for item in fresh)
        if fresh:
            made.append(Group(heading, fresh))
    return made


# ———— The hardware and software form ————


def for_asset(kind: Kind, library: Library) -> dict[str, Offer]:
    offers = [_field(field, kind, library) for field in kind.fields]
    offers += _rows(library)
    offers.append(tags())
    if kind.hosted:
        offers.append(records("host_id", "Runs on", library, single=True))
    return {offer.name: offer for offer in offers if offer}


def _field(field: Field, kind: Kind, library: Library) -> Offer | None:
    derive = field.key if field.key in DERIVED else ""
    if field.type == "map":
        there = ("In your library", library.named(RECORDS["map"]))
        return Offer(field.key, field.label, _groups(there, ("Popular", texts(kind.key, "map"))))
    if field.type not in ("text", "number", "choices") and not (derive and field.type == "url"):
        return None
    if field.own:
        return None
    popular = field.options or texts(kind.key, field.key)
    if field.key == "purpose":
        popular = tuple(PURPOSES.get(kind.key, OTHER).split(", "))
    groups = _groups(
        ("In your library", library.named(RECORDS[field.key]) if field.key in RECORDS else []),
        ("Used before", [] if derive else library.used(field, kind)),
        ("Popular", popular),
    )
    known = makes.count(kind.key, field.key)
    if not (groups or derive or known):
        return None  # nothing to pick yet: typed the first time
    if known and field.key == "model":
        groups = [Group(group.heading, [_made(option, kind) for option in group.options]) for group in groups]
    single = field.type != "choices"
    return Offer(field.key, field.label, _in_order(groups, field), single, derive, kind=kind.key, known=known)


def _made(option: Option, kind: Kind) -> Option:
    return option._replace(maker=makes.maker_of(kind.key, option.label))


def found(kind: Kind, key: str, query: str, maker: str) -> dict:
    """What the lists of makes and models have for what is typed."""
    models, more = makes.search(kind.key, key, query, maker)
    return {"options": [_found(model, key, maker)._asdict() for model in models], "more": more}


def _found(model: makes.Model, key: str, maker: str) -> Option:
    if key != "model":  # the maker alone, or both in one
        return Option(model.whole, model.whole, model.hint)
    of = "" if model.maker == maker else model.maker
    return Option(model.name, model.name, ": ".join(filter(None, (of, model.hint))), maker=model.maker)


def _in_order(groups: list[Group], field: Field) -> list[Group]:
    """Numbers read best as one list, from low to high."""
    if field.type != "number":
        return groups
    found = [option for group in groups for option in group.options]
    return [Group("Popular", sorted(found, key=_size))]


def _size(option: Option) -> float:
    found = re.match(r"\d+(\.\d+)?", str(option.value))  # an import can bring words
    return float(found[0]) if found else float("inf")


def _rows(library: Library) -> list[Offer]:
    """The dropdowns in the rows: addresses, sign-ins, drives and the
    person's own fields. Usernames are encrypted, so none is offered from
    another record."""
    assets = library.assets
    names = most_used((row.get("name", "") for a in assets for row in a.interfaces or []), several=True)
    logins = most_used(db.session.scalars(db.select(Credential.label)), several=True)
    lines = "\n".join(str(a.details.get(key) or "") for a in assets for key in ("storage", "drives"))
    uses = most_used((row["use"] for row in drives.parse(lines)), several=True)
    extras = most_used(row["label"] for a in assets for row in a.extras or [])
    return [
        Offer("interface", "Interface", _columns(INTERFACES, names), single=False),
        Offer("sign-in", "Used for", _columns(SIGN_INS, logins), single=False),
        Offer("username", "Username", _groups(("Popular", texts("", "username")))),
        Offer("drive", "Type", _groups(("Type", DRIVE_TYPES))),
        Offer("drive-use", "Used for", _columns(DRIVES, uses), single=False),
        Offer("size", "Size", _groups(("Size", texts("", "size")))),
        Offer("extra", "Field name", _groups(("Used before", extras), ("Popular", texts("", "extra")))),
    ]


def _columns(groups, used: list[str]) -> list[Group]:
    """Two short lists side by side, and what was used before under them."""
    made = [
        Group(heading, [Option(name, name, hint) for name, hint in items], True) for heading, items in groups
    ]
    known = {option.label.lower() for group in made for option in group.options}
    return made + _groups(("Used before", [name for name in used if name.lower() not in known]))


def web_port(kind: Kind) -> str:
    return WEB_PORTS.get(kind.key, "")


# ———— Chosen as chips ————


def tags() -> Offer:
    return Offer("tags", "Tags", _groups(("All tags", sorted(tagging.counts()))), single=False)


def records(name: str, label: str, library: Library, single: bool = False) -> Offer:
    """Every piece of hardware and software, to choose from by its id."""
    found: dict[str, list[Option]] = {family: [] for family in FAMILIES}
    for asset in library.assets:
        found[KINDS[asset.kind].family].append(Option(asset.id, asset.name, icon=asset.icon))
    groups = [Group(FAMILIES[family], options) for family, options in found.items() if options]
    return Offer(name, label, groups, single, adds=False)


def for_document() -> dict[str, Offer]:
    offers = (tags(), records("assets", "Connected to", Library()))
    return {offer.name: offer for offer in offers}
