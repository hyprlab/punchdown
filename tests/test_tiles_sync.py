"""Keeping in step with Tiles: what changed on which side, and what is done
about it by itself."""

from punchdown.tiles.models import TilesItem, TilesLink

from .conftest import add
from .tiles import PAGE, edit, service


def test_nothing_changed_is_nothing_done(nas, tiles, go, seen):
    ident = nas()
    before = seen(ident)
    assert go() == go() == ("", [])
    assert seen(ident) == before
    assert not [each for each in tiles.asked if each[0] == "POST" and "services" in each[1]]


def test_a_change_in_tiles_is_made_here(nas, tiles, go, seen, app):
    ident = nas()
    tiles.set("n", ip="10.0.0.77", url="http://10.0.0.77:80", description="Files and backups")
    assert go() == ("", [])
    name, details, rows, version = seen(ident)
    assert (name, details["url"], details["purpose"]) == ("Vault", "http://10.0.0.77:80", "Files and backups")
    # The size of the network is kept, and so is the rest of the row.
    assert rows == [{"name": "LAN", "ip": "10.0.0.77/24", "mac": "aa:bb:cc:dd:ee:ff"}]
    assert version == 2
    with app.app_context():
        done = {item.field: (item.ours, item.theirs, item.who) for item in TilesItem.query}
    assert done["ip"] == ("10.0.0.9", "10.0.0.77", "")


def test_a_change_here_is_made_in_tiles_and_its_page_follows(nas, tiles, go, seen, client, post):
    ident = nas()
    rows = [{"name": "LAN", "ip": "10.0.0.50/24", "mac": "aa:bb:cc:dd:ee:ff"}]
    edit(client, post, ident, interfaces=rows)
    assert go() == ("", [])
    assert tiles.services["n"]["fields"]["ip"] == "10.0.0.50"
    assert tiles.services["n"]["fields"]["url"] == seen(ident)[1]["url"] == "http://10.0.0.50:80"


def test_a_change_waits_when_that_was_chosen_and_goes_when_taken_back(nas, tiles, go, seen, client, post):
    ident = nas("ask", "ask")
    tiles.set("n", description="Backups")
    details = {**seen(ident)[1], "url": "https://nas.lan"}
    edit(client, post, ident, details=details)
    waiting = [
        ("change", "here", "url", PAGE, "https://nas.lan"),
        ("change", "tiles", "description", "Backups", "Files"),
    ]
    assert sorted(go()[1]) == sorted(waiting)
    assert sorted(go()[1]) == sorted(waiting)  # not twice
    tiles.set("n", description="Files")
    assert [item[2] for item in go()[1]] == ["url"]


def test_off_is_off_until_it_is_turned_on(nas, tiles, go, seen, client, post):
    ident = nas("off", "off")
    tiles.set("n", description="Backups")
    edit(client, post, ident, details={**seen(ident)[1], "url": "https://nas.lan"})
    tiles.services["new"] = service("new", "New")
    assert go() == ("", [])
    post("/admin/tiles/ways", {"tiles": "auto", "here": "auto"})
    assert [item[0] for item in go()[1]] == ["new"]
    assert seen(ident)[1]["purpose"] == "Backups"
    assert tiles.services["n"]["fields"]["url"] == "https://nas.lan"


def test_both_changed_is_for_someone_to_decide(nas, tiles, go, seen, client, post):
    ident = nas()
    tiles.set("n", description="Backups")
    edit(client, post, ident, details={**seen(ident)[1], "purpose": "Photos"})
    assert go()[1] == [("change", "both", "description", "Backups", "Photos")]


def test_what_differed_on_purpose_is_not_written_over(nas, tiles, go, seen):
    ident = nas()
    tiles.set("n", name="NAS 2")
    assert go()[1] == [("change", "tiles", "name", "NAS 2", "Vault")]
    assert seen(ident)[0] == "Vault"


def test_an_empty_value_is_never_applied_by_itself(nas, tiles, go):
    nas()
    tiles.set("n", description="")
    assert go()[1] == [("change", "tiles", "description", "", "Files")]


