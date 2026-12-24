"""Icons for hardware and software: the libraries they come from, what is
kept of one that is chosen, and uploads."""

import io
import json
from datetime import timedelta

import pytest
import requests
from PIL import Image
from requests.adapters import HTTPAdapter

from punchdown import artwork, icon_library, svg
from punchdown.icons import icon
from punchdown.library import Artwork, Asset
from punchdown.models import db, utcnow

from .browser import libraries
from .conftest import add

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M0 0h9v9H0z"/></svg>'


class Network:
    """The libraries, what was asked of them, and how they answer instead."""

    def __init__(self):
        self.asked, self.status, self.down = [], 0, False

    def send(self, _adapter, request, **_kwargs):
        self.asked.append(request.url)
        if self.down:
            raise requests.ConnectionError("no network")
        response = libraries.respond(request)
        if self.status:
            response.status_code = self.status
        return response


@pytest.fixture()
def network(monkeypatch):
    net = Network()
    monkeypatch.setattr(HTTPAdapter, "send", lambda *args, **kwargs: net.send(*args, **kwargs))
    return net


@pytest.fixture()
def upload(client, csrf, admin):
    def send(data=SVG, name="rack.svg"):
        sent = {"file": (io.BytesIO(data), name)}
        return client.post("/artwork/upload", data=sent, headers={"X-CSRF": csrf})

    return send


def found(client, address):
    return client.get(f"/artwork/{address}").get_json()["found"]


def test_searching_every_library_or_one(client, admin, network):
    assert found(client, "search?q=server&set=mdi") == ["mdi:server", "mdi:server-off", "mdi:server-turned"]
    assert "noto:server" in found(client, "search?q=server")
    assert "jellyfin.svg" in found(client, "logos")
    asked = len(network.asked)
    found(client, "search?q=server")
    found(client, "logos")
    assert len(network.asked) == asked  # kept
    assert found(client, "search?q=") == found(client, "search?q=a&set=../x") == []


def test_drawings_are_cleaned_and_kept(client, admin, network):
    names = "mdi:server,mdi:server-off,mdi:server-turned,mdi:none,fa6-solid:server,../x:y"
    icons = found(client, f"glyphs?names={names}")
    assert set(icons) == {"mdi:server", "mdi:server-off", "mdi:server-turned", "fa6-solid:server"}
    assert "onclick" not in icons["mdi:server-off"]["body"]
    assert icons["mdi:server-turned"]["rotate"] == 1 and icons["mdi:server-turned"]["hFlip"]
    assert len(network.asked) == 2  # one for each set
    assert found(client, f"glyphs?names={names}") == icons
    assert len(network.asked) == 2


@pytest.mark.parametrize(
    "body",
    [
        "<script>alert(1)</script>",
        "<foreignObject><p/></foreignObject>",
        '<path onload="x()"/>',
        '<use href="https://example.com/x.svg#i"/>',
        '<a href="javascript:x()"><path/></a>',
        '<path style="fill:url(https://example.com)"/>',
        '<path fill=" java script:x"/>',
    ],
)
def test_nothing_in_a_drawing_runs_or_reaches_out(body):
    cleaned = svg.clean_body(body)
    assert not any(bad in cleaned for bad in ("script", "foreign", "onload", "example.com", "x()"))


def test_a_drawing_keeps_its_own_gradient():
    body = '<path style="opacity:.5" fill="url(#a)"/><use href="#a"/>'
    assert 'fill="url(#a)"' in svg.clean_body(body) and 'href="#a"' in svg.clean_body(body)
    assert svg.clean_body("<path") == ""


def test_iconify_is_left_alone_when_it_says_so(client, admin, network):
    network.status = 429
    assert client.get("/artwork/search?q=server").status_code == 503
    asked = len(network.asked)
    answer = client.get("/artwork/glyphs?names=mdi:server").get_json()
    assert answer["found"] == {} and answer["limited"] is True
    assert len(network.asked) == asked
    network.status = 0
    assert "proxmox.svg" in found(client, "logos")  # which are somewhere else


def test_an_old_answer_is_better_than_none(app, client, post, admin, network, monkeypatch):
    before = found(client, "logos")
    monkeypatch.setattr(icon_library, "LIST_TTL", 0)
    network.down = True
    assert found(client, "logos") == before
    refused = client.get("/artwork/search?q=server")
    assert refused.status_code == 502 and "uploads still work" in refused.get_json()["error"]
    assert post("/artwork/use", {"source": "mdi:server"}).status_code == 502


def test_only_so_many_are_kept(app, client, admin, network, monkeypatch):
    monkeypatch.setattr(icon_library, "MOST_KEPT", 1)
    with app.test_request_context():
        library = artwork.library()
        library.written = 499
        library.glyphs(["mdi:server", "mdi:server-off"])
        assert len(list(library.icons.glob("*/*.json"))) == 1


def test_an_alias_of_itself_is_no_icon():
    data = json.loads('{"icons": {}, "aliases": {"a": {"parent": "a"}}}')
    assert icon_library._entry(data, "a") == {}


def shown(app, asset_id):
    with app.app_context():
        return db.session.get(Asset, asset_id).icon


