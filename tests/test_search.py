"""Search: what each thing typed finds, how it is ranked and narrowed, the
search page, and the suggestions typed ahead of a link, a tag or a subject."""

from datetime import timedelta

import pytest

from punchdown import search
from punchdown.library import Document
from punchdown.models import db, utcnow
from punchdown.query import days, parse

from .conftest import add, write


@pytest.fixture()
def library(app, post, admin):
    pve1 = add(
        post,
        "pve1",
        details={"maker": "Dell", "serial": "7XK2JD2"},
        interfaces=[{"ip": "10.0.1.5", "mac": "d0:94:66:4a:1b:20"}],
        credentials=[{"label": "iDRAC", "username": "ipmiuser", "password": "hunter2"}],
        tags=["rack"],
    )
    tank = add(post, "tank", "nas", tags=["rack", "storage"])
    add(post, "Jellyfin", "service", host_id=pve1)
    write(
        post,
        "Restore a backup",
        "Find it, then `qm stop 105`. Nothing else.",
        assets=[pve1],
        tags=["runbook"],
    )
    write(post, "Backup schedule", "The zfs send runs nightly to [[tank]].", tags=["backup/zfs"])
    write(post, "Fans", "They are loud. zfs, and later send. #noise", assets=[pve1, tank])
    write(post, "Loose <b>notes</b>", "Proxmox & friends")
    with app.app_context():
        old = Document.query.filter_by(title="Fans").one()
        old.updated_at = utcnow() - timedelta(days=30)
        old.pinned = True
        db.session.commit()
    return {"pve1": pve1, "tank": tank}


def find(app, typed: str) -> list[str]:
    with app.app_context():
        return [hit.record.title for hit in search.run(parse(typed), 50).hits]


@pytest.mark.parametrize(
    "typed, found",
    [
        ("backup", {"Restore a backup", "Backup schedule"}),
        ("backups", {"Restore a backup", "Backup schedule"}),  # stemmed
        ("sched", {"Backup schedule"}),  # the start of a word
        ("chedul", {"Backup schedule"}),  # the middle, when nothing else matches
        ("7xk2jd2", {"pve1"}),
        ("d0:94:66", {"pve1"}),
        ("10.0.1.5", {"pve1"}),
        ("dell", {"pve1"}),
        ("idrac", {"pve1"}),
        ("restore pve1", {"Restore a backup"}),  # attached to it, never named in it
        ('"zfs send"', {"Backup schedule"}),
        ("zfs send", {"Backup schedule", "Fans"}),
        ("backup -schedule", {"Restore a backup"}),
        ("zfs -title:fans", {"Backup schedule"}),
        ("tag:rack", {"pve1", "tank"}),
        ("#backup", {"Backup schedule"}),  # nested in it
        ("-tag:rack type:hardware", set()),
        ("on:pve1", {"Restore a backup", "Fans", "pve1", "Jellyfin"}),
        ("on:PVE1 type:document -tag:noise", {"Restore a backup"}),
        ("kind:nas", {"tank"}),
        ("kind:nonsense", set()),
        ("type:software", {"Jellyfin"}),
        ("type:nonsense", set()),
        ("title:backup", {"Restore a backup", "Backup schedule"}),
        ("is:pinned", {"Fans"}),
        ("is:loose type:doc", {"Backup schedule", "Loose <b>notes</b>"}),
        ("is:untagged type:doc", {"Loose <b>notes</b>"}),
        ("is:nonsense", set()),
        ("edited:7d type:doc", {"Restore a backup", "Backup schedule", "Loose <b>notes</b>"}),
        ("edited:soon", set()),
        ("hunter2", set()),
        ("ipmiuser", set()),
        ("100%", set()),
        ('"', set()),
    ],
)
def test_what_is_found(app, library, typed, found):
    assert set(find(app, typed)) == found


def test_a_title_outranks_a_mention(app, post, library):
    write(post, "Zfs", "short")
    assert find(app, "zfs")[0] == "Zfs"


