"""Which asset here a service of Tiles likely is, and why. Everything that
says two are one, or that they aren't, counts: the same MAC address settles
it, while one IP address can have a dozen services behind it. Whatever comes
out is only suggested: a person looks at every match."""

from collections import Counter
from collections.abc import Iterable
from difflib import SequenceMatcher
from typing import NamedTuple

from ..library import Asset
from ..models import db
from . import marks
from .marks import Marks
from .models import TilesLink

SURE, LIKELY = 80, 50
CLOSE = 12  # two candidates nearer than this could each be it
ALIKE = 5  # how many are offered first


class Match(NamedTuple):
    asset_id: int
    score: int
    why: list[str]

    @property
    def sure(self) -> bool:
        return self.score >= SURE


Scores = dict[str, list[Match]]  # by the id of a service


def _network(service: Marks, asset: Marks, crowd: Counter) -> Iterable[tuple[int, str]]:
    if service.macs & asset.macs:
        yield 100, "Same MAC address"
    if service.page and service.page == asset.page:
        yield 90, "Same address"
    elif service.port and service.port == asset.port and service.near & asset.near:
        yield 80, "Same server and port"
    # What has the address of a container is the machine it runs on.
    if (shared := service.ips & asset.ips) and service.device is not False:
        alone = crowd[next(iter(shared))] == 1 or service.device
        yield (75 if alone else 20), "Same IP address"
    if service.hosts & asset.hosts:
        yield 50, "Same hostname"


def _names(service: Marks, asset: Marks) -> Iterable[tuple[int, str]]:
    if service.container and service.container.lower() == asset.container.lower():
        yield 60, "Same container name"
    elif service.container and marks.hostname.of(service.container) == asset.bare:
        yield 30, "Named like its container"
    if service.name == asset.name:
        yield 60, "Same name"
    elif service.bare == asset.bare:
        yield 50, "Same name"
    elif _alike(service.bare, asset.bare):
        yield 30, "Similar name"


def _alike(one: str, other: str) -> bool:
    few, many = sorted((set(one.split("-")), set(other.split("-"))), key=len)
    if few and few <= many and max(map(len, few)) > 3:
        return True
    return min(len(one), len(other)) > 4 and SequenceMatcher(None, one, other).ratio() > 0.86


def _against(service: Marks, asset: Marks) -> int:
    """What says they are two: one app on two servers has one name twice."""
    lost = 0
    if service.device is not None and service.device != asset.device:
        lost += 35
    if service.near and asset.near and not service.near & (asset.near | asset.ips):
        lost += 45
    if service.macs and asset.macs and not service.macs & asset.macs:
        lost += 60
    if service.container and asset.container and service.container.lower() != asset.container.lower():
        lost += 40
    if service.device is None and asset.device and service.page and service.port not in ("", "80", "443"):
        lost += 10
    return lost


def compare(service: Marks, asset: Marks, crowd: Counter) -> tuple[int, list[str]]:
    found = [*_network(service, asset, crowd), *_names(service, asset)]
    if not found:
        return 0, []
    if service.near & asset.near or (service.host_word and service.host_word == asset.host_word):
        found.append((15, "Same server"))
    found.sort(key=lambda each: -each[0])
    score = sum(points for points, _why in found) - _against(service, asset)
    if service.name == asset.name and crowd[service.name] == 2:
        score = max(score, LIKELY)  # the only two of that name, wherever they are
    return max(0, min(score, 200)), list(dict.fromkeys(why for _points, why in found))


def free() -> list[Asset]:
    """What a service can still be matched with: each is one service at most."""
    taken = {link.asset_id for link in TilesLink.matched()}
    return [asset for asset in Asset.live().order_by(db.func.lower(Asset.name)) if asset.id not in taken]


def scores(services: list[dict], assets: list[Asset]) -> Scores:
    """For each service every asset anything speaks for, the likeliest first."""
    told = {service["id"]: marks.of_service(service) for service in services}
    here = {asset.id: marks.of_asset(asset) for asset in assets}
    crowd = Counter(ip for each in told.values() for ip in each.ips)
    crowd.update(each.name for side in (told, here) for each in side.values())
    found = {}
    for ident, service in told.items():
        each = (Match(asset_id, *compare(service, asset, crowd)) for asset_id, asset in here.items())
        found[ident] = sorted((match for match in each if match.score), key=lambda match: -match.score)
    return found


def suggest(scored: Scores) -> dict[str, Match]:
    """The likeliest asset of each service, each asset once: the best pairs
    are made first."""
    rivals = {ident: [match for match in each if match.score >= LIKELY] for ident, each in scored.items()}
    pairs = [(ident, match) for ident, each in rivals.items() for match in each]
    found, taken = {}, set()
    for ident, match in sorted(pairs, key=lambda pair: -pair[1].score):
        if ident not in found and match.asset_id not in taken:
            taken.add(match.asset_id)
            found[ident] = match
    return {ident: _doubted(match, rivals[ident], found) for ident, match in found.items()}


def alike(scored: list[Match]) -> list[dict]:
    """The few to offer first when someone chooses themselves."""
    return [{"id": match.asset_id, "why": ", ".join(match.why)} for match in scored[:ALIKE]]


def listed(assets: list[Asset]) -> list[dict]:
    """Assets for a list to pick from."""
    return [
        {
            "id": asset.id,
            "name": asset.name,
            "icon": asset.icon,
            "about": " · ".join(filter(None, (asset.spec.label, asset.address or asset.details.get("url")))),
        }
        for asset in assets
    ]


def _doubted(match: Match, rivals: list[Match], found: dict[str, Match]) -> Match:
    """Not sure any more when something nobody took fits nearly as well."""
    taken = {each.asset_id for each in found.values()}
    near = [r for r in rivals if r.asset_id not in taken and r.score > match.score - CLOSE]
    return match._replace(score=SURE - 1) if near and match.sure else match
