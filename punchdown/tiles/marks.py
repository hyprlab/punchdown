"""What a service of Tiles, or an asset here, can be told by: its names, and
where it is on the network."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from .. import hostname
from ..library import Asset
from . import fields

WHERE = re.compile(r"\s*(?:\((?P<in>[^)]*)\)|\s(?:on|at)\s+(?P<on>.+)|@\s*(?P<at>.+))\s*$", re.I)
PORTS = {"http": 80, "https": 443}


@dataclass(frozen=True)
class Marks:
    name: str  # as slugs: "Plex on TrueNAS" is plex-on-truenas,
    bare: str  # and plex without where it is
    host_word: str = ""  # which is truenas
    container: str = ""
    page: tuple = ()  # (host, port) of its page
    port: str = ""
    ips: frozenset = frozenset()
    macs: frozenset = frozenset()
    hosts: frozenset = frozenset()  # names on the network, whole and to the first dot
    near: frozenset = frozenset()  # the addresses and names of what it runs on
    device: bool | None = None  # hardware rather than a program, where that is known


def _split(name: str) -> tuple[str, str]:
    found = WHERE.search(name)
    if not found or not name[: found.start()].strip():
        return hostname.of(name), ""
    return hostname.of(name[: found.start()]), hostname.of(found["in"] or found["on"] or found["at"] or "")


def _page(url: str | None) -> tuple:
    try:
        parts = urlsplit(url or "")
        return (parts.hostname.lower(), parts.port or PORTS.get(parts.scheme, 0)) if parts.hostname else ()
    except ValueError:
        return ()


def _called(*names) -> frozenset:
    """Network names, each also without its domain. Not addresses in numbers."""
    whole = {str(name).lower().strip(".") for name in names if name and not fields.numbered(name)}
    return frozenset(whole | {name.partition(".")[0] for name in whole})


def of_service(service: dict) -> Marks:
    said, found, machine = fields.theirs(service), service.get("found") or {}, service.get("machine") or {}
    page = _page(said["url"])
    bare, host_word = _split(said["name"] or "")
    host = page[0] if page else ""
    near = {machine.get("ip"), fields.numbered(machine.get("address"))}
    if found.get("source") != "device":
        near |= {said["ip"], fields.numbered(host)}
    return Marks(
        name=hostname.of(said["name"] or ""),
        bare=bare,
        host_word=host_word or hostname.of(machine.get("name") or ""),
        container=said["container"] or "",
        page=page,
        port=str(page[1]) if page else "",
        ips=frozenset(filter(None, (said["ip"], fields.numbered(found.get("ip"))))),
        macs=frozenset(filter(None, (said["mac"],))),
        hosts=_called(host, *(found.get("hosts") or [])),
        near=frozenset(filter(None, near)),
        device={"device": True, "container": False}.get(found.get("source")),
    )


def of_asset(asset: Asset) -> Marks:
    bare, host_word = _split(asset.name)
    page, host = _page(asset.details.get("url")), asset.live_host
    ips = frozenset(filter(None, (fields.numbered(row.get("ip")) for row in asset.interfaces)))
    near = {fields.numbered(row.get("ip")) for row in host.interfaces} if host else set()
    port = re.match(r"\d+", str(asset.details.get("port") or ""))
    return Marks(
        name=hostname.of(asset.name),
        bare=bare,
        host_word=hostname.of(host.name) if host else host_word,
        container=fields.container_of(asset),
        page=page,
        port=port[0] if port else str(page[1]) if page else "",
        ips=ips,
        macs=frozenset(filter(None, (fields.mac_of(row.get("mac")) for row in asset.interfaces))),
        hosts=_called(asset.details.get("hostname"), page[0] if page else ""),
        near=frozenset(filter(None, near)),
        device=asset.spec.family == "hardware",
    )
