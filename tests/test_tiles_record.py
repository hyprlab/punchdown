"""The connection of one record, managed from its own page."""

import pytest

from punchdown.library import Asset
from punchdown.models import db
from punchdown.tiles.models import TilesItem, TilesLink

from .conftest import add
from .tiles import edit, service


@pytest.fixture()
def do(post):
    def act(ident, what, status=200, **more):
        resp = post(f"/tiles/records/{ident}", {"do": what, **more})
        assert resp.status_code == status, resp.get_json()
        return resp.get_json()

    return act


@pytest.fixture()
def differs(client):
    def look(ident):
        found = client.get(f"/tiles/records/{ident}").get_json()
        return {each["field"]: (each["theirs"], each["ours"], each["may_push"]) for each in found["differs"]}

    return look


@pytest.fixture()
def apart(nas, tiles, client, post):
    """One that has another purpose there and another page here."""
    ident = nas("ask", "ask")
    tiles.set("n", description="Backups")
    edit(client, post, ident, details={"url": "https://nas.lan", "purpose": "Files", "status": "In use"})
    return ident


def test_the_page_has_it_for_who_may_change_things(client, nas, post, tiles, second_user, app, go):
    ident = nas("ask", "ask")
    page = client.get(f"/assets/{ident}").get_data(as_text=True)
    assert 'id="sync-open"' in page and "has-dot" not in page and "Vault" in page
    tiles.set("n", description="Backups")
    go()
    assert "has-dot" in client.get(f"/assets/{ident}").get_data(as_text=True)
    # Who only reads is told of it, and no more.
    reader = second_user[0]
    page = reader.get(f"/assets/{ident}").get_data(as_text=True)
    assert "sync-open" not in page and "Kept in sync with NAS in Tiles" in page
    assert reader.get(f"/tiles/records/{ident}").status_code == 403
    other = add(post, "Lamp", "iot")
    assert "sync-open" not in client.get(f"/assets/{other}").get_data(as_text=True)
    assert client.get(f"/tiles/records/{other}").status_code == 409


def test_what_differs_is_shown(apart, differs):
    assert differs(apart) == {
        "name": ("NAS", "Vault", True),
        "url": ("http://10.0.0.9:80", "https://nas.lan", True),
        "description": ("Backups", "Files", True),
    }


def test_a_single_field_goes_either_way(apart, do, differs, seen, tiles, app):
    assert do(apart, "pull", field="description") == {"ok": True, "changed": True, "count": 1, "problem": ""}
    assert seen(apart)[1]["purpose"] == "Backups"
    assert do(apart, "push", field="url")["changed"] is False
    assert tiles.services["n"]["fields"]["url"] == "https://nas.lan"
    assert differs(apart).keys() == {"name"}
    with app.app_context():
        assert {item.who for item in TilesItem.query} == {"Ada"}


def test_everything_from_tiles_empties_nothing(apart, do, differs, seen, tiles):
    tiles.set("n", url="")
    assert do(apart, "pull")["count"] == 2
    assert seen(apart)[0] == "NAS" and seen(apart)[1]["url"] == "https://nas.lan"
    assert differs(apart).keys() == {"url"}


def test_everything_to_tiles_and_what_that_moves_there(nas, do, differs, seen, tiles, client, post, go):
    ident = nas("off", "off")
    edit(client, post, ident, interfaces=[{"name": "LAN", "ip": "10.0.0.50/24", "mac": "aa:bb:cc:dd:ee:ff"}])
    assert do(ident, "push") == {"ok": True, "changed": True, "count": 2, "problem": ""}
    said = tiles.services["n"]["fields"]
    assert (said["name"], said["ip"], said["url"]) == ("Vault", "10.0.0.50", "http://10.0.0.50:80")
    assert seen(ident)[1]["url"] == "http://10.0.0.50:80" and differs(ident) == {}


def test_what_cant_be_done_is_said(nas, do, tiles, client, post, monkeypatch):
    ident = nas("off", "off")
    edit(client, post, ident, name="refuse me", details={"url": "https://nas.lan", "purpose": "Files"})
    assert do(ident, "push") == {"ok": True, "changed": False, "count": 1, "problem": "No."}
    assert do(ident, "push", 409, field="name")["error"] == "No."
    do(ident, "dance", 400)
    do(ident, "way", 400, way="sideways")
    tiles.may_change = False
    assert do(ident, "push")["count"] == 0
    tiles.down = True
    do(ident, "pull", 502)


def test_syncing_one_leaves_the_rest_for_the_round(apart, do, tiles, app, post):
    tiles.services["x"] = service("x", "Extra")
    do(apart, "sync")
    with app.app_context():
        assert {(item.service_id, item.field) for item in TilesItem.waiting()} == {
            ("n", "description"),
            ("n", "url"),
        }
    kept = tiles.services
    tiles.services = {}
    do(apart, "sync", 502)
    tiles.services = kept


@pytest.mark.parametrize(
    "way, purpose, url",
    [
        ("both", "Backups", "https://nas.lan"),
        ("pull", "Backups", "http://10.0.0.9:80"),
        ("push", "Files", "https://nas.lan"),
        ("ask", "Files", "http://10.0.0.9:80"),
        ("hand", "Files", "http://10.0.0.9:80"),
    ],
)
def test_a_record_can_have_a_way_of_its_own(apart, do, go, seen, tiles, way, purpose, url):
    go()
    assert do(apart, "way", way=way)["changed"] is (purpose == "Backups")
    assert (seen(apart)[1]["purpose"], tiles.services["n"]["fields"]["url"]) == (purpose, url)
    assert len(go()[1]) == (2 if way == "ask" else 0)


def test_a_way_is_kept_while_tiles_is_down(apart, do, app, tiles):
    tiles.down = True
    do(apart, "way", way="hand")
    with app.app_context():
        assert TilesLink.matched().one().way == "hand"


def test_disconnecting_and_taking_it_back(apart, do, go, app, post, client, tiles, seen):
    go()
    link = do(apart, "part")["link"]
    assert "sync-open" not in client.get(f"/assets/{apart}").get_data(as_text=True)
    assert go() == ("", [])  # nor asked about as new
    assert seen(apart)[1]["purpose"] == "Files"
    assert post(f"/tiles/records/{apart}/join", {"link": link}).status_code == 200
    assert post(f"/tiles/records/{apart}/join", {"link": link}).status_code == 409
    assert len(go()[1]) == 2


def test_one_that_is_gone_from_tiles(apart, do, client, tiles, app):
    tiles.services = {"x": service("x", "Extra")}
    assert client.get(f"/tiles/records/{apart}").get_json()["gone"] is True
    assert "isn't in Tiles" in do(apart, "pull", 409)["error"]
    do(apart, "part")
    with app.app_context():
        assert db.session.get(Asset, apart).deleted_at is None
