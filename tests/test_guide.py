"""The setup guide: its steps, what each offers, and when it is out of the way."""

import re

import pytest

from punchdown.models import User, db

from .conftest import add, write

STEPS = ["basics", "bring", "hardware", "software", "documents", "find"]


@pytest.fixture()
def html(client, admin):
    def get(step):
        resp = client.get(f"/start/{step}")
        assert resp.status_code == 200
        return resp.get_data(as_text=True)

    return get


def in_sidebar(client) -> bool:
    return re.search(r"data-guide>.*Setup guide</span>", client.get("/docs").text) is not None


def rail(client) -> list[str]:
    return re.findall(r'data-guide-step="(\w+)"', client.get("/docs").text)


def test_the_steps(client, html):
    assert rail(client) == STEPS
    for step in STEPS:
        assert re.match(r'\s*<div class="guide" data-title="[A-Z]', html(step))


def test_an_address_for_it(client, admin):
    assert client.get("/start").headers["Location"] == "/?guide=basics"


def test_it_waits_in_the_sidebar_until_it_is_finished(client, post, admin):
    assert in_sidebar(client) and "Skip the guide" in client.get("/docs").text
    assert post("/start").get_json() == {"ok": True}
    assert not in_sidebar(client) and "Close the guide" in client.get("/docs").text


def test_who_can_go_through_it(app, client, second_user):
    other, token = second_user
    assert other.get("/start/basics").status_code == 403
    assert other.post("/start", headers={"X-CSRF": token}).status_code == 403
    assert "guide-modal" not in other.get("/docs").text
    with app.app_context():
        User.query.filter_by(username="other@example.com").one().role = "editor"
        db.session.commit()
    assert rail(other) == [step for step in STEPS if step != "bring"]
    assert other.get("/start/bring").status_code == 404
    # Finishing it for oneself leaves it to the admin.
    assert not in_sidebar(other)
    assert other.post("/start", headers={"X-CSRF": token}).status_code == 200
    assert in_sidebar(client)


def test_a_step_that_is_not_there(client, admin):
    assert client.get("/start/nothing").status_code == 404


def test_adding_software_to_the_newest_host(html, post):
    assert "Runs on</span>" not in html("software")
    first, second = add(post, "pve1"), add(post, "nas", "nas")
    add(post, "switch", "switch")

    def offered(page):
        return set(re.findall(r'data-panel="/assets/form\?kind=service([^"]*)"', page))

    assert offered(html("software")) == {f"&amp;host={second}"}
    assert offered(html(f"software?host={first}")) == {f"&amp;host={first}"}
    assert offered(html("software?host=0")) == {""} == offered(html("software?host=999"))
    # A domain runs on nothing.
    assert 'data-panel="/assets/form?kind=domain"' in html("software")


def test_what_was_added_is_listed(html, post):
    assert "In your library" not in html("hardware")
    for number in range(7):
        add(post, f"server{number}")
    page = html("hardware")
    assert "In your library <span>7</span>" in page and "See all" in page
    assert re.findall(r'class="card-link" href="[^"]*">(\w+)<', page) == [
        f"server{n}" for n in range(6, 0, -1)
    ]


def test_what_is_worth_knowing_is_over_the_form(client, html, post):
    """And not on the step it is opened from."""
    pve = add(post, "pve1")

    def tips(address):
        return re.findall(r"<section>\s*<h5>([^<]+)</h5>", client.get(address).text.replace("&#39;", "'"))

    assert tips("/start/hardware") == tips("/start/software") == []
    assert tips("/assets/form?kind=server") == ["Pick, don't type", "Asset tags", "Sign-ins"]
    assert "The next one is PD-1001" in client.get("/assets/form?kind=server").text
    assert tips("/assets/form?kind=service") == ["Runs on", "Machines in machines", "Icons"]
    assert tips("/assets/form?kind=domain") == ["Icons"]
    assert tips(f"/assets/{pve}/form") == []


def test_writing_about_what_is_there(html, post):
    assert "Server name" in html("documents")
    pve = add(post, "pve1")
    page = html("documents")
    assert "Nothing written about these yet" in page and f'data-panel="/docs/form?asset={pve}"' in page
    assert f'href="/assets/{pve}">pve1</a>. ' in page  # the example has a name of their own
    write(post, "Setting up", assets=[pve])
    page = html("documents")
    assert "Nothing written about these yet" not in page and "Setting up" in page


def test_the_searches_have_a_name_from_the_library(html, post):
    assert 'on:"server name"' in html("find").replace("&#34;", '"')
    add(post, "pve1")
    assert "on:pve1" in html("find")


def test_tiles_says_how_far_it_is(html, post, tiles, connect):
    from .tiles import TOKEN, service

    tiles.services["n"] = service("n", "NAS", "http://10.0.0.9", "10.0.0.9")
    assert "Connect to Tiles</button>" in html("bring")
    post("/admin/tiles/connect", {"link": f"http://tiles.test/#{TOKEN}"})
    assert "Match your services</button>" in html("bring")
    connect({"n": add(post, "Vault", "nas")})
    page = html("bring")
    assert "Connected, 1 service matched." in page and "Match more</button>" in page
