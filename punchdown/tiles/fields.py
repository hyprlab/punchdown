"""The parts of a service that a record here has too, each read off either
side in the words of this app. None is what a side doesn't keep or can't say:
that is never compared."""

import ipaddress
import re

import requests

from .. import artwork, asset_form
from ..catalog import Field
from ..icon_library import RateLimited
from ..library import Asset
from ..validation import Refused, clean_text, refuse
from . import icon_names

# In the order they are compared: a new address in Tiles changes the page's too.
LABELS = {
    "ip": "IP address",
    "url": "Address",
    "name": "Name",
    "description": "What it is for",
    "icon": "Icon",
    "mac": "MAC address",
    "container": "Container",
}
CONTAINER = LABELS["container"]


def numbered(text) -> str:
    """The address in numbers in "10.0.1.5/24", or ""."""
    try:
        return str(ipaddress.ip_interface(str(text or "").strip()).ip)
    except ValueError:
        return ""


def mac_of(text) -> str:
    digits = re.sub(r"[^0-9a-f]", "", str(text or "").lower())
    return ":".join(digits[at : at + 2] for at in range(0, 12, 2)) if len(digits) == 12 else ""


def same(name: str, one: str, other: str) -> bool:
    if name == "url":
        one, other = one.rstrip("/"), other.rstrip("/")
    return one == other


# ———— Tiles ————


def theirs(service: dict) -> dict[str, str | None]:
    said = service["fields"]
    url = said.get("url")
    return {
        "ip": numbered(said.get("ip")) or None,
        "url": None if url is None else str(url).strip(),
        "name": str(said.get("name") or "").strip()[:200] or None,
        "description": " ".join(str(said.get("description") or "").split()),
        "icon": icon_names.from_tiles(str(said.get("icon") or "")),
        "mac": mac_of(said.get("mac")) or None,
        "container": str(said.get("container") or "").strip() or None,
    }


def for_tiles(name: str, value: str) -> str:
    return icon_names.to_tiles(value) if name == "icon" else value


# ———— Here ————


def _field(asset: Asset, key: str) -> Field | None:
    return next((field for field in asset.spec.fields if field.key == key), None)


def spot(asset: Asset, link) -> int | None:
    """Which of the asset's addresses is the service's: the one that has the
    address both had, or where that one was. -1: it has none, so one can be
    added. None: nobody can tell, or it was taken out."""
    if not asset.spec.network:
        return None
    rows, known = asset.interfaces, (link.base.get("ip") or [None, None])[1]
    if known:
        at = next((n for n, row in enumerate(rows) if numbered(row.get("ip")) == known), None)
        if at is not None:
            return at
    if link.spot:
        at, count = link.spot
        return at if at < len(rows) and len(rows) >= count else None
    if not rows:
        return -1
    return 0 if len(rows) == 1 else None


def _row(asset: Asset, at: int | None) -> tuple[str | None, str | None]:
    """An address and its MAC."""
    if at is None:
        return None, None
    row = asset.interfaces[at] if at >= 0 else {}
    written = row.get("ip") or ""
    # "DHCP" is an answer, and not one Tiles could use.
    return (numbered(written) or None if written else ""), mac_of(row.get("mac"))


def _icon(asset: Asset) -> str | None:
    if asset.artwork is None:
        return ""
    source = asset.artwork.source
    return source if icon_names.to_tiles(source) else None


def container_of(asset: Asset) -> str:
    return next((row["value"] for row in asset.extras if row["label"].lower() == CONTAINER.lower()), "")


def ours(asset: Asset, link) -> dict[str, str | None]:
    ip, mac = _row(asset, spot(asset, link))
    return {
        "ip": ip,
        "url": asset.details.get("url", "") if _field(asset, "url") else None,
        "name": asset.name,
        "description": asset.details.get("purpose", ""),
        "icon": _icon(asset),
        "mac": mac,
        "container": container_of(asset) if asset.spec.hosted else None,
    }


# ———— Writing one here ————


def _set_row(asset: Asset, link, **changes) -> None:
    rows, at = [dict(row) for row in asset.interfaces], spot(asset, link)
    if at is None:
        refuse("It has no address of its own here to change.")
    if at < 0:
        rows.append({"name": "", "ip": "", "mac": ""})
        at = len(rows) - 1
    rows[at] |= changes
    asset.interfaces = asset_form.interfaces(rows)
    link.spot = [at, len(asset.interfaces)]


def _set_ip(asset: Asset, link, value: str) -> None:
    new = numbered(value) or refuse(f"{value or 'Nothing'} isn't an IP address.")
    at = spot(asset, link)
    before = asset.interfaces[at]["ip"] if at is not None and at >= 0 else ""
    _set_row(asset, link, ip=new + (before[before.index("/") :] if "/" in before else ""))


def _set_detail(asset: Asset, key: str, value: str) -> None:
    field = _field(asset, key) or refuse(f"{asset.spec.label} has no such field to change.")
    details = {**asset.details, key: asset_form.value(field, value)}
    asset.details = {name: text for name, text in details.items() if text}


def _set_name(asset: Asset, _link, value: str) -> None:
    asset.name = clean_text(value, 200, "The name") or refuse("Give it a name.")


def _set_icon(asset: Asset, _link, value: str) -> None:
    if not value:
        asset.artwork = None
        return
    try:
        asset.artwork = artwork.kept(value)
    except (requests.RequestException, RateLimited, Refused):
        # Not the status of Tiles being down (client.py): the rest goes on.
        refuse(f"The icon {value} can't be fetched right now.", 409)


def _set_container(asset: Asset, _link, value: str) -> None:
    rest = [row for row in asset.extras if row["label"].lower() != CONTAINER.lower()]
    asset.extras = asset_form.extras([*rest, {"label": CONTAINER, "value": value}])


WRITE = {
    "ip": _set_ip,
    "url": lambda asset, _link, value: _set_detail(asset, "url", value),
    "name": _set_name,
    "description": lambda asset, _link, value: _set_detail(asset, "purpose", value),
    "icon": _set_icon,
    "mac": lambda asset, link, value: _set_row(asset, link, mac=value),
    "container": _set_container,
}


def write(asset: Asset, link, name: str, value: str) -> None:
    """Put one on an asset. Refused when it can't be."""
    WRITE[name](asset, link, value)
