"""What the forms offer to pick, so little has to be typed."""

import pytest

from punchdown import maps, offers
from punchdown.catalog import KINDS
from punchdown.catalog.popular import RECORDS, TEXTS

from .conftest import add


def offered(app, kind, but=None):
    with app.app_context():
        found = offers.for_asset(KINDS[kind], offers.Library(but))
        return {
            name: {group.heading: [option.label for option in group.options] for group in offer.groups}
            for name, offer in found.items()
        }


def test_every_list_is_for_a_field_there_is():
    keys = {(kind.key, field.key) for kind in KINDS.values() for field in kind.fields}
    rows = {"size", "username", "extra", "map"}
    for name in TEXTS:
        kind, _dot, key = name.rpartition(".")
        assert key in rows or (any(k == key for _kind, k in keys) if not kind else (kind, key) in keys), name
    assert {key for key in RECORDS if key != "map"} <= {key for _kind, key in keys}
    assert {kind for kinds in RECORDS.values() for kind in kinds} <= KINDS.keys()
    for name, text in TEXTS.items():
        values = [value.lower() for value in text.split("; ")]
        assert len(values) == len(set(values)), name


def test_what_the_library_has_is_offered(app, post, admin):
    add(post, "pve1", details={"maker": "Dell", "model": "R730", "vendor": "Local shop", "ram": "20"})
    add(post, "pve2", details={"vendor": "Local shop"}, extras=[{"label": "Room", "value": "1"}])
    add(post, "tank", "nas", interfaces=[{"name": "LAN, bond0", "ip": "10.0.1.3"}])
    server, switch = offered(app, "server"), offered(app, "switch")
    # A popular one that was used is listed once, as the person's own.
    assert server["maker"]["Used before"] == ["Dell"] and "Dell" not in server["maker"]["Popular"]
    assert server["model"]["Used before"] == ["R730"]
    assert "Used before" not in switch["model"]
    assert switch["vendor"]["Used before"] == ["Local shop"]
    assert server["ram"]["Popular"][:8] == ["2", "4", "8", "16", "20", "24", "32", "48"]
    assert server["interface"]["Used before"] == ["bond0"]
    assert server["extra"]["Used before"] == ["Room"]


def test_a_number_an_import_wrote_in_words_comes_last(app, post, admin):
    from punchdown.library import Asset
    from punchdown.models import db

    with app.app_context():
        db.session.add(Asset(kind="server", name="old", details={"ram": "plenty"}))
        db.session.commit()
    assert offered(app, "server")["ram"]["Popular"][-1] == "plenty"


def test_records_are_offered_by_name(app, post, admin):
    switch = add(post, "sw-core", "switch")
    add(post, "Jellyfin", "service")
    assert offered(app, "switch", but=switch)["portmap"].keys() == {"Popular"}
    assert offered(app, "access_point")["uplink"] == {"In your library": ["sw-core"]}
    assert offered(app, "ups")["powers"] == {"In your library": ["sw-core"]}
    assert offered(app, "vm")["host_id"] == {"Hardware": ["sw-core"], "Software": ["Jellyfin"]}
    assert "host_id" not in offered(app, "server")


def test_what_no_two_share_is_typed(app, post, admin):
    server = add(
        post, "pve1", details={"serial": "7XK2JD2"}, credentials=[{"username": "jo", "label": "Web"}]
    )
    found = offered(app, "server", but=server)
    assert "serial" not in found and "asset_tag" not in found
    # Nor is a username, which is encrypted, taken to another record's form.
    assert "jo" not in found["username"]["Popular"]


def test_the_forms_have_every_tag(client, post, admin):
    add(post, "pve1", tags=["rack", "storage/zfs"])
    for url in ("/docs/form", "/assets/form?kind=vm"):
        html = client.get(url).get_data(as_text=True)
        assert 'id="choices-tags"' in html and 'value="storage/zfs"' in html


@pytest.mark.parametrize(
    ("line", "row"),
    [
        ("1: router", ("1", "router")),
        ("10.0.20.5: pve1", ("10.0.20.5", "pve1")),
        ("fd00::5: pve1: bond", ("fd00::5", "pve1: bond")),
        ("Port 1: router", ("", "Port 1: router")),
        ("spare", ("", "spare")),
    ],
)
def test_a_map_line_as_a_row_and_back(line, row):
    (found,) = maps.parse(line)
    assert tuple(found.values()) == row
    assert maps.compose([found]) == line


def test_a_port_map_is_saved_as_text(client, post, admin):
    rows = [{"at": "1", "to": "router"}, {"at": "2", "to": ""}, {"at": "3 - 4:", "to": "pve1"}]
    asset = add(post, "sw", "switch", details={"portmap": rows})
    assert "1: router\n3-4: pve1" in client.get(f"/assets/{asset}?partial=1").get_data(as_text=True)


def test_lines_an_older_version_kept_stay_apart(client, post, admin):
    ups = add(post, "ups", "ups", details={"powers": "pve1\ntank"})
    assert "pve1, tank" in client.get(f"/assets/{ups}").get_data(as_text=True)
