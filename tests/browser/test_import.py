"""Importing from Hyprvolt, in the browser: the file checked first, what it
brings and leaves out, and then the import itself."""

import pytest
from playwright.sync_api import expect

from ..hyprvolt import KEY_TEXT, backup, export


@pytest.fixture()
def import_page(page):
    page.goto("/")
    page.get_by_role("link", name="Import your library").click()
    expect(page.locator("h1.page-title")).to_have_text("Import from Hyprvolt")
    page.wait_for_load_state()
    return page


def choose(page, name: str, data: bytes):
    page.get_by_label("File from Hyprvolt").set_input_files(
        {"name": name, "mimeType": "application/octet-stream", "buffer": data}
    )


def test_a_backup(import_page, tmp_path):
    page = import_page
    choose(page, "backup.tar.gz", backup(tmp_path))
    page.get_by_label("Secrets key").fill("not the key")
    page.get_by_role("button", name="Check the file").click()
    expect(page.locator("[data-error]")).to_contain_text("key")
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
    expect(page.locator("[data-title]")).to_contain_text("Nothing new in this file.")
    expect(page.get_by_role("button", name="Import", exact=True)).to_be_hidden()


def test_another_kind_of_file(import_page):
    page = import_page
    choose(page, "photo.png", b"\x89PNG")
    page.get_by_role("button", name="Check the file").click()
    expect(page.locator("[data-error]")).to_be_visible()
    expect(page.locator("#import-found")).to_be_hidden()
