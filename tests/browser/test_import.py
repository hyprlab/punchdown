"""Importing from Hyprvolt, in the browser: the file checked first, what it
brings and leaves out, and then the import itself."""

import pytest
from playwright.sync_api import expect

from ..hyprvolt import KEY_TEXT, backup, export
from .conftest import open_settings


@pytest.fixture()
def import_page(page):
    page.goto("/")
    open_settings(page, "import")
    expect(page.locator("#settings-section-title")).to_have_text("Import")
    return page


def choose(page, name: str, data: bytes):
    page.locator("#settings-modal").get_by_label("File from Hyprvolt").set_input_files(
        {"name": name, "mimeType": "application/octet-stream", "buffer": data}
    )


def test_a_backup(import_page, tmp_path):
    page = import_page
    choose(page, "backup.tar.gz", backup(tmp_path))
    page.get_by_label("Secrets key").fill("not the key")
    page.get_by_role("button", name="Check the file").click()
    expect(page.locator("#import-form [data-error]")).to_contain_text("key")
    page.get_by_label("Secrets key").fill(KEY_TEXT)
    page.get_by_role("button", name="Check the file").click()
    found = page.locator("#import-found")
    expect(found.locator("[data-title]")).to_contain_text("This brings")
    expect(found.locator(".fact", has_text="Servers")).to_be_visible()
    expect(found.locator(".import-left li").first).to_be_visible()
    # Nothing is here yet: that was the check.
    expect(page.get_by_role("navigation", name="Library").locator(".count")).to_have_count(0)
    found.get_by_role("button", name="Import").click()
    expect(found.locator("[data-title]")).to_contain_text("Imported")
    found.get_by_role("link", name="See the library").click()
    expect(page.locator(".row-title", has_text="pve1")).to_be_visible()


def test_a_second_time_brings_nothing(import_page):
    page = import_page
    choose(page, "export.json", export())
    page.get_by_role("button", name="Check the file").click()
    page.get_by_role("button", name="Import", exact=True).click()
    expect(page.get_by_role("link", name="See the library")).to_be_visible()
    choose(page, "export.json", export())
    expect(page.locator("#import-found")).to_be_hidden()
    page.get_by_role("button", name="Check the file").click()
    expect(page.locator("#import-found [data-title]")).to_contain_text("Nothing new in this file.")
    expect(page.get_by_role("button", name="Import", exact=True)).to_be_hidden()


def test_another_kind_of_file(import_page):
    page = import_page
    choose(page, "photo.png", b"\x89PNG")
    page.get_by_role("button", name="Check the file").click()
    expect(page.locator("#import-form [data-error]")).to_be_visible()
    expect(page.locator("#import-found")).to_be_hidden()


def test_closing_the_window_shows_what_was_imported(import_page):
    page = import_page
    choose(page, "export.json", export())
    page.get_by_role("button", name="Check the file").click()
    page.get_by_role("button", name="Import", exact=True).click()
    expect(page.get_by_role("link", name="See the library")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("navigation", name="Library").locator(".count").first).to_be_visible()
    expect(page.locator("#settings-modal")).to_be_hidden()


def test_closing_it_while_importing(import_page):
    """It goes on, and the page says so when it is done."""
    page = import_page
    choose(page, "export.json", export())
    page.get_by_role("button", name="Check the file").click()
    ready = page.get_by_role("button", name="Import", exact=True)
    expect(ready).to_be_visible()
    held = []
    page.route("**/import/hyprvolt", lambda route: held.append(route))
    ready.click()
    page.keyboard.press("Escape")
    expect(page.locator("#settings-modal")).to_be_hidden()
    held[0].continue_()
    expect(page.locator(".toast")).to_contain_text("Imported")
    expect(page.get_by_role("navigation", name="Library").locator(".count").first).to_be_visible()


def test_a_link_to_it(page, server):
    """An address that opens a section. A reload is as it was left."""
    page.goto("/?settings=import")
    expect(page.locator("#import-form")).to_be_visible()
    expect(page).to_have_url(server.url + "/")
    page.keyboard.press("Escape")
    page.reload()
    expect(page.locator("#user-name")).to_be_visible()
    expect(page.locator("#settings-modal")).to_be_hidden()
