"""Keeping in step with Tiles when it can't be done, and the thread that does it."""

import pytest
import requests

from punchdown.tiles import loop, sync
from punchdown.tiles.models import TilesItem

from .conftest import add
from .tiles import container, edit

# ———— When it can't be done ————


def test_tiles_down_is_said_and_gets_well(nas, tiles, go, post):
    nas()
    tiles.down = True
    assert "can't read its services.yaml" in go()[0]
    assert post("/admin/tiles/sync").status_code == 502
    tiles.down = False
    assert go() == ("", [])
    assert post("/admin/tiles/sync").get_json() == {"ok": True, "waiting": 0}


def test_tiles_going_down_halfway_changes_nothing(nas, tiles, go, seen, client, post, monkeypatch):
    from punchdown.tiles import client as api

    ident = nas()
    edit(client, post, ident, details={**seen(ident)[1], "purpose": "Photos"})
    working = api.requests.request

    def cut(method, address, **more):
        if method == "POST":
            raise requests.ConnectionError
        return working(method, address, **more)

    monkeypatch.setattr(api.requests, "request", cut)
    assert go() == ("Tiles can't be reached at http://tiles.test.", [])
    monkeypatch.setattr(api.requests, "request", working)
    go()
    assert tiles.services["n"]["fields"]["description"] == "Photos"


def test_an_icon_that_cant_be_fetched_waits(nas, tiles, go, monkeypatch):
    from punchdown import artwork

    def unreachable(*_args):
        raise requests.ConnectionError

    monkeypatch.setattr(artwork, "kept", unreachable)
    nas()
    tiles.set("n", icon="mdi-nas-#4488CC")
    assert go()[1] == [("change", "tiles", "icon", "mdi:nas#4488cc", "")]


# ———— The thread ————


def test_a_round_of_the_thread_logs_a_problem_once(nas, tiles, app, caplog, monkeypatch):
    nas()
    assert loop.go(app) == ""
    tiles.down = True
    said = loop.go(app)
    loop.go(app, said)
    assert len([r for r in caplog.records if "services.yaml" in r.message]) == 1

    def broken():
        raise RuntimeError("bug")

    monkeypatch.setattr(sync, "run", broken)
    assert loop.go(app) == ""
    assert "keeping in step with Tiles failed" in caplog.text


def test_saving_hardware_starts_a_round_and_a_document_does_not(nas, post):
    loop._saved.clear()
    post("/docs", {"title": "a"})
    assert not loop._saved.is_set()
    add(post, "pve", "server")
    assert loop._saved.is_set()


def test_the_thread_goes_round(app, monkeypatch):
    class Enough(Exception):
        pass

    rounds, naps = [], []
    monkeypatch.setattr(loop, "go", lambda _app, said: rounds.append(said) or "down")
    monkeypatch.setattr(loop.time, "sleep", naps.append)

    def wait(_seconds):
        if len(rounds) == 2:
            raise Enough
        return True

    monkeypatch.setattr(loop._saved, "wait", wait)
    with pytest.raises(Enough):
        loop._loop(app)
    assert (rounds, naps) == (["", "down"], [5, 1])


def test_only_the_latest_changes_are_kept(nas, tiles, go, app, monkeypatch):
    monkeypatch.setattr(sync, "KEPT", 2)
    nas()
    for text in ("a", "b", "c", "d"):
        tiles.set("n", description=text)
        go()
    with app.app_context():
        assert [item.theirs for item in TilesItem.query.order_by(TilesItem.id)] == ["c", "d"]


def test_a_container_is_noted_on_what_runs_on_something(tiles, post, connect, client):
    tiles.services["p"] = container("p", "Plex", "10.0.0.5", 32400)
    ident = add(post, "Plex", "service")
    connect({"p": ident})
    page = client.get(f"/assets/{ident}").get_data(as_text=True)
    assert "<dt>Container</dt><dd>plex</dd>" in page and "in sync with Plex in Tiles" in page
