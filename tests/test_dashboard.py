"""The dashboard: what runs where, what is new, what is due and what nothing
is written about."""

import re
from datetime import timedelta

import pytest

from punchdown.models import utcnow

from .conftest import add, write


def dashboard(client) -> str:
    resp = client.get("/")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def part(page: str, title: str) -> str:
    """One section of the page, by its heading; nothing when it isn't there."""
    return page.partition(f">{title}</h2>")[2].partition("</section>")[0]


def names(section: str) -> list[str]:
    return re.findall(r'class="card-link" href="[^"]*">([^<]*)<', section)


def in_days(days: int) -> str:
    return (utcnow().date() + timedelta(days=days)).isoformat()


def test_a_library_in_one_sentence(client, post, admin):
    add(post, "pve1")
    add(post, "Jellyfin", "service")
    add(post, "Immich", "service")
    text = re.sub(r"<[^>]*>|\s+", " ", dashboard(client))
    assert "Welcome back" in text
    assert re.search(r"1 piece of hardware ?, 2 of software and no documents ?\.", re.sub(r"\s+", " ", text))


def test_what_runs_where(client, post, admin):
    quiet, busy = add(post, "alpha"), add(post, "beta")
    add(post, "Alone")
    vm = add(post, "docker", "vm", host_id=busy)
    add(post, "Jellyfin", "service", host_id=busy)
    add(post, "Caddy", "service", host_id=quiet)
    gone = add(post, "Gone", "service", host_id=quiet)
    post(f"/records/asset/{gone}/delete")
    hosts = part(dashboard(client), "Servers and apps")
    assert names(hosts) == ["beta", "alpha"]  # the one with the most first
    assert re.findall(r'class="guest" href="([^"]*)" title="(\w+)"', hosts)[0] == (f"/assets/{vm}", "docker")
    assert "Jellyfin" in hosts and "Caddy" in hosts and "Gone" not in hosts and "Alone" not in hosts


def test_more_hosts_and_guests_than_there_is_room_for(client, post, admin):
    for number in range(8):
        host = add(post, f"host{number}")
        for guest in range(21 if number == 0 else 1):
            add(post, f"app{number}-{guest}", "service", host_id=host)
    hosts = part(dashboard(client), "Servers and apps")
    assert names(hosts) == [f"host{n}" for n in range(6)]
    assert '<span class="guest">+2</span>' in hosts and hosts.count('title="app0-') == 19
    rest = hosts.partition("Not matched")[2]
    assert "2 more that run something" in rest
    assert re.findall(r'class="guest" href="[^"]*" title="(\w+)"', rest) == ["host6", "host7"]


def test_nothing_runs_on_anything(client, post, admin):
    add(post, "pve1")
    assert "Servers and apps" not in dashboard(client)


def test_what_changed_lately(client, post, admin):
    first = add(post, "pve1")
    for number in range(8):
        write(post, f"Note {number}", assets=[first])
    post(f"/assets/{first}", {"name": "pve1", "kind": "server", "version": 1, "notes": "New"})
    recent = part(dashboard(client), "Recent updates")
    assert names(recent) == ["pve1", *(f"Note {n}" for n in range(7, 0, -1))]
    assert f'href="/assets/{first}"' in recent


@pytest.mark.parametrize(
    "days, said",
    [
        (-31, None),
        (-3, "3 days ago"),
        (-1, "yesterday"),
        (0, "today"),
        (1, "tomorrow"),
        (60, "in 60 days"),
        (61, None),
    ],
)
def test_a_date_that_is_near(client, post, admin, days, said):
    add(post, "pve1", details={"warranty": in_days(days)})
    due = part(dashboard(client), "Coming up")
    if said is None:
        assert not due
    else:
        assert f"<small>Warranty ends {said}</small>" in due and ("is-past" in due) is (days < 0)


def test_the_nearest_date_is_first_and_what_is_retired_has_none(client, post, admin):
    add(post, "Later", details={"warranty": in_days(20)})
    add(post, "Sooner", "certificate", details={"expires": in_days(5)})
    add(post, "Old", details={"warranty": in_days(5), "status": "Retired"})
    page = dashboard(client)
    assert re.findall(r"<span>(\w+)<small>", part(page, "Coming up")) == ["Sooner", "Later"]
    assert "Old<small>" not in part(page, "Nothing written yet")


def test_a_date_an_import_brought_as_words(client, post, admin, app):
    from punchdown.library import Asset, db

    asset = add(post, "pve1", details={"warranty": in_days(5)})
    with app.app_context():
        db.session.get(Asset, asset).details = {"warranty": "next spring"}
        db.session.commit()
    assert "Coming up" not in dashboard(client)


def test_what_nothing_is_written_about(client, post, second_user):
    host, written = add(post, "pve1"), add(post, "nas", "nas")
    add(post, "Jellyfin", "service", host_id=host)
    add(post, "core-sw", "switch")
    write(post, "The NAS", assets=[written])
    waiting = part(dashboard(client), "Nothing written yet")
    assert re.findall(r"<span>([\w-]+)<small>([^<]*)<", waiting) == [
        ("pve1", "Runs 1 thing"),
        ("core-sw", "Switch"),
    ]
    assert f'data-panel="/docs/form?asset={host}"' in waiting
    assert "Nothing written yet" not in dashboard(second_user[0])  # who only reads can't write it


def test_a_deleted_document_no_longer_counts(client, post, admin):
    host = add(post, "pve1")
    document = write(post, "About it", assets=[host])
    assert "Nothing written yet" not in dashboard(client)
    post(f"/records/document/{document}/delete")
    assert "pve1" in part(dashboard(client), "Nothing written yet")
