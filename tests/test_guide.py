"""The setup guide: its steps, what each offers, and when it is out of the way."""

import re

import pytest

from punchdown.models import User, db

from .conftest import add, write

STEPS = ["basics", "bring", "hardware", "software", "documents", "find"]


@pytest.fixture()
def html(client, admin):
    def get(step=""):
        resp = client.get(f"/start{step and '/' + step}")
        assert resp.status_code == 200
        return resp.get_data(as_text=True)

    return get


def in_sidebar(client) -> bool:
    return "<span>Setup guide</span>" in client.get("/docs").get_data(as_text=True)


@pytest.mark.parametrize("step", STEPS)
def test_each_step_leads_to_the_next(html, step):
    page, at = html(step), STEPS.index(step)
    assert re.findall(r'aria-current="step"><a href="/start/(\w+)"', page) == [step]
    foot = page.partition('class="guide-foot"')[2]
    links = re.findall(r'href="/start/(\w+)">(Back|Next)', foot)
    around = [(STEPS[at - 1], "Back")] if at else []
    assert links == around + ([(STEPS[at + 1], "Next")] if at < len(STEPS) - 1 else [])
    assert ("Finish" in foot, "Skip the guide" in foot) == (step == "find", step != "find")


def test_it_waits_in_the_sidebar_until_it_is_finished(client, csrf, admin):
    assert in_sidebar(client)
    resp = client.post("/start", data={"_csrf": csrf})
    assert resp.status_code == 302 and resp.headers["Location"] == "/"
    assert not in_sidebar(client)
    # Settings > About still leads to it.
    assert "Close the guide" in client.get("/start").get_data(as_text=True)


def test_who_can_go_through_it(app, client, second_user):
    other, token = second_user
    assert other.get("/start").status_code == 403
    assert other.post("/start", data={"_csrf": token}).status_code == 403
    with app.app_context():
        User.query.filter_by(username="other@example.com").one().role = "editor"
        db.session.commit()
    page = other.get("/start").get_data(as_text=True)
    assert 'href="/start/hardware">Next' in page and "/start/bring" not in page
    assert other.get("/start/bring").status_code == 404
    # Finishing it for oneself leaves it to the admin.
    assert not in_sidebar(other)
    other.post("/start", data={"_csrf": token})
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
    assert "The next one is PD-1007" in page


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
