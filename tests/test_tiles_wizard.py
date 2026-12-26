"""Settings > Tiles: the link, the wizard, and what it makes."""

import pytest
import requests

from punchdown import artwork
from punchdown.library import Asset
from punchdown.models import db, get_setting
from punchdown.tiles import client, kinds
from punchdown.tiles.models import TilesItem, TilesLink

from .conftest import add
from .tiles import TOKEN, container, service

LINK = f"http://tiles.test/#{TOKEN}"


def row(app, name) -> Asset:
    return Asset.live().filter_by(name=name).one()


# ———— The link ————


@pytest.mark.parametrize("link", ["", "http://tiles.test", f"tiles.test/#{TOKEN}", f"http://:80/#{TOKEN}", 7])
def test_only_a_link_made_in_tiles_will_do(post, admin, tiles, link):
    resp = post("/admin/tiles/connect", {"link": link})
    assert resp.status_code == 400 and "isn't a connection link" in resp.get_json()["error"]


def test_a_link_to_this_very_computer_says_what_to_use(post, admin, monkeypatch):
    def nobody(*_args, **_more):
        raise requests.ConnectionError

    monkeypatch.setattr(client.requests, "request", nobody)
    resp = post("/admin/tiles/connect", {"link": f"http://localhost:5005/#{TOKEN}"})
    assert resp.get_json()["error"].endswith("Use the server's IP address in the link instead of localhost.")


def test_connecting_keeps_the_token_encrypted(app, client, post, admin, tiles):
    assert post("/admin/tiles/connect", {"link": f"  {LINK} "}).get_json()["url"] == "http://tiles.test"
    assert tiles.met == "http://localhost"
    with app.app_context():
        assert TOKEN not in get_setting("tiles_token")
        assert not client_ready()
    assert TOKEN not in client.get("/").get_data(as_text=True)


def client_ready():
    return client.ready()


@pytest.mark.parametrize(
    "answer, says",
    [
        ((401, {"error": "Not in use."}), "Not in use."),
        ((404, []), "Update it first"),
        ((200, {"app": "x"}), "Update it"),
    ],
)
def test_what_isnt_tiles_is_said(post, admin, tiles, monkeypatch, answer, says):
    monkeypatch.setattr(tiles, "answer", lambda *_args: (*answer, ""))
    resp = post("/admin/tiles/connect", {"link": LINK})
    assert resp.status_code == 409 and says in resp.get_json()["error"]


def test_an_answer_that_isnt_json_or_has_no_services(post, admin, tiles, monkeypatch):
    whole = tiles.answer
    monkeypatch.setattr(
        tiles, "answer", lambda m, p, h, b: whole(m, p, h, b) if "hello" in p else (200, {}, "")
    )
    assert post("/admin/tiles/connect", {"link": LINK}).status_code == 409

    def page(*_args, **_more):
        answer = requests.Response()
        answer.status_code, answer._content = 200, b"<html>"
        return answer

    monkeypatch.setattr(client.requests, "request", page)
    assert "Update it first" in post("/admin/tiles/connect", {"link": LINK}).get_json()["error"]


# ———— The wizard ————


@pytest.fixture()
def homelab(tiles, post, admin):
    host = add(post, "docker-vm", "vm", interfaces=[{"ip": "10.0.0.5"}])
    plex = add(post, "Plex", "service", host_id=host, details={"url": "http://10.0.0.5:32400"})
    for each in (
        container("p", "Plex", "10.0.0.5", 32400, description="Films", icon="plex.svg"),
        container("s", "Sonarr", "10.0.0.5", 8989, description="Series"),
        service("r", "Router", "http://10.0.0.1", "10.0.0.1", mac="aa:bb:cc:dd:ee:01", group="My Network"),
        service("w", "Weather", "https://weather.example.com"),
    ):
        tiles.services[each["id"]] = each
    return {"host": host, "plex": plex}


