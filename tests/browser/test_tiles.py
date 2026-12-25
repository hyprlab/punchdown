"""Connecting to Tiles, in the browser: the wizard over the settings window,
and the page of what waits. Tiles is a stand-in on a port of its own."""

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
    expect(slide.locator("#tiles-sum")).to_have_text("2 of 3 services matched. 2 are left to check.")
    expect(slide.get_by_role("button", name="Next")).to_be_disabled()
    slide.get_by_label("Karakeep is right").check()
    slide.get_by_label("Plex is right").check()
    assert slide.locator(".slideover-body").evaluate("b => b.scrollWidth <= b.clientWidth")
    forward(slide, "Next", "Add the rest")
    slide.get_by_label("Sonarr is a").select_option("Docker stack")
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
    sonarr = slide.get_by_label("Sonarr is", exact=True)
    sonarr.focus()
    sonarr.select_option(str(library["plex"]))
    expect(slide.locator('[data-service="p"] select')).to_have_value("new")
    expect(slide.locator('[data-service="s"] .tiles-why')).to_contain_text("http://10.0.0.5:32400")
    expect(slide.locator("#tiles-sum")).to_contain_text("2 are left to check")
    page.keyboard.press("Escape")
    expect(slide).to_be_hidden()
    expect(page.locator("#settings-modal")).to_be_visible()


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
    expect(links.get_by_label("Karakeep is")).to_have_value("match:3")
    wait_for_reload(page, lambda: links.get_by_role("button", name="Apply").click())
    sonarr = page.locator(".row--tiles", has_text="Sonarr").first
    expect(sonarr.locator(".tiles-about")).to_have_text("http://10.0.0.5:8989")
    wait_for_reload(page, lambda: sonarr.get_by_role("button", name="Leave it out").click())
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
