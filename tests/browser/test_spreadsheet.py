"""Importing a spreadsheet, in the browser: the panel over the settings
window, from choosing the file to undoing the import."""

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, open_settings, wait_for_reload

LIST = """Name,Type,RAM (MB),Status,Location,Password
pve9,Server,65536,Active,Rack 1,hunter2
box9,Appliance,,Weird,Closet,
"""


def start(page):
    page.goto("/")
    open_settings(page, "import")
    page.get_by_role("button", name="Import a CSV file").click()
    slide = page.locator("#csv-panel")
    expect(slide.get_by_role("heading", name="Choose the file")).to_be_focused()
    return slide


@pytest.fixture()
def slide(page):
    return start(page)


def choose(slide, text=LIST, name="list.csv"):
    slide.get_by_label("CSV file").set_input_files(
        {"name": name, "mimeType": "text/csv", "buffer": text.encode()}
    )
    expect(slide.get_by_role("heading", name="Match the columns")).to_be_visible()


def next_step(slide, heading):
    slide.get_by_role("button", name="Next").click()
    expect(slide.get_by_role("heading", name=heading)).to_be_visible()


def test_from_the_file_to_the_records(page, slide):
    choose(slide)
    expect(slide.get_by_label("RAM (MB) goes into")).to_have_value("f:ram")
    expect(slide.get_by_label("Location goes into")).to_have_value("extra")
    expect(slide.locator('li[data-target="password"]')).to_contain_text("Hidden")
    expect(slide).not_to_contain_text("hunter2")
    expect(slide.get_by_label("Each row is")).to_be_hidden()  # the Type column says
    slide.get_by_role("button", name="Leave out what has no field").click()
    expect(slide.get_by_label("Location goes into")).to_have_value("skip")
    expect(slide.locator("#csv-matched")).to_contain_text("5 of 6 columns matched, 1 left out.")

    next_step(slide, "Say what these mean")
    slide.get_by_label("Appliance").select_option("NAS")
    slide.get_by_label("Weird").select_option("Spare")
    next_step(slide, "Check what it brings")
    expect(slide.locator("#csv-sum")).to_have_text("This adds 2 records.")
    expect(slide.locator(".manage-item", has_text="box9")).to_contain_text("NAS")

    # Back and forth, what was chosen stays.
    slide.get_by_role("button", name="Back", exact=True).click()
    expect(slide.get_by_label("Appliance")).to_have_value("nas")
    next_step(slide, "Check what it brings")
    slide.get_by_role("button", name="Import 2").click()
    expect(slide.locator("#csv-done")).to_have_text("Added 2 records.")
    slide.get_by_role("link", name="See what was added").click()
    expect(page.locator(".row-title", has_text="pve9")).to_be_visible()


def test_undoing_it(page, slide):
    choose(slide, "Name\npve9\n", "servers.csv")
    next_step(slide, "Check what it brings")
    slide.get_by_role("button", name="Import 1").click()
    slide.get_by_role("button", name="Undo the import").click()
    expect(slide.locator("#csv-done")).to_contain_text("in the trash")
    expect(slide.get_by_role("link", name="See what was added")).to_be_hidden()
    wait_for_reload(page, lambda: slide.get_by_role("button", name="Back to Import").click())
    expect(page.locator("#hyprvolt-open")).to_be_visible()
    expect(page.get_by_role("navigation", name="Library").locator(".count")).to_have_count(0)


def test_pasting_cells(slide):
    slide.get_by_role("button", name="Next").click()
    expect(slide.get_by_role("alert")).to_have_text("Choose a file, or paste the cells.")
    slide.get_by_label("Or paste cells").fill("Name\tCPU\tBought\npve9\tXeon\t03/04/2024")
    next_step(slide, "Match the columns")
    expect(slide.get_by_label("Dates such as")).to_be_visible()
    slide.get_by_role("button", name="Next").click()
    expect(slide.get_by_role("alert")).to_have_text("Choose what each row is.")
    # What the rows are decides which fields there are.
    slide.get_by_label("Each row is").select_option("Document")
    expect(slide.get_by_label("CPU goes into").locator("option", has_text="Connected to")).to_have_count(1)
    slide.get_by_label("Each row is").select_option("Server")
    expect(slide.get_by_label("CPU goes into")).to_have_value("f:cpu")
    slide.get_by_label("The first row has the names").uncheck()
    expect(slide.get_by_label("Column 2 goes into")).to_be_visible()


