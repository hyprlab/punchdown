"""Connecting to Tiles, in the browser: the wizard over the settings window,
and the page of what waits. Tiles is a stand-in on a port of its own."""

import re

import pytest
from playwright.sync_api import expect

from ..tiles import FakeTiles, Served, container, service
from .conftest import PHONE, open_settings, wait_for_reload


@pytest.fixture()
def tiles():
    fake = FakeTiles(
        container("p", "Plex", "10.0.0.5", 32400, description="Films"),
        container("s", "Sonarr", "10.0.0.5", 8989),
        service("w", "Karakeep", "https://keep.example.com"),
    )
    with Served(fake) as served:
        fake.link = served.link
        yield fake


@pytest.fixture()
def library(api):
    host = api.asset("docker-vm", "vm", interfaces=[{"ip": "10.0.0.5"}])
    details = {"url": "http://10.0.0.5:32400"}
    return {
        "plex": api.asset("Plex", "service", host_id=host, details=details),
        "links": api.asset("Karakeep", "service", details={"url": "http://10.9.9.9"}),
    }


def slide_of(page):
    page.goto("/")
    open_settings(page, "tiles")
    page.locator("#tiles-open").click()
    return page.locator("#tiles-panel")


def unfold(slide, name):
    toggle = slide.get_by_role("button", name=re.compile(f"^{name}"))
    expect(toggle).to_have_attribute("aria-expanded", "false")
    toggle.click()


def pick(page, button, typed, name):
    """Find something in the popover of a button with the keys alone."""
    button.click()
    expect(page.locator(".picker:popover-open").get_by_label("Find")).to_be_focused()
    page.keyboard.type(typed)
    expect(page.locator(".picker:popover-open .is-current")).to_contain_text(name)
    page.keyboard.press("Enter")
    expect(page.locator(".picker:popover-open")).to_have_count(0)


def forward(slide, button, heading):
    slide.get_by_role("button", name=button, exact=True).click()
    expect(slide.get_by_role("heading", name=heading)).to_be_visible()


@pytest.mark.parametrize("viewport", [None, PHONE])
def test_from_the_link_to_everything_matched(new_page, api, tiles, library, viewport):
    page = new_page(api)
    slide = slide_of(page)
    if viewport:
        page.set_viewport_size(viewport)
    slide.get_by_label("Connection link").fill("http://nowhere")
    slide.get_by_role("button", name="Connect", exact=True).click()
    expect(slide.get_by_role("alert")).to_contain_text("isn't a connection link")
    slide.get_by_label("Connection link").fill(tiles.link)
    forward(slide, "Connect", "Check each match")

    # Each match is looked at before anything goes on.
    expect(slide.locator("#tiles-sum")).to_have_text("2 matched, 1 skipped. 2 matches left to check.")
    expect(slide.get_by_role("button", name="Next")).to_be_disabled()
    groups = [re.compile(f"^{name}") for name in ("Matches", "Weak matches", "Unmatched")]
    expect(slide.locator(".tiles-fold")).to_have_text(groups)
    slide.get_by_label("Plex is right").check()
    expect(slide.get_by_role("button", name="Matches 1 of 1 checked")).to_be_visible()
    expect(slide.get_by_label("Karakeep is right")).to_be_hidden()
    unfold(slide, "Weak matches")
    slide.get_by_label("Karakeep is right").check()
    unfold(slide, "Unmatched")
    slide.get_by_label("Add Sonarr").check()
    expect(slide.locator("#tiles-sum")).to_have_text("2 matched, 1 to add.")
    assert slide.locator(".steps-body").evaluate("b => b.scrollWidth <= b.clientWidth")
    forward(slide, "Next", "Add the rest")
    pick(page, slide.get_by_role("button", name="Sonarr is a"), "docker st", "Docker stack")
    forward(slide, "Next", "Keep in sync")
    expect(slide.get_by_label("When something changes in Punchdown")).to_have_value("ask")
    forward(slide, "Next", "Check what it does")
    expect(slide.locator("#tiles-check-sum")).to_contain_text("2 services matched, 1 record to add")
    forward(slide, "Connect them", "Connected")
    assert [each["name"] for each in api.get("/admin/tiles/review")["assets"]] == ["docker-vm"]

    slide.get_by_role("button", name="Undo what it added").click()
    expect(slide.locator("#tiles-done")).to_contain_text("1 record moved to the trash")


