"""What connects records: links in a text and what they become when a record
is renamed, tags given and written, renaming a tag, and the trash."""

import re
from datetime import timedelta

import pytest

from punchdown import links, saving, tagging, worker
from punchdown.library import Asset, Document, Link, Tag
from punchdown.models import db, utcnow

from .conftest import add, write


def body(app, document: int) -> str:
    with app.app_context():
        return db.session.get(Document, document).body


def linked_from(client, url: str) -> str:
    return client.get(url).get_data(as_text=True).partition("Linked from")[2].partition("</section>")[0]


# ———— Links ————


def test_renaming_takes_the_links_along(app, client, post, admin):
    server = add(post, "pve1", notes="I am [[pve1]].")
    text = "[[PVE1]], [[pve1#Disks|its disks]], [[other]] and `[[pve1]]`"
    document = write(post, "About", text)
    notes = add(post, "vm", "vm", notes="On [[pve1]]")
    post(f"/assets/{server}", {"name": "hypnos", "notes": "I am [[pve1]]."})
    assert body(app, document) == "[[hypnos]], [[hypnos#Disks|its disks]], [[other]] and `[[pve1]]`"
    with app.app_context():
        assert db.session.get(Asset, notes).notes == "On [[hypnos]]"
    assert "About" in linked_from(client, f"/assets/{server}")


def test_a_link_with_words_of_its_own_in_a_table(app, client, post, admin):
    server = add(post, "pve1")
    table = "| Where |\n| --- |\n| [[pve1\\|the server]] |"
    document = write(post, "Map", table)
    assert "Map" in linked_from(client, f"/assets/{server}")
    assert ">the server</a></td>" in client.get(f"/docs/{document}").get_data(as_text=True)
    post(f"/assets/{server}", {"name": "pve2"})
    assert body(app, document) == table.replace("pve1", "pve2")


def test_a_name_another_record_has_keeps_its_links(app, post, admin):
    add(post, "tank", "nas")
    second = write(post, "tank")
    document = write(post, "About", "[[tank]]")
    post(f"/docs/{second}", {"title": "Fish tank"})
    assert body(app, document) == "[[tank]]"


def test_a_link_by_address(client, post, admin):
    first = add(post, "tank", "nas")
    write(post, "tank", "x")
    write(
        post,
        "By address",
        f"[the NAS](/assets/{first}#s-notes) and [far](https://example.com/assets/{first})",
    )
    write(post, "By name", "[[tank]]")
    found = linked_from(client, f"/assets/{first}")
    assert "By address" in found and "By name" not in found


def test_a_link_nobody_has_written_yet(client, post, admin):
    document = write(post, "Plan", "[[Someday]]")
    page = client.get(f"/docs/{document}").get_data(as_text=True)
    assert 'class="wikilink is-missing"' in page
    later = write(post, "Someday")
    assert "Plan" in linked_from(client, f"/docs/{later}")
    assert "is-missing" not in client.get(f"/docs/{document}").get_data(as_text=True)


def test_text_around_code_is_changed_and_code_is_not():
    text = "a\n```\na\n```\na `a` a"
    assert links.outside_code(text, str.upper) == "A\n```\na\n```\nA `a` A"


# ———— Tags ————


@pytest.mark.parametrize(
    "raw, name",
    [
        ("Back up", "back-up"),
        ("#Network/VLAN 30/", "network/vlan-30"),
        ("--x--", "x"),
        ("123", ""),
        ("//", ""),
        ("café", "café"),
    ],
)
def test_a_tag_as_it_is_stored(raw, name):
    assert tagging.clean(raw) == name


def test_tags_written_in_a_text():
    text = (
        "#one (#two) issue #42, https://x.y/#three, a#four, `#five`\n```\n#six\n```\n#net/vlan. #" + "x" * 90
    )
    assert tagging.inline(text) == {"one", "two", "net/vlan"}


def test_a_written_tag_goes_with_its_words(app, client, post, admin):
    document = write(post, "Note", "#gone #kept", tags=["kept"])
    post(f"/docs/{document}", {"title": "Note", "body": "", "tags": ["kept"]})
    with app.app_context():
        assert [tag.name for tag in Tag.query] == ["kept"]


def test_the_tag_pages(client, post, admin):
    add(post, "sw-core", "switch", tags=["network/vlan", "rack"])
    write(post, "VLANs", "x", tags=["network/vlan", "how-to"])
    write(post, "Wi-Fi", "x", tags=["network"])
    listed = client.get("/tags").get_data(as_text=True)
    assert "network" in listed and 'href="/tags/network/vlan"' in listed
    page = client.get("/tags/network").get_data(as_text=True)
    assert all(name in page for name in ("sw-core", "VLANs", "Wi-Fi", "how-to"))
    pane = client.get("/tags/network?with=rack&partial=1").get_data(as_text=True)
    assert "sw-core" in pane and "VLANs" not in pane
    assert "Rename" in client.get("/tags/network/vlan").get_data(as_text=True)
    assert client.get("/tags/none").status_code == 404