def test_without_words_the_last_edited_is_first(app, library):
    assert find(app, "type:document")[-1] == "Fans"


def test_the_trash_is_not_searched(app, post, library):
    post(f"/records/asset/{library['tank']}/delete")
    assert "tank" not in find(app, "tank")
    post(f"/records/asset/{library['tank']}/restore")
    assert "tank" in find(app, "tank")


def test_a_new_name_is_found_on_what_is_about_it(app, post, library):
    post(f"/assets/{library['pve1']}", {"name": "hypnos"})
    assert "Restore a backup" in find(app, "hypnos") and "Restore a backup" not in find(app, "pve1")


# ———— The page ————


def page(client, typed: str, **more) -> str:
    resp = client.get("/search", query_string={"q": typed, "partial": 1, **more})
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_results_mark_what_matched(client, library):
    html = page(client, "zfs")
    assert "<mark>zfs</mark> send runs nightly" in html
    html = page(client, "loose")
    assert "<mark>Loose</mark> &lt;b&gt;notes&lt;/b&gt;" in html  # the record's own text stays text
    assert "Proxmox &amp; friends" in html


def test_narrowing(client, library):
    html = page(client, "rack")
    assert "Kind" in html and "kind:nas" in html and "tag:storage" in html
    html = page(client, "tag:rack kind:nas")
    assert 'class="facet is-active"' in html
    html = page(client, "backup on:pve1")
    assert "on:pve1" in html and "Restore a" in html


def test_nothing_found(client, library):
    assert "backup" in page(client, "bakcup")  # did you mean
    assert "Did you mean" not in page(client, "xqzzyw")


def test_before_anything_is_typed(client, library):
    html = page(client, "")
    assert "Edited last" in html and "What you can type" in html and "tag:backup" in html


def test_results_are_paged(client, post, library):
    post("/admin/instance", {"items_per_page": 10})
    for n in range(12):
        write(post, f"Paged {n}")
    assert 'data-page="2"' in page(client, "paged")
    assert "load-more" not in page(client, "paged", page=2)


# ———— Reading a query ————


def test_adding_and_taking_away():
    query = parse("backup kind:nas tag:rack")
    assert query.adding("kind:server") == "backup tag:rack kind:server"
    assert query.adding("tag:zfs") == "backup kind:nas tag:rack tag:zfs"
    assert query.without("TAG:rack") == "backup kind:nas"
    assert "kind:NAS" in query and "tag:zfs" not in query
    assert parse("  ").empty and parse("- ... ").empty


@pytest.mark.parametrize("text, count", [("7d", 7), ("2w", 14), ("1M", 30), ("1y", 365), ("x", None)])
def test_ages(text, count):
    assert days(text) == count


# ———— Suggestions ————


def suggest(client, what: str, typed: str = "") -> list[dict]:
    return client.get(f"/suggest/{what}", query_string={"q": typed}).get_json()["found"]


def test_suggestions(client, post, library):
    assert [row["label"] for row in suggest(client, "tag", "st")] == ["storage"]
    assert "rack" in [row["label"] for row in suggest(client, "tag")]
    assert suggest(client, "asset", "pve") == [
        {"value": library["pve1"], "label": "pve1", "hint": "Server", "icon": "kind-server"}
    ]
    write(post, "My backup")
    ranked = [row["label"] for row in suggest(client, "document", "backup")]
    assert ranked == ["Backup schedule", "My backup", "Restore a backup"]
    assert len(suggest(client, "document")) == 5
    assert suggest(client, "nonsense") == []


def test_a_link_is_written_so_it_finds_what_was_chosen(client, post, library):
    assert suggest(client, "link", "tank")[0]["value"] == "[[tank]]"
    taken = write(post, "tank")
    values = {row["hint"]: row["value"] for row in suggest(client, "link", "tank")}
    assert values == {"Document": "[[tank]]", "NAS": f"[tank](/assets/{library['tank']})"}
    odd = write(post, "A [b] title")
    assert suggest(client, "link", "A [b")[0]["value"] == rf"[A \[b\] title](/docs/{odd})"
    assert taken
