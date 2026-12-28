"""The setup guide, in the browser: the library filled step by step with the
forms it has everywhere, and Tiles connected without leaving its window."""

import pytest
from playwright.sync_api import expect

from ..hyprvolt import another, export
from ..tiles import FakeTiles, Served, service
from .conftest import PHONE, open_settings, wait_for_reload


def step(page, title):
    expect(page.locator("#guide-title")).to_have_text(title)


def at(page, key, title):
    page.goto(f"/?guide={key}")
    step(page, title)


def onward(page, title):
    page.locator("#guide-next").click()
    step(page, title)


def add(page, field, value):
    """Fill the form that is open, save it, and be back at the step."""
    page.locator(f'#panel [name="{field}"]').fill(value)
    page.locator('#panel [type="submit"]').click()
    expect(page.locator(".guide .row .card-link").first).to_have_text(value)
    expect(page.locator("#panel")).to_be_hidden()


@pytest.mark.parametrize("viewport", [None, PHONE])
def test_filling_a_library(new_page, api, server, viewport):
    page = new_page(api, viewport=viewport)
    at(page, "hardware", "Add your hardware")
    expect(page).to_have_url(server.url + "/")
    page.locator(".guide .kind", has_text="Server").click()
    expect(page.locator("#guide-next")).to_be_hidden()
    expect(page.locator("#panel .guide-tips")).to_contain_text("The next one is PD-1000")
    add(page, "name", "pve1")

    onward(page, "Software and apps")
    page.locator(".guide .kind", has_text="App or service").click()
    expect(page.locator('#panel [data-chips="host_id"] .chipin')).to_have_text("pve1")
    add(page, "name", "Jellyfin")
    # From the list of every kind, it runs there too.
    page.locator(".guide .kind", has_text="Something else").click()
    page.locator("#panel .kind", has_text="Database").click()
    expect(page.locator('#panel [data-chips="host_id"] .chipin')).to_have_text("pve1")
    # Escape goes back to the step, and not out of the window.
    page.keyboard.press("Escape")
    step(page, "Software and apps")

    onward(page, "Document your stuff!")
    page.get_by_role("button", name="Write about pve1").click()
    add(page, "title", "Set up pve1")
    expect(page.locator(".guide")).not_to_contain_text("Nothing written about these yet")

    onward(page, "Setup complete")
    expect(page.locator("#guide-next")).to_have_text("Finish")
    page.locator("#guide-next").click()
    expect(page.locator(".page-title")).to_have_text("Welcome back, Ada")
    expect(page.locator(".host .guest")).to_have_count(1)
    expect(page.locator("#guide-modal")).to_be_hidden()


def test_the_tips_are_for_the_guide_only(page, api):
    page.goto("/hardware")
    page.keyboard.press("a")
    page.locator("#panel .kind", has_text="Server").first.click()
    expect(page.locator('#panel [name="name"]')).to_be_visible()
    expect(page.locator("#panel .guide-tips")).to_be_hidden()


def test_writing_a_document_in_it(page, api):
    """What the form shows beside the page has its place in the window."""
    api.asset("Jellyfin", "service")
    at(page, "documents", "Document your stuff!")
    page.locator(".guide").get_by_role("button", name="New document").click()
    page.locator('#panel [name="title"]').fill("Films")
    page.locator("#panel .editor-flow textarea").first.press_sequentially("Runs [[Jel")
    page.locator("#guide-modal .suggest button").click()
    page.get_by_role("button", name="Preview").click()
    expect(page.locator("#guide-modal .panel-preview .prose")).to_have_text("Runs Jellyfin")
    # A reload brings both back, with what was typed.
    wait_for_reload(page, lambda: page.evaluate("location.reload()"))
    expect(page.locator('#guide-modal [name="title"]')).to_have_value("Films")
    # Another step leaves it, as a draft.
    page.locator('[data-guide-step="hardware"]').click()
    step(page, "Add your hardware")
    expect(page.locator(".toast")).to_contain_text("Kept as a draft")


def test_closing_it(page):
    """The page behind is drawn again with what was added, and has its panel back."""
    at(page, "hardware", "Add your hardware")
    page.locator(".guide .kind", has_text="NAS").click()
    add(page, "name", "vault")
    wait_for_reload(page, lambda: page.keyboard.press("Escape"))
    expect(page.locator("#guide-modal")).to_be_hidden()
    expect(page.locator(".row-title")).to_have_text("vault")
    page.goto("/hardware")
    page.locator("#add-asset").click()
    expect(page.locator(".shell > #panel")).to_be_visible()
    expect(page.locator(".panel-back")).to_be_hidden()


