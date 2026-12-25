"""A stand-in for Tiles: its API as docs/DOCUMENTATION.md there describes it,
over a dictionary. The unit tests call answer() in place of the network; the
browser tests serve it over HTTP."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

TOKEN = "tiles_" + "t" * 32
MAY = ["name", "url", "ip", "description", "icon"]
API = "/api/connect/v1"
# A page of a service, as both apps have it.
PAGE = "http://10.0.0.9:80"


def service(ident: str, name: str, url="", ip=None, **more) -> dict:
    fields = {
        "name": name,
        "url": url,
        "ip": ip,
        "description": "",
        "icon": "",
        "mac": None,
        "container": None,
    }
    fields |= {key: more.pop(key) for key in list(more) if key in fields}
    return {
        "id": ident,
        "group": "Apps",
        "fields": fields,
        "may": MAY,
        "found": None,
        "machine": None,
        **more,
    }


def container(ident: str, name: str, machine: str, port: int, **more) -> dict:
    slug = name.lower()
    found = {"source": "container", "name": name, "container": slug, "image": f"{slug}:latest", "stack": slug}
    at = {"name": "docker-vm", "address": machine, "ip": machine}
    said = {"url": f"http://{machine}:{port}", "ip": machine, "container": slug, **more}
    return service(ident, name, found=found, machine=at, **said)


class FakeTiles:
    def __init__(self, *services: dict):
        self.services = {each["id"]: each for each in services}
        self.may_change, self.down, self.token = True, False, TOKEN
        self.asked: list[tuple[str, str]] = []
        self.met = ""

    def set(self, ident: str, **fields) -> None:
        self.services[ident]["fields"] |= fields

    def answer(self, method: str, path: str, headers: dict, body: dict) -> tuple[int, dict, str]:
        self.asked.append((method, path))
        if self.down:
            return 503, {"error": "Tiles can't read its services.yaml right now."}, ""
        if headers.get("Authorization") != f"Bearer {self.token}":
            return 401, {"error": "This connection link isn't in use any more."}, ""
        path = path.removeprefix(API)
        if path == "/hello":
            self.met = body["url"]
            return 200, {"app": "tiles", "version": "3.0.0", "may_change": self.may_change}, ""
        if path == "/services":
            found = {"services": list(self.services.values()), "may_change": self.may_change}
            etag = str(hash(json.dumps(found)))
            return (304, {}, etag) if headers.get("If-None-Match") == etag else (200, found, etag)
        return self._one(method, path.rpartition("/")[2], body)

    def _one(self, method: str, ident: str, body: dict) -> tuple[int, dict, str]:
        found = self.services.get(ident)
        if not self.may_change:
            return 403, {"error": "Tiles doesn't let Punchdown change it."}, ""
        if found is None:
            return 404, {"error": "That service is no longer in Tiles."}, ""
        if method == "DELETE":
            del self.services[ident]
            return 200, {"ok": True}, ""
        fields, changes = found["fields"], body["changes"]
        if any((fields[name] or "") != (body["was"][name] or "") for name in changes):
            return 409, {"error": "This was changed in Tiles in the meantime."}, ""
        if changes.get("name") == "refuse me":
            return 400, {"error": "No."}, ""
        if "ip" in changes and fields["ip"]:
            fields["url"] = fields["url"].replace(fields["ip"], changes["ip"])
        fields |= changes
        return 200, found, ""


class Served:
    """The same on a port, for the browser tests."""

    def __init__(self, tiles: FakeTiles):
        class Handler(BaseHTTPRequestHandler):
            def _any(self):
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size) or "{}")
                status, answer, etag = tiles.answer(self.command, self.path, dict(self.headers), body)
                sent = b"" if status == 304 else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(sent)))
                self.send_header("ETag", etag)
                self.end_headers()
                self.wfile.write(sent)

            do_GET = do_POST = do_DELETE = _any

            def log_message(self, *_args):
                """Not among the tests' output."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.link = f"{self.url}/#{TOKEN}"

    def __enter__(self) -> "Served":
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


def edit(client, post, ident, **changes):
    """Save the panel's form with some of it changed."""
    from punchdown.api.library import _asset_form
    from punchdown.library import Asset
    from punchdown.models import db

    with client.application.app_context():
        asset = db.session.get(Asset, ident)
        form = _asset_form(asset, asset.spec, {})
        form["interfaces"] = asset.interfaces
    assert post(f"/assets/{ident}", form | changes).status_code == 200
