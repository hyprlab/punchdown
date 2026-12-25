"""The page of what waits, and what each decision does."""

import pytest

from punchdown.library import Asset
from punchdown.models import db
from punchdown.tiles.models import TilesItem, TilesLink

from .conftest import add
from .tiles import service


@pytest.fixture()
def waits(app, tiles, post, connect):
    """One server in both, asked about every change. Returns a function that
    goes round and answers with the ids of what waits, by field or kind."""
    tiles.services["n"] = service(
        "n", "NAS", "http://10.0.0.9", "10.0.0.9", description="Files", mac="aa:bb:cc:dd:ee:ff"
    )
    tiles.services["m"] = service("m", "Mail", "https://mail.example.com")
    details = {"url": "http://10.0.0.9", "purpose": "Files"}
    ident = add(
        post, "NAS", "nas", details=details, interfaces=[{"ip": "10.0.0.9", "mac": "aa:bb:cc:dd:ee:ff"}]
    )
    connect({"n": ident, "m": "skip"}, ("ask", "ask"))

    def look():
        assert post("/admin/tiles/sync").status_code == 200
        with app.app_context():
            return {item.field or item.kind: item.id for item in TilesItem.waiting()}

    look.asset = ident
    return look


@pytest.fixture()
def nas(app, waits):
    def read():
        with app.app_context():
            asset = db.session.get(Asset, waits.asset)
            return asset.details, asset.interfaces

    return read


@pytest.fixture()
def here(app, waits, post):
    """Change a detail as the form would."""

    def change(**details):
        with app.app_context():
            asset = db.session.get(Asset, waits.asset)
            form = {"kind": "nas", "name": asset.name, "details": {**asset.details, **details}}
        assert post(f"/assets/{waits.asset}", form).status_code == 200

    return change


def test_applying_one_from_tiles(waits, nas, tiles, post, client):
    tiles.set("n", description="Backups")
    item = waits()["description"]
    page = client.get("/tiles").get_data(as_text=True)
    assert (
        "Backups" in page
        and "changed in Tiles" in page
        and 'href="/tiles"' in client.get("/").get_data(as_text=True)
    )
    assert post(f"/tiles/{item}", {"do": "theirs"}).get_json() == {"ok": True, "waiting": 0}
    assert nas()[0]["purpose"] == "Backups"
    assert waits() == {}
    assert post(f"/tiles/{item}", {"do": "theirs"}).status_code == 409
    page = client.get("/tiles").get_data(as_text=True)
    assert "Nothing waits for you" in page and "Latest changes" in page and 'title="Ada"' in page


def test_applying_one_from_here_brings_the_page_along(waits, nas, tiles, post, app):
    with app.app_context():
        asset = db.session.get(Asset, waits.asset)
        asset.interfaces = [{**asset.interfaces[0], "ip": "10.0.0.20"}]
        db.session.commit()
    post(f"/tiles/{waits()['ip']}", {"do": "ours"})
    assert tiles.services["n"]["fields"]["ip"] == "10.0.0.20"
    assert nas()[0]["url"] == "http://10.0.0.20"
    assert waits() == {}


def test_something_else_goes_to_both(waits, nas, tiles, here, post, client):
    tiles.set("n", description="Backups")
    here(purpose="Photos")
    item = waits()["description"]
    page = client.get("/tiles").get_data(as_text=True)
    assert "Use Tiles&#39;" in page or "Use Tiles'" in page
    assert "Apply all" not in page
    post(f"/tiles/{item}", {"do": "value", "value": " Backups  and photos"})
    assert nas()[0]["purpose"] == tiles.services["n"]["fields"]["description"] == "Backups and photos"
    assert waits() == {}


def test_leaving_it_is_remembered(waits, nas, tiles, post):
    tiles.set("n", description="Backups")
    post(f"/tiles/{waits()['description']}", {"do": "keep"})
    assert nas()[0]["purpose"] == "Files" and waits() == {}
    tiles.set("n", description="Backups and more")
    assert list(waits()) == ["description"]


def test_a_value_that_wont_do_is_refused_and_waits(waits, tiles, post):
    tiles.set("n", ip="10.0.0.10")
    item = waits()["ip"]
    resp = post(f"/tiles/{item}", {"do": "value", "value": "ten"})
    assert resp.status_code == 400 and "isn't an IP address" in resp.get_json()["error"]
    assert post(f"/tiles/{item}", {"do": "dance"}).status_code == 400
    assert waits()["ip"] == item