def test_the_services_are_listed_with_what_they_likely_are(client, post, homelab, connect):
    connect({"w": "skip"})
    found = client.get("/admin/tiles/review").get_json()
    services = {each["id"]: each for each in found["services"]}
    assert (services["p"]["match"], services["p"]["sure"]) == (homelab["plex"], True)
    assert "Same address" in services["p"]["why"]
    assert (services["r"]["match"], services["r"]["kind"]) == (None, "router")
    assert services["p"]["alike"][0]["id"] == homelab["plex"]
    assert (services["s"]["match"], services["w"]["alike"]) == (None, [])
    assert [each["name"] for each in found["assets"]] == ["docker-vm", "Plex"]
    assert found["kinds"] == kinds.offered()


def test_before_the_wizard_is_through_nothing_is_synced(client, post, homelab, tiles, app):
    post("/admin/tiles/connect", {"link": LINK})
    assert client.get("/admin/tiles/review").get_json()["ways"] == {"tiles": "auto", "here": "ask"}
    assert post("/admin/tiles/sync").status_code == 200
    with app.app_context():
        assert TilesItem.query.count() == 0
    assert "Match your services" in client.get("/").get_data(as_text=True)


@pytest.fixture()
def icons(monkeypatch):
    """The icon libraries, of which plex.svg is all there is."""

    def logo(_library, name):
        if name != "plex.svg":
            raise requests.ConnectionError
        return b"<svg/>"

    monkeypatch.setattr(artwork.IconLibrary, "logo", logo)
    monkeypatch.setattr(artwork.IconLibrary, "glyphs", lambda _library, _names: ({}, False))


def test_trying_it_changes_nothing(app, post, homelab):
    post("/admin/tiles/connect", {"link": LINK})
    plan = {"matches": {"p": homelab["plex"], "s": "new", "w": "skip"}}
    found = post("/admin/tiles/bring", {"plan": plan}).get_json()
    assert (found["matched"], found["changed"], found["total"], found["left"]) == (1, 1, 1, 1)
    assert found["rows"][0] == {"name": "Plex", "says": "What it is for, Icon, Container", "state": "changed"}
    with app.app_context():
        assert Asset.query.count() == 2 and TilesLink.query.count() == 0 and not client.ready()


def test_matching_and_adding(app, homelab, connect, icons):
    done = connect(
        {"p": homelab["plex"], "s": "new", "r": "new", "w": "skip"}, kinds={"r": "firewall"}, grouped=True
    )
    assert done["made"] == [{"what": "Firewalls", "count": 1}, {"what": "Apps and services", "count": 1}]
    with app.app_context():
        plex, sonarr, router = (row(app, name) for name in ("Plex", "Sonarr", "Router"))
        assert plex.details["purpose"] == "Films" and plex.artwork.source == "plex.svg" and plex.version == 2
        assert sonarr.host.name == "docker-vm" and sonarr.kind == "service"
        assert (
            sonarr.details["install"] == "Docker Compose" and sonarr.details["url"] == "http://10.0.0.5:8989"
        )
        assert [tag.name for tag in sonarr.tags] == ["apps", "service"]
        assert router.interfaces == [{"name": "", "ip": "10.0.0.1", "mac": "aa:bb:cc:dd:ee:01"}]
        assert router.details["asset_tag"].startswith("PD-") and router.details["hostname"] == "router"
        assert client.ways() == {"tiles": "auto", "here": "auto"}


def test_an_icon_that_isnt_there_is_said(homelab, connect, icons, tiles):
    tiles.set("s", icon="nothing.svg")
    assert [note["name"] for note in connect({"s": "new"})["notes"]] == ["Sonarr"]


def test_where_they_differ_one_can_be_taken(app, homelab, connect, icons, tiles, post):
    tiles.set("p", name="Plex Server")
    connect({"p": homelab["plex"]}, differ="theirs")
    with app.app_context():
        assert db.session.get(Asset, homelab["plex"]).name == "Plex Server"


def test_or_the_other_which_then_goes_to_tiles(homelab, connect, icons, tiles, post):
    tiles.set("p", name="Plex Server")
    connect({"p": homelab["plex"]}, differ="ours")
    post("/admin/tiles/sync")
    assert tiles.services["p"]["fields"]["name"] == "Plex"