def test_what_tiles_finds_out_later_is_filled_in(tiles, post, connect, go, seen):
    tiles.services["n"] = service("n", "NAS", PAGE, "10.0.0.9")
    ident = add(post, "NAS", "nas", interfaces=[{"ip": "10.0.0.9"}])
    connect({"n": ident})
    tiles.set("n", mac="AA-BB-CC-00-11-22")
    assert go() == ("", [])
    assert seen(ident)[2][0]["mac"] == "aa:bb:cc:00:11:22"


def test_an_address_taken_out_here_is_not_sent(nas, tiles, go, client, post):
    ident = nas()
    edit(client, post, ident, interfaces=[])
    assert go() == ("", [])
    assert tiles.services["n"]["fields"]["ip"] == "10.0.0.9"


def test_a_value_only_kept_here_is_not_asked_about(nas, tiles, go, client, post):
    ident = nas()
    edit(client, post, ident, interfaces=[{"name": "LAN", "ip": "10.0.0.9/24", "mac": "11:22:33:44:55:66"}])
    assert go() == go() == ("", [])


def test_tiles_can_be_only_read(nas, tiles, go, seen, client, post):
    ident = nas()
    tiles.may_change = False
    edit(client, post, ident, details={**seen(ident)[1], "purpose": "Photos"})
    assert go() == ("", [])
    tiles.may_change = True
    go()
    assert tiles.services["n"]["fields"]["description"] == "Photos"


def test_what_tiles_refuses_waits(tiles, post, connect, go, client):
    tiles.services["n"] = service("n", "NAS")
    ident = add(post, "NAS", "nas")
    connect({"n": ident})
    edit(client, post, ident, name="refuse me")
    assert go()[1] == [("change", "here", "name", "NAS", "refuse me")]


def test_a_change_there_in_between_is_read_again(nas, tiles, go, seen, client, post, monkeypatch):
    ident = nas()
    edit(client, post, ident, details={**seen(ident)[1], "purpose": "Photos"})
    whole = tiles._one

    def meanwhile(method, name, body):
        tiles.set("n", description="Backups")
        return whole(method, name, body)

    monkeypatch.setattr(tiles, "_one", meanwhile)
    assert go() == ("", [])
    assert go()[1] == [("change", "both", "description", "Backups", "Photos")]


# ———— Services and records that come and go ————


def test_a_service_that_goes_and_comes_back(nas, tiles, go):
    nas()
    tiles.services["other"] = service("other", "Other")
    gone = tiles.services.pop("n")
    assert sorted(item[0] for item in go()[1]) == ["gone", "new"]
    tiles.services["n"] = gone
    del tiles.services["other"]
    assert go()[1] == []


def test_a_record_in_the_trash_and_restored(nas, tiles, go, post, app):
    ident = nas()
    post(f"/records/asset/{ident}/delete")
    assert [item[:2] for item in go()[1]] == [("trashed", "here")]
    post(f"/records/asset/{ident}/restore")
    assert go()[1] == []
    post(f"/records/asset/{ident}/delete")
    tiles.services["other"] = service("other", "Other")
    del tiles.services["n"]
    assert [item[0] for item in go()[1]] == ["new"]  # gone from both: nothing to ask
    with app.app_context():
        assert TilesLink.query.count() == 0


def test_a_record_deleted_for_good_leaves_its_service_out(nas, tiles, go, post):
    ident = nas()
    post(f"/records/asset/{ident}/delete")
    go()
    post(f"/records/asset/{ident}/purge")
    assert go() == ("", [])


def test_a_service_left_out_is_forgotten_when_it_goes(tiles, connect, go, app):
    tiles.services["n"] = service("n", "NAS")
    connect({"n": "skip"})
    assert go() == ("", [])
    del tiles.services["n"]
    go()
    with app.app_context():
        assert TilesLink.query.count() == 0


def test_an_empty_tiles_is_taken_for_a_mistake(nas, tiles, go):
    nas()
    tiles.services.clear()
    problem, waiting = go()
    assert "no services" in problem and not waiting