def test_an_icon_that_is_chosen_is_copied(app, client, post, admin, network):
    themed = post("/artwork/use", {"source": "mdi:server"}).get_json()["icon"]
    blue = post("/artwork/use", {"source": "mdi:server#2255ee"}).get_json()["icon"]
    colored = post("/artwork/use", {"source": "noto:server"}).get_json()["icon"]
    pale = post("/artwork/use", {"source": "jellyfin-light.svg", "tone": "pale"}).get_json()["icon"]
    plain = post("/artwork/use", {"source": "jellyfin.svg", "tone": '"><b>'}).get_json()["icon"]
    assert themed.endswith("#i") and pale.endswith("?pale")
    assert not any("#" in other or "?" in other for other in (blue, colored, plain))
    assert post("/artwork/use", {"source": "mdi:server"}).get_json()["icon"] == themed
    network.down = True
    drawn = client.get(blue)
    assert drawn.mimetype == "image/svg+xml" and b"color:#2255ee" in drawn.data
    assert "sandbox" in drawn.headers["Content-Security-Policy"]
    server = add(post, icon=themed)
    assert shown(app, server) == themed
    assert f'<use href="{themed}"/>' in client.get(f"/assets/{server}").text
    post(f"/assets/{server}", {"name": "pve1", "kind": "server"})
    assert shown(app, server) == themed  # a form without the field changes nothing
    post(f"/assets/{server}", {"name": "pve1", "kind": "server", "icon": ""})
    assert shown(app, server) == "kind-server"


@pytest.mark.parametrize("source", ["", "x", "../../etc/passwd.svg", "mdi:server#zz", "mdi:Server"])
def test_a_source_that_is_none(post, admin, network, source):
    assert post("/artwork/use", {"source": source}).status_code == 400
    assert not network.asked


def test_a_logo_that_is_not_there(client, post, admin, network):
    network.asked.clear()
    assert client.get("/artwork/logos/proxmox.svg").data == client.get("/artwork/logos/proxmox.svg").data
    assert len(network.asked) == 1  # kept
    assert client.get("/artwork/logos/gone.svg").status_code == 502
    assert client.get("/artwork/logos/x.png").status_code == 404
    assert post("/artwork/use", {"source": "mdi:none"}).status_code == 502
    network.status = 429
    assert post("/artwork/use", {"source": "mdi:unknown"}).status_code == 503


def test_a_logo_that_is_a_page_instead(client, admin, network, monkeypatch):
    monkeypatch.setitem(libraries.LOGOS, "jellyfin.svg", "<html>Sign in to the hotel wifi</html>")
    assert client.get("/artwork/logos/jellyfin.svg").status_code == 502


def test_uploading_an_icon_and_deleting_it(app, client, post, upload):
    drawing = upload().get_json()
    out = io.BytesIO()
    Image.new("RGB", (900, 300), "red").save(out, "JPEG")
    picture = upload(out.getvalue(), "my.photo.jpg").get_json()
    assert [(row["name"], row["icon"]) for row in found(client, "uploads")] == [
        ("my.photo", picture["icon"]),
        ("rack", drawing["icon"]),
    ]
    assert client.get(drawing["icon"]).data == SVG
    assert Image.open(io.BytesIO(client.get(picture["icon"]).data)).size == (256, 85)
    nas = add(post, "nas", "nas", icon=drawing["icon"])
    assert post(drawing["icon"] + "/delete").status_code == 200
    assert shown(app, nas) == "kind-nas"
    assert client.get(drawing["icon"]).status_code == 404
    assert post(drawing["icon"] + "/delete").status_code == 404


@pytest.mark.parametrize(
    "data, why",
    [
        (b"", "Choose an icon."),
        (b"0" * (2 * 1024 * 1024 + 1), "An icon can be at most 2 MB."),
        (b"text", "An icon must be a PNG, JPEG, WebP or SVG image."),
        (b"<svg <", "That SVG can't be read."),
    ],
)
def test_an_upload_that_is_no_icon(upload, data, why):
    refused = upload(data)
    assert refused.status_code == 400 and refused.get_json()["error"] == why


def test_a_reader_sees_icons_and_chooses_none(app, post, upload, second_user):
    other, token = second_user
    address = upload().get_json()["icon"]
    assert other.get(address).status_code == 200
    assert app.test_client().get(address).status_code == 302
    for path in ("search?q=x", "logos", "logos/plex.svg", "glyphs", "uploads"):
        assert other.get(f"/artwork/{path}").status_code == 403
    for path in ("use", "upload", address.removeprefix("/artwork/") + "/delete"):
        assert other.post(f"/artwork/{path}", headers={"X-CSRF": token}).status_code == 403


def test_the_worker_forgets_what_was_never_saved(app, post, upload, network):
    mine = upload().get_json()["icon"]
    used = post("/artwork/use", {"source": "mdi:server"}).get_json()["icon"]
    post("/artwork/use", {"source": "proxmox.svg"})
    add(post, icon=used)
    with app.app_context():
        assert artwork.sweep() == 0
        Artwork.query.update({"created_at": utcnow() - timedelta(days=8)})
        assert artwork.sweep() == 1
        db.session.commit()
        assert {row.icon for row in Artwork.query} == {mine, used}


def test_how_an_icon_is_drawn():
    assert 'class="art"' in icon("/artwork/1#i") and '<use href="/artwork/1#i"/>' in icon("/artwork/1#i")
    pale = icon("/artwork/2?pale", "ico")
    assert 'class="art art--pale ico"' in pale and '<image href="/artwork/2?pale" width="24"' in pale
    assert '"><script' not in icon('/artwork/1"><script>')


def test_a_turned_icon_is_turned_in_its_file():
    entry = {"body": "<path/>", "width": 10, "height": 20, "left": 0, "top": 0}
    drawn = svg.document({**entry, "rotate": 1, "hFlip": True, "vFlip": True})
    assert "rotate(90 5.0 10.0) translate(10 0) scale(-1 1) translate(0 20) scale(1 -1)" in drawn
