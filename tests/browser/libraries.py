"""Iconify and Dashboard Icons, as far as the tests need them: a few icons,
answered here, so that no test depends on the network."""

import json
from urllib.parse import parse_qs, urlsplit

from requests.models import Response

HOSTS = ("api.iconify.design", "cdn.jsdelivr.net")
BAR = '<path fill="currentColor" d="M3 4h18v7H3zM3 13h18v7H3z"/>'
SETS = {
    "mdi": {
        "icons": {"server": {"body": BAR}, "server-off": {"body": f'<g onclick="alert(1)">{BAR}</g>'}},
        "aliases": {"server-turned": {"parent": "server", "rotate": 1, "hFlip": True}},
        "width": 24,
        "height": 24,
    },
    "fa6-solid": {"icons": {"server": {"body": BAR, "vFlip": True}}, "width": 24, "height": 24},
    "noto": {"icons": {"server": {"body": '<path fill="#e33" d="M0 0h16v16H0z"/>'}}},
}
LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {} {}"><path fill="{}" d="M0 0h90v90H0z"/></svg>'
LOGOS = {
    "cisco.svg": LOGO.format(90, 50, "#049fd9"),
    "jellyfin.svg": LOGO.format(90, 90, "#a950c4"),
    "jellyfin-light.svg": LOGO.format(90, 90, "#fff"),
    "proxmox.svg": LOGO.format(30, 90, "#e57000"),
    "server-rack.svg": LOGO.format(90, 90, "#111"),
}
LISTED = [*LOGOS, "gone.svg", "server-gone.svg"]  # in the list, and nowhere else


def _found(path: str, query: dict[str, list[str]]):
    """What is at an address: something for JSON, text, or None."""
    if path == "/search":
        prefix = query.get("prefix", list(SETS))
        names = {name: [*of["icons"], *of.get("aliases", {})] for name, of in SETS.items() if name in prefix}
        return {"icons": [f"{of}:{name}" for of in names for name in names[of] if query["query"][0] in name]}
    if path.endswith("/tree.json"):
        return {"png": [], "svg": LISTED}
    if path.endswith(".svg"):
        return LOGOS.get(path.rpartition("/")[2])
    wanted = SETS.get(path.strip("/").removesuffix(".json"))
    return wanted and {"prefix": path[1:-5], **wanted}


def respond(request) -> Response | None:
    """The answer to a request, or None for one to somewhere else."""
    url = urlsplit(request.url)
    if url.hostname not in HOSTS:
        return None
    found = _found(url.path, parse_qs(url.query))
    response = Response()
    response.status_code = 404 if found is None else 200
    response.url, response.request = request.url, request
    response._content = (found if isinstance(found, str) else json.dumps(found)).encode()
    return response