def test_a_name_taken_from_tiles_is_followed_by_links(app, homelab, connect, icons, tiles, post, client):
    page = post("/docs", {"title": "Films", "body": "On [[Plex]]"}).get_json()["id"]
    tiles.set("p", name="Plex Server")
    connect({"p": homelab["plex"]}, differ="theirs")
    assert "Plex Server" in client.get(f"/docs/{page}").get_data(as_text=True)


@pytest.mark.parametrize("matches", [{"p": 1, "s": 1}, {"p": 99}, {"p": "nonsense"}])
def test_a_match_that_cant_be(homelab, post, tiles, matches):
    post("/admin/tiles/connect", {"link": LINK})
    assert post("/admin/tiles/bring", {"plan": {"matches": matches}, "save": True}).status_code == 409


def test_a_service_is_matched_once(homelab, connect, post):
    connect({"p": homelab["plex"]})
    resp = post("/admin/tiles/bring", {"plan": {"matches": {"p": "new"}}, "save": True})
    assert "matched already" in resp.get_json()["error"]


@pytest.mark.parametrize("ways", [{"tiles": "sometimes"}, {"sideways": "auto"}, ["auto"]])
def test_ways_are_from_the_list(homelab, connect, post, ways):
    connect({})
    assert post("/admin/tiles/bring", {"ways": ways, "save": True}).status_code == 400


def test_undo_moves_what_was_added_to_the_trash(app, homelab, connect, post):
    batch = connect({"p": homelab["plex"], "s": "new"})["batch"]
    assert post("/admin/tiles/undo", {"batch": batch}).get_json()["count"] == 1
    assert post("/admin/tiles/undo", {"batch": batch}).status_code == 404
    post("/admin/tiles/sync")
    with app.app_context():
        assert Asset.live().count() == 2 and TilesLink.matched().count() == 1
        assert {item.service_id for item in TilesItem.waiting()} == {"r", "w"}


# ———— Afterwards ————


def test_disconnecting_keeps_the_matches_for_the_same_tiles(app, homelab, connect, post, tiles):
    connect({"p": homelab["plex"]})
    post("/admin/tiles/sync")
    post("/admin/tiles/disconnect")
    with app.app_context():
        assert not client.connected() and TilesItem.waiting().count() == 0
        assert TilesLink.matched().count() == 1
    assert post("/admin/tiles/connect", {"link": LINK}).status_code == 200
    with app.app_context():
        assert TilesLink.matched().count() == 1
    tiles.services = {"z": service("z", "Another Tiles")}
    post("/admin/tiles/connect", {"link": LINK})
    with app.app_context():
        assert TilesLink.query.count() == 0


def test_without_a_connection_there_is_nothing_to_read(client, admin):
    assert client.get("/admin/tiles/review").status_code == 409


def test_unlinking_one(app, homelab, connect, post, client):
    connect({"p": homelab["plex"]})
    with app.app_context():
        link = TilesLink.matched().one().id
    assert "data-tiles-unlink" in client.get("/").get_data(as_text=True)
    assert post(f"/admin/tiles/links/{link}/unlink").status_code == 200
    assert "in sync with" not in client.get(f"/assets/{homelab['plex']}").get_data(as_text=True)


def test_an_imported_key_keeps_the_connection(app, homelab, connect, post, client):
    from cryptography.fernet import Fernet

    from punchdown import vault

    add(post, "pve", "server", credentials=[{"username": "root", "password": "hunter2"}])
    connect({"p": homelab["plex"]})
    with app.app_context():
        old, key = vault.current(), Fernet.generate_key().decode()
        vault.key_path().write_text(key)
        from punchdown.library import Credential

        login = Credential.query.one()
        login.username, login.password = vault.encrypt("root"), vault.encrypt("hunter2")
        db.session.commit()
    assert post("/admin/key", {"key": old}).status_code == 200
    assert post("/admin/tiles/sync").status_code == 200