def test_choosing_another_match_frees_the_first(page, tiles, library):
    slide = slide_of(page)
    slide.get_by_label("Connection link").fill(tiles.link)
    page.keyboard.press("Enter")
    unfold(slide, "Unmatched")
    slide.get_by_role("button", name="Sonarr is: Skip").click()
    pop = page.locator("#tiles-records")
    expect(pop.get_by_role("group", name="Matched already")).to_contain_text("With Plex")
    pop.get_by_label("Find").fill("nothing like this")
    expect(pop).to_contain_text("Nothing has that in its name.")
    page.keyboard.press("Escape")
    expect(slide).to_be_visible()
    pick(page, slide.get_by_role("button", name="Sonarr is: Skip"), "plex", "Plex")
    expect(slide.get_by_role("button", name="Plex is: Skip")).to_be_visible()
    expect(slide.locator('[data-service="s"] .tiles-why')).to_contain_text("http://10.0.0.5:32400")
    expect(slide.get_by_label("Add Sonarr")).to_be_checked()
    expect(slide.locator("#tiles-sum")).to_contain_text("1 match left to check")
    page.keyboard.press("Escape")
    expect(slide).to_be_hidden()
    expect(page.locator("#settings-modal")).to_be_visible()


def test_a_group_that_is_right_makes_room_for_the_next(page, api, tiles):
    for at in range(2):
        tiles.services[f"n{at}"] = service(f"n{at}", f"Notes {at}", f"https://notes{at}.example.com")
        api.asset(f"Notes {at}", "service")
    slide = slide_of(page)
    slide.get_by_label("Connection link").fill(tiles.link)
    forward(slide, "Connect", "Check each match")
    expect(slide.get_by_label("Notes 1 is right")).to_be_visible()
    slide.get_by_role("button", name="All 2 are right").click()
    expect(slide.get_by_label("Notes 1 is right")).to_be_hidden()
    expect(slide.get_by_role("button", name="All 2 are right")).to_be_hidden()
    expect(slide.get_by_role("button", name="Weak matches 2 of 2 checked")).to_be_visible()
    expect(slide.get_by_role("button", name="Unmatched 3 of 3 skipped")).to_be_focused()
    expect(slide.get_by_label("Add Sonarr")).to_be_visible()


def test_a_long_group_closes_to_its_name(page, api, tiles):
    for at in range(12):
        tiles.services[f"n{at}"] = service(f"n{at}", f"Notes {at}", f"https://notes{at}.example.com")
    slide = slide_of(page)
    slide.get_by_label("Connection link").fill(tiles.link)
    forward(slide, "Connect", "Check each match")
    toggle = slide.get_by_role("button", name="Unmatched")
    slide.get_by_label("Add Notes 11").check()
    toggle.click()  # its name stayed in view
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_be_in_viewport()


def test_what_matches_nothing_is_skipped_until_it_is_added(new_page, api, tiles):
    for at in range(3):
        tiles.services[f"x{at}"] = service(f"x{at}", f"Extra {at}", f"http://10.0.0.7:{at + 80}")
    page = new_page(api)
    slide = slide_of(page)
    slide.get_by_label("Connection link").fill(tiles.link)
    forward(slide, "Connect", "Check each match")
    said, everything = slide.locator("#tiles-sum"), slide.get_by_label("Add all 6")
    expect(said).to_have_text("0 matched, 6 skipped.")
    everything.check()
    expect(said).to_have_text("0 matched, 6 to add.")
    slide.get_by_label("Add Extra 1").uncheck()
    assert everything.evaluate("box => box.indeterminate")
    expect(slide.get_by_role("button", name="Unmatched 1 of 6 skipped")).to_be_visible()
    everything.check()
    everything.uncheck()
    slide.get_by_label("Add Extra 2").check()
    forward(slide, "Next", "Add the rest")
    expect(slide.locator("#tiles-new li")).to_have_count(1)
    forward(slide, "Next", "Keep in sync")
    forward(slide, "Next", "Check what it does")
    expect(slide.locator("#tiles-check-sum")).to_have_text("0 services matched, 1 record to add, 5 skipped.")