def test_no_tags_yet(client, admin):
    assert client.get("/tags").status_code == 200


def test_renaming_a_tag_everywhere(app, client, post, admin):
    document = write(post, "Note", "#net and #net/vlan, not #network or `#net`", tags=["net/wifi"])
    add(post, "sw", "switch", tags=["net", "rack"])
    assert post("/tags/rename", {"name": "net", "new": "Home Net"}).get_json() == {
        "ok": True,
        "name": "home-net",
        "count": 2,
    }
    assert body(app, document) == "#home-net and #home-net/vlan, not #network or `#net`"
    with app.app_context():
        names = {tag.name for tag in Tag.query}
        assert names == {"home-net", "home-net/vlan", "home-net/wifi", "network", "rack"}
    assert "Note" in client.get("/search?q=tag:home-net").get_data(as_text=True)


@pytest.mark.parametrize("new", ["", "12", "x" * 81, None])
def test_a_bad_new_name(post, admin, new):
    write(post, "Note", tags=["old"])
    assert post("/tags/rename", {"name": "old", "new": new}).status_code == 400


def test_deleting_a_tag_leaves_its_words(app, post, admin):
    document = write(post, "Note", "About #noise.", tags=["noise", "other"])
    assert post("/tags/delete", {"name": "noise"}).get_json() == {"ok": True, "count": 1}
    assert body(app, document) == "About noise."
    with app.app_context():
        assert [tag.name for tag in Tag.query] == ["other"]


# ———— Pins and the trash ————


def test_pinning_shows_in_the_sidebar(client, post, admin):
    server = add(post, "pve1")
    assert post(f"/records/asset/{server}/pin", {"pinned": True}).get_json() == {"ok": True, "pinned": True}
    assert 'id="sidebar-section-pinned"' in client.get("/tags").get_data(as_text=True)
    post(f"/records/asset/{server}/pin", {})
    assert 'id="sidebar-section-pinned"' not in client.get("/tags").get_data(as_text=True)


def test_the_trash(app, client, post, admin):
    server = add(post, "pve1", tags=["rack"])
    document = write(post, "About it", assets=[server])
    post(f"/records/asset/{server}/delete")
    post(f"/records/document/{document}/delete")
    assert client.get(f"/assets/{server}").status_code == 404
    assert post(f"/records/asset/{server}/delete").status_code == 404
    assert post(f"/records/nonsense/{server}/delete").status_code == 404
    listed = client.get("/trash").get_data(as_text=True)
    assert "pve1" in listed and "About it" in listed
    post(f"/records/asset/{server}/restore")
    assert client.get(f"/assets/{server}").status_code == 200
    assert post(f"/records/asset/{server}/purge").status_code == 404  # only from the trash
    post(f"/records/document/{document}/purge")
    assert post("/trash/empty").get_json() == {"ok": True, "count": 0}
    post(f"/records/asset/{server}/delete")
    assert post("/trash/empty").get_json() == {"ok": True, "count": 1}
    with app.app_context():
        assert (Asset.query.count(), Document.query.count(), Tag.query.count()) == (0, 0, 0)
    assert "pve1" not in client.get("/trash").get_data(as_text=True)


def test_the_worker_empties_what_is_a_month_old(app, post, admin):
    old, new = write(post, "Old", "[[x]]"), write(post, "New")
    with app.app_context():
        for document, age in ((old, 31), (new, 29)):
            db.session.get(Document, document).deleted_at = utcnow() - timedelta(days=age)
        db.session.commit()
    worker.run_once(app)
    with app.app_context():
        assert [d.title for d in Document.query] == ["New"] and Link.query.count() == 0
        assert saving.purge_older(29) == 1


def test_the_sidebar_counts(client, post, admin):
    add(post, "pve1")
    add(post, "Jellyfin", "service")
    trashed = write(post, "x")
    post(f"/records/document/{trashed}/delete")
    side = client.get("/").get_data(as_text=True).partition("</aside>")[0]
    counts = re.findall(
        r"<span>(\w+)</span><span class=\"count\">(\d+)</span>", re.sub(r"\s*\n\s*", "", side)
    )
    assert dict(counts) == {"Hardware": "1", "Software": "1", "Trash": "1"}
