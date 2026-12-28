"""Importing from Hyprvolt, in the browser: the file checked first, what it
brings and leaves out, and then the import itself."""

import pytest
from playwright.sync_api import expect

from ..hyprvolt import KEY_TEXT, backup, export
from .conftest import open_settings, wait_for_reload


@pytest.fixture()
def slide(page):
    page.goto("/")
    open_settings(page, "import")
    page.get_by_role("button", name="Import from Hyprvolt").click()
    slide = page.locator("#settings-modal #hyprvolt-panel")
    expect(slide).to_be_visible()
    return slide


def check(slide, name: str, data: bytes):
    slide.get_by_label("Backup or JSON export").set_input_files(
        {"name": name, "mimeType": "application/octet-stream", "buffer": data}
    )
    slide.get_by_role("button", name="Next").click()


def ready(slide):
    button = slide.get_by_role("button", name="Import", exact=True)
    expect(button).to_be_enabled()
    return button


def counts(page):
    return page.get_by_role("navigation", name="Library").locator(".count")


def test_a_backup(page, slide, tmp_path):
    key = slide.get_by_label("Secrets key")
    key.fill("not the key")
    check(slide, "backup.tar.gz", backup(tmp_path))
    expect(slide.get_by_role("alert")).to_contain_text("key")
    key.fill(KEY_TEXT)
    key.press("Enter")
    expect(slide.locator("#hyprvolt-sum")).to_have_text("Nothing is saved yet.")
    expect(slide.locator(".fact:visible", has_text="Servers")).to_be_visible()
    expect(slide.locator("#hyprvolt-left li").first).to_be_visible()
    # Nothing is here yet: that was the check.
    expect(counts(page)).to_have_count(0)
    ready(slide).click()
    expect(slide.get_by_role("heading", name="Imported")).to_be_visible()
    expect(key).to_have_value("")
    slide.get_by_role("link", name="See the library").click()
    expect(page.locator(".row-title", has_text="pve1")).to_be_visible()


def test_a_second_time_brings_nothing(page, slide):
    check(slide, "export.json", export())
    ready(slide).click()
    wait_for_reload(page, slide.get_by_role("link", name="See the library").click)
    open_settings(page, "import")
    page.get_by_role("button", name="Import from Hyprvolt").click()
    check(slide, "export.json", export())
    expect(slide.locator("#hyprvolt-sum")).to_contain_text("Nothing new in this file.")
    expect(slide.get_by_role("button", name="Import", exact=True)).to_be_disabled()


def test_another_kind_of_file(slide):
    slide.get_by_role("button", name="Next").click()
    expect(slide.get_by_role("alert")).to_have_text("Choose the file from Hyprvolt.")
    check(slide, "photo.png", b"\x89PNG")
    expect(slide.get_by_role("alert")).not_to_have_text("Choose the file from Hyprvolt.")
    expect(slide.get_by_role("alert")).to_be_visible()
    expect(slide.get_by_role("heading", name="Choose the file")).to_be_visible()


def test_closing_the_window_shows_what_was_imported(page, slide):
    check(slide, "export.json", export())
    ready(slide).click()
    expect(slide.get_by_role("link", name="See the library")).to_be_visible()
    slide.get_by_role("button", name="Close").click()
    expect(counts(page).first).to_be_visible()
    expect(page.locator("#settings-modal")).to_be_hidden()


def test_closing_it_while_importing(page, slide):
    """It goes on, and the page says so when it is done."""
    check(slide, "export.json", export())
    button = ready(slide)
    held = []
    page.route("**/import/hyprvolt", lambda route: held.append(route))
    button.click()
    slide.get_by_role("button", name="Close").click()
    expect(page.locator("#settings-modal")).to_be_hidden()
    held[0].continue_()
    expect(page.locator(".toast")).to_contain_text("Imported")
    expect(counts(page).first).to_be_visible()


def test_a_link_to_it(page, server):
    """An address that opens a section. A reload is as it was left."""
    page.goto("/?settings=import")
    expect(page.locator("#hyprvolt-open")).to_be_visible()
    expect(page).to_have_url(server.url + "/")
    page.keyboard.press("Escape")
    page.reload()
    expect(page.locator("#user-name")).to_be_visible()
    expect(page.locator("#settings-modal")).to_be_hidden()