@pytest.fixture()
def connected(api, tiles, library):
    api.post("/admin/tiles/connect", {"link": tiles.link})
    plan = {"matches": {"p": library["plex"]}}
    api.post("/admin/tiles/bring", {"plan": plan, "ways": {"tiles": "ask", "here": "ask"}, "save": True})
    tiles.set("p", url="http://10.0.0.5:32401", description="Films and series")
    api.post("/admin/tiles/sync")


def test_deciding_what_waits(page, tiles, connected):
    page.goto("/")
    page.locator(".nav-primary").get_by_role("link", name="Tiles").click()
    page.wait_for_url("**/tiles")  # and its scripts have run
    address = page.locator(".tiles-change", has_text="Address")
    wait_for_reload(page, lambda: address.get_by_role("button", name="Apply").click())
    expect(address).to_have_count(0)

    purpose = page.locator(".tiles-change", has_text="What it is for")
    purpose.get_by_role("button", name="Edit").click()
    field = purpose.get_by_role("textbox")
    field.fill("")
    purpose.get_by_role("button", name="Use this in both").click()
    expect(purpose.get_by_text("Type what it should be.")).to_be_visible()
    field.fill("Movies")
    wait_for_reload(page, lambda: page.keyboard.press("Enter"))
    assert tiles.services["p"]["fields"]["description"] == "Movies"

    links = page.locator(".row--tiles", has_text="Karakeep").first
    expect(links.get_by_role("button", name="Karakeep is: Same as Karakeep")).to_be_enabled()
    wait_for_reload(page, lambda: links.get_by_role("button", name="Apply").click())
    sonarr = page.locator(".row--tiles", has_text="Sonarr").first
    expect(sonarr.locator(".tiles-about")).to_have_text("http://10.0.0.5:8989")
    wait_for_reload(page, lambda: sonarr.get_by_role("button", name="Skip").click())
    expect(page.get_by_role("heading", name="Nothing waits for you")).to_be_visible()


def test_applying_all_and_removing_from_tiles(page, api, tiles, library, connected):
    page.goto("/tiles")
    wait_for_reload(page, lambda: page.get_by_role("button", name="Apply all 2").click())
    expect(page.locator("#toast")).to_have_text("2 applied")
    api.post(f"/records/asset/{library['plex']}/delete")
    api.post("/admin/tiles/sync")
    page.reload()
    page.get_by_role("button", name="Remove from Tiles").click()
    wait_for_reload(page, lambda: page.locator("#ask-modal").get_by_role("button", name="Remove").click())
    assert "p" not in tiles.services


def test_the_settings_once_it_is_connected(page, tiles, connected):
    page.goto("/")
    open_settings(page, "tiles")
    pane = page.locator('.settings-pane[data-pane="tiles"]')
    pane.get_by_label("When something changes in Tiles").select_option("auto")
    expect(page.locator("#toast")).to_have_text("Saved")
    wait_for_reload(page, lambda: pane.get_by_role("button", name="Sync now").click())
    expect(pane).to_contain_text("Synced now")
    pane.get_by_role("button", name="Match more services").click()
    expect(page.locator("#tiles-matches li")).to_have_count(2)
    page.keyboard.press("Escape")
    pane.get_by_role("button", name="Unlink").click()
    expect(pane.locator("[data-link]")).to_have_count(0)
    pane.get_by_role("button", name="Disconnect").click()
    wait_for_reload(page, lambda: page.locator("#ask-modal").get_by_role("button", name="Disconnect").click())
    expect(pane.get_by_role("button", name="Connect to Tiles")).to_be_visible()