def test_a_column_that_says_what_the_rows_are(slide):
    choose(slide, "Name,What\npve9,Server\n")
    expect(slide.get_by_label("Each row is")).to_be_visible()
    slide.get_by_label("What goes into").select_option("Kind")
    expect(slide.get_by_label("Each row is")).to_be_hidden()
    slide.get_by_label("Name goes into").select_option("Password")
    expect(slide.locator('li[data-target="password"]')).to_contain_text("Hidden")


def test_what_is_here_already(api, page):
    api.asset("pve9")
    slide = start(page)
    choose(slide, "Name,CPU\npve9,Xeon\n", "servers.csv")
    next_step(slide, "Check what it brings")
    expect(slide.get_by_role("button", name="Import", exact=True)).to_be_disabled()
    slide.get_by_label("1 row has the name of something here already").select_option(
        "Fill in what they are missing"
    )
    expect(slide.locator("#csv-sum")).to_have_text("It updates 1 that was here already.")
    slide.get_by_role("button", name="Import 1").click()
    expect(slide.locator("#csv-done")).to_have_text("Updated 1 that was here already.")
    expect(slide.get_by_role("button", name="Undo the import")).to_be_hidden()


def test_going_back_to_the_section_and_from_there(page, slide):
    choose(slide)
    page.keyboard.press("Escape")
    expect(slide).to_be_hidden()
    expect(page.get_by_role("button", name="Import a CSV file")).to_be_focused()
    page.get_by_role("button", name="Import a CSV file").click()  # where it was left
    expect(slide.get_by_role("heading", name="Match the columns")).to_be_visible()
    slide.get_by_role("button", name="Back to Import").click()
    expect(slide).to_be_hidden()
    # The rail works as ever, and the steps are where they were left.
    page.get_by_role("button", name="Import a CSV file").click()
    page.get_by_role("tab", name="Backups").click()
    expect(slide).to_be_hidden()
    expect(page.locator("#settings-section-title")).to_have_text("Backups")
    page.get_by_role("tab", name="Import").click()
    page.get_by_role("button", name="Import a CSV file").click()
    expect(slide.get_by_role("heading", name="Match the columns")).to_be_visible()
    slide.get_by_role("button", name="Close").click()
    expect(page.locator("#settings-modal")).to_be_hidden()
    open_settings(page, "import")
    page.keyboard.press("Escape")
    expect(page.locator("#settings-modal")).to_be_hidden()


def test_closing_the_window_while_it_imports(page, slide):
    choose(slide, "Name\npve9\n", "servers.csv")
    next_step(slide, "Check what it brings")
    held = []
    page.route("**/import/csv", lambda route: held.append(route))
    slide.get_by_role("button", name="Import 1").click()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator("#settings-modal")).to_be_hidden()
    held[0].continue_()
    expect(page.locator(".toast")).to_contain_text("Imported")
    expect(page.get_by_role("navigation", name="Library").locator(".count").first).to_be_visible()


def test_on_a_phone(new_page, api):
    page = new_page(api, viewport=PHONE)
    page.goto("/?settings=import")
    page.get_by_role("button", name="Import a CSV file").click()
    slide = page.locator("#csv-panel")
    choose(slide)
    assert slide.locator(".steps-body").evaluate("b => b.scrollWidth <= b.clientWidth")
    page.keyboard.press("Escape")
    expect(slide).to_be_hidden()
    expect(page.locator("#hyprvolt-open")).to_be_visible()  # not back to the list of sections