def test_applying_all_leaves_what_both_changed(waits, nas, tiles, here, post, client):
    tiles.set("n", ip="10.0.0.10", url="http://10.0.0.10", description="Backups")
    here(purpose="Photos")
    waits()
    assert "Apply all 2" in client.get("/tiles").get_data(as_text=True)
    assert post("/tiles/apply").get_json() == {"ok": True, "count": 2, "problem": "", "waiting": 1}
    assert nas()[1][0]["ip"] == "10.0.0.10"


def test_applying_all_says_what_was_refused(waits, tiles, here, post):
    here(purpose="Photos", url="http://nas.lan")
    waits()
    tiles.may_change = False
    found = post("/tiles/apply").get_json()
    assert (found["count"], found["waiting"]) == (0, 2) and "doesn't let" in found["problem"]


def test_a_mac_or_container_can_be_changed_by_hand(waits, nas, tiles, post):
    tiles.set("n", mac="aa:bb:cc:dd:ee:00")
    post(f"/tiles/{waits()['mac']}", {"do": "value", "value": "AA-BB-CC-DD-EE-11"})
    assert nas()[1][0]["mac"] == "aa:bb:cc:dd:ee:11"
    assert tiles.services["n"]["fields"]["mac"] == "aa:bb:cc:dd:ee:00"
    assert waits() == {}


def test_a_new_service_added_matched_or_left_out(app, waits, tiles, post, client):
    other = add(post, "Wiki", "service")
    tiles.services |= {
        "a": service("a", "Sonarr", "http://10.0.0.5:8989"),
        "b": service("b", "Wiki", "http://10.0.0.5:3000"),
        "c": service("c", "Clock"),
    }
    waits()
    offers = client.get("/tiles/new").get_json()
    assert offers["offers"]["b"]["match"] == other and offers["offers"]["a"]["kind"] == "service"
    assert "New in Tiles" in client.get("/tiles").get_data(as_text=True)
    with app.app_context():
        items = {item.service_id: item.id for item in TilesItem.waiting()}
    assert post(f"/tiles/{items['a']}", {"do": "add", "kind": "service"}).status_code == 200
    assert post(f"/tiles/{items['b']}", {"do": "match", "asset_id": other}).status_code == 200
    assert post(f"/tiles/{items['c']}", {"do": "leave"}).status_code == 200
    assert waits() == {}
    with app.app_context():
        assert Asset.live().filter_by(name="Sonarr").count() == 1
        assert {link.service_id for link in TilesLink.matched()} == {"n", "a", "b"}


def test_a_new_service_that_is_gone_or_linked_meanwhile(app, waits, tiles, post):
    tiles.services["c"] = service("c", "Clock")
    item = waits()["new"]
    clock = tiles.services.pop("c")
    assert "isn't in Tiles" in post(f"/tiles/{item}", {"do": "add", "kind": "service"}).get_json()["error"]
    tiles.services["c"] = clock
    with app.app_context():
        db.session.add(TilesLink(service_id="c", name="Clock"))
        db.session.commit()
    assert post(f"/tiles/{item}", {"do": "add", "kind": "service"}).status_code == 409


@pytest.mark.parametrize("do, live", [("unlink", 1), ("trash", 0)])
def test_a_service_no_longer_in_tiles(app, waits, tiles, post, client, do, live):
    del tiles.services["n"]
    item = waits()["gone"]
    assert "No longer in Tiles" in client.get("/tiles").get_data(as_text=True)
    assert post(f"/tiles/{item}", {"do": do}).status_code == 200
    with app.app_context():
        assert Asset.live().count() == live and TilesLink.matched().count() == 0
    assert waits() == {}


@pytest.mark.parametrize("do, there", [("remove", False), ("leave", True)])
def test_a_record_in_the_trash_here(waits, tiles, post, client, do, there):
    post(f"/records/asset/{waits.asset}/delete")
    item = waits()["trashed"]
    assert "In the trash here" in client.get("/tiles").get_data(as_text=True)
    assert post(f"/tiles/{item}", {"do": do}).status_code == 200
    assert ("n" in tiles.services) is there
    assert waits() == {}


def test_a_viewer_sees_none_of_it(waits, tiles, second_user):
    tiles.set("n", description="Backups")
    waits()
    other, _token = second_user
    assert other.get("/tiles").status_code == 403
    assert 'href="/tiles"' not in other.get("/").get_data(as_text=True)


def test_without_tiles_the_page_says_so(client, admin):
    assert "isn't connected" in client.get("/tiles").get_data(as_text=True).replace("&#39;", "'")
