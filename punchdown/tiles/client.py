"""Talking to Tiles. The person pastes one link, made in Tiles under Settings >
Punchdown: its address, and after the # a token, which is kept encrypted."""

import re
from urllib.parse import urlsplit

import requests
from flask import current_app

from .. import vault
from ..models import Setting, db, get_setting, set_setting
from ..validation import Refused, refuse

URL, TOKEN = "tiles_url", "tiles_token"
# What happens to a change made there (IN) and here (OUT).
IN, OUT = "tiles_in", "tiles_out"
AUTO, ASK, OFF = "auto", "ask", "off"
WAYS = (AUTO, ASK, OFF)

TIMEOUT = (4, 15)
DOWN = 502  # what a Refused has when Tiles can't be reached, or can't read its file
LINK = re.compile(r"(https?://[^\s#]+?)/*(?:#|\s+)(tiles_[\w-]{20,100})", re.I)
NOT_A_LINK = "That isn't a connection link. Make one in Tiles under Settings > Punchdown."
UNREACHABLE = "Tiles can't be reached at {url}."
# In a container, localhost is the container. The link has it when Tiles was open there.
LOCAL = ("localhost", "127.0.0.1", "::1")
NOT_LOCAL = " Use the server's IP address in the link instead of {host}."
OLD = "This Tiles can't be connected yet. Update it first."


class Moved(Refused):
    """It was changed in Tiles since it was last read."""


def connected() -> bool:
    return bool(get_setting(URL))


def ways() -> dict[str, str]:
    """What is done with changes from each side. Before the wizard is through
    there is no answer yet, and nothing is synced."""
    return {"tiles": get_setting(IN) or "", "here": get_setting(OUT) or ""}


def ready() -> bool:
    return connected() and all(ways().values())


def forget() -> None:
    Setting.query.filter(Setting.key.in_((URL, TOKEN, IN, OUT))).delete()
    db.session.commit()


class Client:
    def __init__(self, url: str, token: str):
        self.url, self.token = url, token
        self.may_change = True

    @classmethod
    def saved(cls) -> "Client":
        url = get_setting(URL) or refuse("Tiles isn't connected.", 409)
        return cls(url, vault.decrypt(get_setting(TOKEN) or ""))

    @classmethod
    def of_link(cls, link: str) -> "Client":
        found = LINK.fullmatch(str(link or "").strip()) or refuse(NOT_A_LINK)
        if not urlsplit(found[1]).hostname:
            refuse(NOT_A_LINK)
        return cls(found[1], found[2])

    def save(self) -> None:
        set_setting(TOKEN, vault.encrypt(self.token))
        set_setting(URL, self.url)

    def _ask(self, method: str, path: str, **more) -> requests.Response:
        headers = {"Authorization": f"Bearer {self.token}", **more.pop("headers", {})}
        address = f"{self.url}/api/connect/v1{path}"
        try:
            # A redirect would hand the token to somewhere else.
            answer = requests.request(
                method, address, headers=headers, timeout=TIMEOUT, allow_redirects=False, **more
            )
        except requests.RequestException:
            host = urlsplit(self.url).hostname
            hint = NOT_LOCAL.format(host=host) if host in LOCAL else ""
            refuse(UNREACHABLE.format(url=self.url) + hint, DOWN)
        if answer.status_code in (200, 304):
            return answer
        told = _json(answer).get("error")
        if answer.status_code == 409:
            raise Moved(told or "This was changed in Tiles.", 409)
        # 401 and 404 are about Tiles here, not about who is signed in to this app.
        refuse(told or OLD, DOWN if answer.status_code >= 500 else 409)

    def hello(self, here: str) -> dict:
        found = _json(self._ask("POST", "/hello", json={"url": here}))
        if found.get("app") != "tiles":
            refuse(OLD, 409)
        return found

    def services(self) -> dict[str, dict]:
        """Every service by its id. Tiles only sends them again when something
        about them changed."""
        kept = current_app.extensions.setdefault("tiles-services", {})
        mine = kept.get("of") == (self.url, self.token)
        headers = {"If-None-Match": kept["etag"]} if mine and kept.get("etag") else {}
        answer = self._ask("GET", "/services", headers=headers)
        if answer.status_code == 200:
            found = _json(answer)
            if not isinstance(found.get("services"), list):
                refuse(OLD, 409)
            kept |= {"of": (self.url, self.token), "etag": answer.headers.get("ETag"), "found": found}
        self.may_change = bool(kept["found"].get("may_change"))
        return {service["id"]: service for service in kept["found"]["services"]}

    def change(self, service: dict, changes: dict) -> dict:
        """The service as it is afterwards. Refused when it isn't any more what
        it is thought to be."""
        was = {name: service["fields"].get(name) for name in changes}
        body = {"changes": changes, "was": was}
        return _json(self._ask("POST", f"/services/{service['id']}", json=body))

    def remove(self, ident: str) -> None:
        self._ask("DELETE", f"/services/{ident}")


def _json(answer: requests.Response) -> dict:
    try:
        found = answer.json()
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}
