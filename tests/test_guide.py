"""Adding several things at once, and the two files the app writes for the
browser: its icons and its manifest."""

import pytest

from punchdown.library import Asset
from punchdown.models import db


def test_the_page_offers_every_kind(client, admin):
    page = client.get("/guide").get_data(as_text=True)
    assert "Add what you have" in page and 'data-kind="server"' in page and 'data-kind="license"' in page


def test_a_row_is_a_record(app, client, post, admin):
    added = post("/guide", {"kind": "server", "name": "pve1", "ip": "10.0.1.5"}).get_json()
    assert added == {
        "ok": True,
        "id": added["id"],
        "name": "pve1",
        "kind": "Server",
        "icon": "kind-server",
        "url": f"/assets/{added['id']}",
    }
    row = {"kind": "service", "name": "Jellyfin", "url": " https://j.home.arpa ", "host_id": added["id"]}
    service = post("/guide", row).get_json()["id"]
    post("/guide", {"kind": "license", "name": "Windows", "url": "ignored", "ip": "ignored"})
    with app.app_context():
        found = db.session.get(Asset, service)
        assert found.details["url"] == "https://j.home.arpa" and found.host.name == "pve1"
        assert Asset.query.count() == 3
    assert "pve1" in client.get("/search?q=pve1").get_data(as_text=True)


@pytest.mark.parametrize(
    "row", [{"name": "x"}, {"kind": "server"}, {"kind": "service", "name": "x", "url": "no"}]
)
def test_a_row_with_a_mistake(app, post, admin, row):
    assert post("/guide", row).status_code == 400
    with app.app_context():
        assert Asset.query.count() == 0


def test_the_icons_and_the_manifest_are_served_before_setup(client):
    icons = client.get("/icons.svg")
    assert icons.mimetype == "image/svg+xml" and 'id="i-kind-server"' in icons.get_data(as_text=True)
    manifest = client.get("/site.webmanifest")
    assert manifest.mimetype == "application/manifest+json"
    assert manifest.get_json()["name"] == "Punchdown" and len(manifest.get_json()["icons"]) == 4