def test_an_icon_and_a_form_closed_with_the_window(page):
    at(page, "hardware", "Add your hardware")
    page.locator(".guide .kind", has_text="NAS").click()
    page.locator("#panel [data-icon-field] .btn").first.click()
    expect(page.locator("#icon-chooser")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#icon-chooser")).to_be_hidden()
    expect(page.locator('#panel [name="name"]')).to_be_visible()
    page.locator("#guide-modal .panel-head").get_by_role("button", name="Close").click()
    expect(page.locator("#guide-modal")).to_be_hidden()
    expect(page.locator("#panel")).to_be_hidden()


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
    at(page, "bring", "Import from outside sources")
    page.get_by_role("button", name="Connect to Tiles").click()
    expect(page.locator("#guide-modal #tiles-panel")).to_be_visible()
    expect(page.locator("#guide-next")).to_be_hidden()
    # Back out of it, and in again.
    page.keyboard.press("Escape")
    expect(page.locator("#tiles-panel")).to_be_hidden()
    expect(page.get_by_role("button", name="Connect to Tiles")).to_be_focused()
    page.keyboard.press("Enter")
    through_tiles(page, tiles)
    page.get_by_role("link", name="Continue").click()
    step(page, "Add your hardware")
    onward(page, "Software and apps")
    expect(page.locator(".guide .row .card-link")).to_have_text("Karakeep")
    page.locator('[data-guide-step="bring"]').click()
    expect(page.locator(".guide-way").first).to_contain_text("Connected, 1 service matched.")


def test_leaving_tiles_half_way(page, tiles):
    at(page, "bring", "Import from outside sources")
    page.get_by_role("button", name="Connect to Tiles").click()
    page.get_by_label("Connection link").fill(tiles.link)
    page.locator("#tiles-next").click()
    expect(page.get_by_label("Add Karakeep")).to_be_visible()
    wait_for_reload(page, page.locator('[data-guide-step="hardware"]').click)
    step(page, "Add your hardware")
    page.locator("#guide-back").click()
    page.get_by_role("button", name="Match your services").click()
    expect(page.get_by_label("Add Karakeep")).to_be_visible()


def test_the_settings_still_have_tiles(page, tiles):
    at(page, "bring", "Import from outside sources")
    page.get_by_role("button", name="Connect to Tiles").click()
    page.locator("#tiles-panel [data-close]").click()
    expect(page.locator("#guide-modal")).to_be_hidden()
    open_settings(page, "tiles")
    page.locator("#tiles-open").click()
    expect(page.locator("#settings-modal #tiles-panel")).to_be_visible()
    expect(page.locator("#tiles-return")).to_have_attribute("aria-label", "Back to Tiles")
    page.keyboard.press("Escape")
    expect(page.locator("#tiles-panel")).to_be_hidden()
    expect(page.locator("#settings-modal")).to_be_visible()


def back_to_import(page):
    page.get_by_role("link", name="Back to Import").click()
    expect(page.locator(".steps-panel:visible")).to_have_count(0)
    step(page, "Import from outside sources")


def import_csv(page, name):
    page.get_by_role("button", name="Import a CSV file").click()
    page.locator("#csv-paste").fill(f"Name,Type\n{name},NAS")
    forward = page.locator("#csv-next")
    forward.click()
    expect(page.get_by_role("heading", name="Match the columns")).to_be_visible()
    forward.click()
    expect(forward).to_have_accessible_name("Import 1")
    forward.click()
    expect(page.locator("#csv-done")).to_have_text("Added 1 record.")


def test_one_spreadsheet_after_another(page):
    at(page, "bring", "Import from outside sources")
    import_csv(page, "nas1")
    back_to_import(page)
    import_csv(page, "nas2")
    # Undone, it still leads back.
    page.get_by_role("button", name="Undo the import").click()
    expect(page.locator("#csv-done")).to_contain_text("in the trash")
    back_to_import(page)
    import_csv(page, "nas3")
    back_to_import(page)
    onward(page, "Add your hardware")
    expect(page.locator(".guide .row .card-link")).to_have_text(["nas3", "nas1"])


def import_hyprvolt(page, data):
    page.get_by_role("button", name="Import from Hyprvolt").click()
    slide = page.locator("#guide-modal #hyprvolt-panel")
    expect(slide.get_by_role("heading", name="Choose the file")).to_be_visible()
    slide.get_by_label("Backup or JSON export").set_input_files(
        {"name": "export.json", "mimeType": "application/json", "buffer": data}
    )
    slide.get_by_role("button", name="Next").click()
    expect(slide.locator("#hyprvolt-sum")).to_have_text("Nothing is saved yet.")
    assert slide.locator(".steps-body").evaluate("b => b.scrollWidth <= b.clientWidth")
    slide.get_by_role("button", name="Import", exact=True).click()


@pytest.mark.parametrize("viewport", [None, PHONE])
def test_one_hyprvolt_after_another(new_page, api, viewport):
    """In the window of the guide, and back at its step for the next."""
    page = new_page(api, viewport=viewport)
    at(page, "bring", "Import from outside sources")
    page.get_by_role("button", name="Import from Hyprvolt").click()
    expect(page.locator("#guide-modal #hyprvolt-panel")).to_be_visible()
    expect(page.locator("#settings-modal")).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator("#hyprvolt-panel")).to_be_hidden()
    step(page, "Import from outside sources")
    import_hyprvolt(page, export())
    back_to_import(page)
    import_hyprvolt(page, another())
    back_to_import(page)
    # Tiles is there to connect next.
    expect(page.get_by_role("button", name="Connect to Tiles")).to_be_visible()
    onward(page, "Add your hardware")
    expect(page.locator(".guide .row .card-link", has_text="pve1")).to_have_count(2)


def test_the_way_back_to_it(page):
    open_settings(page, "about")
    page.get_by_role("button", name="Setup guide").click()
    step(page, "How Punchdown works")
    expect(page.locator("#settings-modal")).to_be_hidden()
    wait_for_reload(page, page.get_by_role("button", name="Close the guide").click)
    expect(page.locator("#guide-modal")).to_be_hidden()
