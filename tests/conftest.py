"""Test fixtures.

Every test gets its own temporary data directory and database, so nothing
touches the developer's var/ and the tests run in any order.
"""

import io
import json
import re
from json import dumps

import pytest
import requests

CSRF_RE = re.compile(rb'name="csrf" content="([^"]+)"')


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("WORKER_MINUTES", "0")
    monkeypatch.setenv("SECRET_KEY", "test-key")

    # Config is read from the environment at import; rebuild it from the
    # variables above, for this test only.
    import punchdown
    import punchdown.config

    monkeypatch.setattr(punchdown.config, "Config", punchdown.config.from_environment())

    class TestConfig(punchdown.config.Config):
        TESTING = True

    app = punchdown.create_app(TestConfig)
    yield app
    with app.app_context():
        from punchdown.models import db

        db.engine.dispose()  # close its SQLite connections now, not at exit


def write(post, title="Notes", body="", **extra) -> int:
    """A document, created through the API as the client creates one."""
    resp = post("/docs", {"title": title, "body": body, **extra})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["id"]


def add(post, name="pve1", kind="server", **extra) -> int:
    """Hardware or software, created the same way."""
    resp = post("/assets", {"name": name, "kind": kind, **extra})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["id"]


def token_for(client) -> str:
    """The session's CSRF token, read out of a page the way a browser would."""
    page = client.get("/login", follow_redirects=True)
    return CSRF_RE.search(page.data).group(1).decode()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf(client):
    return token_for(client)


@pytest.fixture()
def post(client, csrf):
    """POST a JSON body with the session's CSRF header, the way api.js does."""

    def send(url, body=None):
        return client.post(url, json=body if body is not None else {}, headers={"X-CSRF": csrf})

    return send


@pytest.fixture()
def admin(client, csrf):
    """A signed-in admin, created through the setup wizard."""
    resp = client.post(
        "/setup",
        json={
            "username": "admin@example.com",
            "password": "password1",
            "name": "Ada",
            "registration_open": True,
        },
        headers={"X-CSRF": csrf},
    )
    assert resp.status_code == 200
    return {"username": "admin@example.com", "password": "password1"}


@pytest.fixture()
def second_user(app, admin):
    """A second account, signed in on its own client. It signed itself up, so
    it reads the library and can't change it."""
    other = app.test_client()
    token = token_for(other)
    resp = other.post(
        "/register",
        data={
            "_csrf": token,
            "username": "other@example.com",
            "password": "password1",
            "confirm": "password1",
        },
    )
    assert resp.status_code == 302
    return other, token


@pytest.fixture()
def send_csv(client, csrf, admin):
    """POST a CSV file and what was chosen about it."""

    def post(text, plan=None, url="/import/csv", name="list.csv", **form):
        data = text if isinstance(text, bytes) else text.encode()
        form |= {"file": (io.BytesIO(data), name), "plan": json.dumps(plan or {})}
        return client.post(url, data=form, headers={"X-CSRF": csrf})

    return post


@pytest.fixture()
def bring_csv(send_csv):
    """The same, to be saved. Returns the report."""

    def make(text, plan=None, **form):
        resp = send_csv(text, plan, save="1", **form)
        assert resp.status_code == 200, resp.get_json()
        return resp.get_json()

    return make


@pytest.fixture()
def tiles(monkeypatch):
    """Tiles, which the app reaches at http://tiles.test."""
    from punchdown.tiles import client

    from .tiles import FakeTiles

    fake = FakeTiles()

    def request(method, address, headers, json=None, **_more):
        assert address.startswith("http://tiles.test/api/"), address
        status, body, etag = fake.answer(method, address.removeprefix("http://tiles.test"), headers, json)
        answer = requests.Response()
        answer.status_code, answer.headers["ETag"] = status, etag
        answer._content = dumps(body).encode()
        return answer

    monkeypatch.setattr(client.requests, "request", request)
    return fake


@pytest.fixture()
def connect(tiles, post, admin):
    """Go through the wizard: services by id, matched with an asset's id or
    "new" or "skip"."""
    from .tiles import TOKEN

    def make(matches=None, ways=("auto", "auto"), **plan):
        assert post("/admin/tiles/connect", {"link": f"http://tiles.test/#{TOKEN}"}).status_code == 200
        body = {
            "plan": {"matches": matches or {}, **plan},
            "ways": dict(zip(("tiles", "here"), ways, strict=True)),
        }
        resp = post("/admin/tiles/bring", {**body, "save": True})
        assert resp.status_code == 200, resp.get_json()
        return resp.get_json()

    return make


@pytest.fixture()
def nas(tiles, post, connect):
    """One server in both, the same in each but for its name."""
    from .tiles import PAGE, service

    said = {"description": "Files", "icon": "", "mac": "aa:bb:cc:dd:ee:ff"}
    tiles.services["n"] = service("n", "NAS", PAGE, "10.0.0.9", **said)
    details = {"url": PAGE, "purpose": "Files", "status": "In use"}
    rows = [{"name": "LAN", "ip": "10.0.0.9/24", "mac": "aa:bb:cc:dd:ee:ff"}]
    ident = add(post, "Vault", "nas", details=details, interfaces=rows)

    def matched(*ways, **plan):
        connect({"n": ident}, ways or ("auto", "auto"), **plan)
        return ident

    return matched


@pytest.fixture()
def go(app):
    """One round of keeping in step with Tiles, and what waits after it."""
    from punchdown.tiles import sync
    from punchdown.tiles.models import TilesItem

    def round_():
        with app.app_context():
            problem = sync.run().problem
            waiting = [(i.kind, i.side, i.field, i.theirs, i.ours) for i in TilesItem.waiting()]
        return problem, waiting

    return round_


@pytest.fixture()
def seen(app):
    """What an asset holds now."""
    from punchdown.library import Asset
    from punchdown.models import db

    def look(ident):
        with app.app_context():
            asset = db.session.get(Asset, ident)
            return asset.name, asset.details, asset.interfaces, asset.version

    return look
