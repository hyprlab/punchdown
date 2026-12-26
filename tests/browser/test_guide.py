"""The setup guide, in the browser: the library filled step by step with the
forms it has everywhere, and Tiles connected without leaving it."""

import pytest
from playwright.sync_api import expect

from ..tiles import FakeTiles, Served, service
from .conftest import PHONE, open_settings, wait_for_reload


def step(page, title):
    expect(page.locator(".page-title")).to_have_text(title)
    page.wait_for_load_state()  # its scripts have run


def onward(page, title):
    page.get_by_role("link", name="Next", exact=True).click()
    step(page, title)


def add(page, field, value):
    """Fill the form that is open, save it, and be back in the guide."""
    page.locator(f'#panel [name="{field}"]').fill(value)
    wait_for_reload(page, page.locator('#panel [type="submit"]').click)
    expect(page.locator(".guide .row .card-link").first).to_have_text(value)


@pytest.mark.parametrize("viewport", [None, PHONE])
def test_filling_a_library(new_page, api, server, viewport):
    page = new_page(api, viewport=viewport)
    page.goto("/start/hardware")
    page.locator(".guide .kind", has_text="Server").click()
    add(page, "name", "pve1")
    expect(page).to_have_url(server.url + "/start/hardware")

    onward(page, "Add what runs on it")
    page.locator(".guide .kind", has_text="App or service").click()
    expect(page.locator('#panel [data-chips="host_id"] .chipin')).to_have_text("pve1")
    add(page, "name", "Jellyfin")
    # From the panel's own list of kinds, it runs there too.
    page.locator(".guide .kind", has_text="Something else").click()
    page.locator("#panel .kind", has_text="Database").click()
    expect(page.locator('#panel [data-chips="host_id"] .chipin')).to_have_text("pve1")
    page.keyboard.press("Escape")

    onward(page, "Write it down")
    page.get_by_role("button", name="Write about pve1").click()
    add(page, "title", "Set up pve1")
    expect(page.locator(".guide")).not_to_contain_text("Nothing written about these yet")

    onward(page, "Find it again")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Finish").click()
    step(page, "Welcome back, Ada")


@pytest.fixture()
def tiles():
    fake = FakeTiles(service("w", "Karakeep", "https://keep.example.com"))
    with Served(fake) as served:
        fake.link = served.link
        yield fake


def through_tiles(page, tiles):
    """From the link to the end of it, wherever it is."""
    page.get_by_label("Connection link").fill(tiles.link)
    forward = page.locator("#tiles-next")
    forward.click()
    page.get_by_label("Add Karakeep").check()
    for title in ("Add the rest", "Keep in sync", "Check what it does", "Connected"):
        forward.click()
        expect(page.locator("#tiles-panel").get_by_role("heading", name=title, exact=True)).to_be_visible()


def test_connecting_to_tiles(page, tiles):
    page.goto("/start/bring")
    page.get_by_role("button", name="Connect to Tiles").click()
    expect(page.locator("#settings-modal")).to_be_hidden()
    expect(page.locator(".guide-foot")).to_be_hidden()
    # Back out of it, and in again.
    page.get_by_role("button", name="Back to the guide").click()
    expect(page.get_by_role("button", name="Connect to Tiles")).to_be_focused()
    page.keyboard.press("Enter")
    # The settings window over it leaves it as it is.
    open_settings(page, "appearance")
    page.keyboard.press("Escape")
    through_tiles(page, tiles)
    page.get_by_role("link", name="Continue").click()
    step(page, "Add your hardware")
    onward(page, "Add what runs on it")
    expect(page.locator(".guide .row .card-link")).to_have_text("Karakeep")
    page.goto("/start/bring")
    expect(page.locator(".guide-way").first).to_contain_text("Connected, 1 service matched.")


def test_leaving_tiles_half_way(page, tiles):
    page.goto("/start/bring")
    page.get_by_role("button", name="Connect to Tiles").click()
    page.get_by_label("Connection link").fill(tiles.link)
    page.locator("#tiles-next").click()
    expect(page.get_by_label("Add Karakeep")).to_be_visible()
    wait_for_reload(page, page.get_by_role("button", name="Back to the guide").click)
    page.get_by_role("button", name="Match your services").click()
    expect(page.get_by_label("Add Karakeep")).to_be_visible()


def test_the_settings_window_still_has_it(page, tiles):
    """On the guide's own page too, where its steps can be in either place."""
    page.goto("/start/bring")
    page.get_by_role("button", name="Connect to Tiles").click()
    open_settings(page, "tiles")
    page.locator("#tiles-open").click()
    expect(page.locator("#settings-modal #tiles-panel")).to_be_visible()
    expect(page.locator("#tiles-return")).to_have_attribute("aria-label", "Back to Tiles")
    page.keyboard.press("Escape")
    expect(page.locator("#tiles-panel")).to_be_hidden()
    expect(page.locator("#settings-modal")).to_be_visible()


def test_a_spreadsheet(page):
    page.goto("/start/bring")
    page.get_by_role("button", name="Import a CSV file").click()
    page.locator("#csv-paste").fill("Name,Type\nnas1,NAS")
    forward = page.locator("#csv-next")
    forward.click()
    expect(page.get_by_role("heading", name="Match the columns")).to_be_visible()
    forward.click()
    expect(forward).to_have_accessible_name("Import 1")
    forward.click()
    page.get_by_role("link", name="Continue").click()
    step(page, "Add your hardware")
    expect(page.locator(".guide .row .card-link")).to_have_text("nas1")


def test_the_way_back_to_it(page):
    open_settings(page, "about")
    page.get_by_role("link", name="Setup guide").click()
    step(page, "How it fits together")
