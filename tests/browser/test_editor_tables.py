"""Tables in the editor: drawn as tables, and changed without their syntax."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import open_panel, wait_for_reload

TEXT = "Who is where.\n\n| Machine | For |\n|:--|--:|\n| [[pve1]] | VMs |\n| nas | Files |\n\nAnd so on."


@pytest.fixture()
def form(page, api):
    """A document with a table in it, open to edit."""
    api.asset("pve1")
    page.goto(f"/docs/{api.doc('Network map', TEXT)}")
    return open_panel(page, "e", "document")


@pytest.fixture()
def blank(page, api):
    page.reload()
    return open_panel(page, "n", "document")


def cell(form, row: int, column: int):
    return form.locator(".editor-table tr").nth(row).locator("textarea").nth(column)


def says(form, text: str):
    expect(form.locator("[name=body]")).to_have_value(text)


def menu(page, form, row: int, column: int, which: str, words: str):
    cell(form, row, column).hover()
    form.get_by_role("button", name=which, exact=True).click()
    page.locator("#table-menu").get_by_role("button", name=words, exact=True).click()


def test_a_table_is_a_table_and_keeps_its_text(page, form):
    expect(form.locator(".editor-table")).to_have_count(1)
    expect(cell(form, 0, 0)).to_have_value("Machine")
    expect(cell(form, 1, 0)).to_have_value("[[pve1]]")
    expect(cell(form, 1, 1)).to_have_css("text-align", "right")
    text = form.get_by_label("Text")
    expect(text.first).to_have_value("Who is where.")
    expect(text.last).to_have_value("And so on.")
    text.last.press("End")
    text.last.type(" Always.")
    says(form, TEXT + " Always.")  # the table as it was written, to the letter


def test_typing_in_a_cell(page, form):
    cell(form, 2, 1).fill("Files | backups")
    cell(form, 2, 1).press("End")
    page.keyboard.press("Shift+Enter")
    page.keyboard.type("Photos")
    table = "| Machine | For |\n| :--- | ---: |\n| [[pve1]] | VMs |\n| nas | Files \\| backups<br>Photos |"
    says(form, f"Who is where.\n\n{table}\n\nAnd so on.")
    expect(page.locator("#preview td").last).to_have_text("Files | backupsPhotos")
    form.locator('[type="submit"]').click()
    expect(page.locator("#pane td").last).to_have_text("Files | backupsPhotos")


def test_links_are_suggested_in_a_cell(page, form):
    cell(form, 2, 0).fill("")
    cell(form, 2, 0).type("[[pv")
    expect(page.locator(".suggest .pick")).to_have_count(1)
    page.keyboard.press("Enter")
    expect(cell(form, 2, 0)).to_have_value("[[pve1]]")
    expect(cell(form, 2, 0)).to_be_focused()


def test_the_keys_of_a_spreadsheet(page, form):
    cell(form, 1, 0).focus()
    page.keyboard.press("Tab")
    expect(cell(form, 1, 1)).to_be_focused()
    page.keyboard.press("Enter")
    expect(cell(form, 2, 1)).to_be_focused()
    page.keyboard.press("Tab")  # on from the last cell to a new row
    expect(form.locator(".editor-table tr")).to_have_count(4)
    expect(cell(form, 3, 0)).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(cell(form, 2, 1)).to_be_focused()
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")  # an empty last row ends it, as in a list
    expect(form.locator(".editor-table tr")).to_have_count(3)
    expect(form.get_by_label("Text").last).to_be_focused()


def test_the_cursor_goes_through_it(page, form):
    first, last = form.get_by_label("Text").first, form.get_by_label("Text").last
    first.press("End")
    for key, row, column in (("ArrowDown", 0, 0), ("ArrowDown", 1, 0), ("ArrowUp", 0, 0)):
        page.keyboard.press(key)
        expect(cell(form, row, column)).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(first).to_be_focused()
    last.focus()
    last.evaluate("area => area.setSelectionRange(0, 0)")
    page.keyboard.press("ArrowLeft")
    expect(cell(form, 2, 1)).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(last).to_be_focused()


def test_rows_and_columns(page, form):
    table = form.locator(".editor-table")
    table.hover()
    form.get_by_role("button", name="Add a column").click()
    page.keyboard.type("Where")
    form.get_by_role("button", name="Add a row").click()
    page.keyboard.type("ups")
    menu(page, form, 3, 0, "Row", "Move up")
    menu(page, form, 0, 1, "Column", "Move right")
    menu(page, form, 0, 1, "Column", "Align center")
    menu(page, form, 1, 0, "Row", "Delete row")
    rows = "| Machine | Where | For |\n| :--- | :---: | ---: |\n| ups |  |  |\n| nas |  | Files |"
    says(form, f"Who is where.\n\n{rows}\n\nAnd so on.")
    menu(page, form, 0, 0, "Column", "Delete column")
    expect(table.locator("tr").first.locator("th")).to_have_count(2)
    menu(page, form, 0, 0, "Row", "Delete table")
    expect(table).to_have_count(0)
    says(form, "Who is where.\n\nAnd so on.")


def test_every_step_can_be_undone(page, form):
    menu(page, form, 1, 0, "Row", "Delete row")
    cell(form, 1, 0).type("2")
    menu(page, form, 1, 0, "Row", "Delete table")
    says(form, "Who is where.\n\nAnd so on.")
    page.keyboard.press("Control+z")
    expect(cell(form, 1, 0)).to_have_value("nas2")
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    says(form, TEXT)
    page.keyboard.press("Control+Shift+z")
    expect(form.locator(".editor-table tr")).to_have_count(2)


def test_one_from_the_toolbar(page, blank):
    text = blank.get_by_label("Text", exact=True)
    text.fill("Ports")
    tool = page.get_by_role("toolbar", name="Formatting")
    tool.get_by_role("button", name="Table").click()
    expect(cell(blank, 0, 0)).to_be_focused()
    expect(tool.get_by_role("button", name="Heading")).to_be_disabled()
    page.keyboard.type("Port")
    page.keyboard.press("Tab")
    page.keyboard.type("For")
    says(blank, "Ports\n\n| Port | For |\n| --- | --- |\n|  |  |")
    expect(page.locator("#preview th")).to_have_text(["Port", "For"])
    text.first.focus()
    expect(tool.get_by_role("button", name="Heading")).to_be_enabled()


def test_one_written_out_becomes_one(page, blank):
    blank.get_by_label("Text", exact=True).focus()
    page.keyboard.type("Ports:\n\n| Port | For |\n| --- | --- |")
    expect(blank.locator(".editor-table")).to_have_count(0)
    page.keyboard.press("Enter")
    expect(cell(blank, 1, 0)).to_be_focused()
    page.keyboard.type("22")
    says(blank, "Ports:\n\n| Port | For |\n| --- | --- |\n| 22 |  |\n")


PASTE = """(area, data) => {
  const held = new DataTransfer();
  Object.entries(data).forEach(([type, text]) => held.setData(type, text));
  area.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: held }));
}"""


def test_cells_from_a_spreadsheet(page, blank):
    text = blank.get_by_label("Text", exact=True)
    text.focus()
    text.evaluate(PASTE, {"text/plain": "Port\tFor\n22\tSSH\n", "text/html": "<table></table>"})
    says(blank, "| Port | For |\n| --- | --- |\n| 22 | SSH |")
    cell(blank, 1, 1).evaluate(PASTE, {"text/plain": "SSH\ttcp\nDNS\tudp"})
    says(blank, "| Port | For |  |\n| --- | --- | --- |\n| 22 | SSH | tcp |\n|  | DNS | udp |")


def test_all_of_a_text_with_a_table(page, form):
    form.get_by_label("Text").last.focus()
    page.keyboard.press("Control+a")
    copied = form.locator(".editor-flow").evaluate(
        """(flow) => {
          const held = new DataTransfer();
          flow.dispatchEvent(new ClipboardEvent("copy", { cancelable: true, clipboardData: held }));
          return held.getData("text/plain");
        }"""
    )
    assert copied == TEXT
    page.keyboard.type("New")
    says(form, "New")
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    says(form, TEXT)


def test_what_is_no_table_stays_text(page, blank):
    code = "```\n| a | b |\n| --- | --- |\n```\n> | a | b |\n> | --- | --- |\n"
    text = blank.get_by_label("Text", exact=True)
    text.fill(code)
    text.type("on")
    expect(blank.locator(".editor-table")).to_have_count(0)
    says(blank, code + "on")


def test_a_draft_brings_its_table_back(page, blank):
    blank.get_by_label("Title").fill("Ports")
    page.get_by_role("button", name="Table", exact=True).click()
    page.keyboard.type("Port")
    page.locator("#panel").get_by_role("button", name="Close").click()
    again = open_panel(page, "n", "document")
    expect(cell(again, 0, 0)).to_have_value("Port")
    expect(page.locator("#toast")).to_contain_text(re.compile("unsaved changes"))


def test_from_a_table_to_its_markdown_and_back(page, form):
    table = form.locator(".editor-table")
    table.hover()
    table.get_by_role("button", name="Show as Markdown").click()
    written = form.get_by_label("Table in Markdown")
    expect(written).to_have_value("| Machine | For |\n|:--|--:|\n| [[pve1]] | VMs |\n| nas | Files |")
    expect(written).to_be_focused()
    says(form, TEXT)
    page.keyboard.press("Control+End")
    page.keyboard.type("\n| ups | Power |")
    says(form, TEXT.replace("| Files |", "| Files |\n| ups | Power |"))
    expect(page.locator("#preview td").last).to_have_text("Power")
    page.keyboard.press("Control+z")
    expect(written).to_be_visible()  # a step back leaves it as it is shown
    page.keyboard.press("Control+Shift+z")
    form.get_by_role("button", name="Show as a table").click()
    expect(cell(form, 3, 1)).to_have_value("Power")
    expect(written).to_have_count(0)


def test_each_table_by_itself(page, api):
    two = f"{TEXT}\n\n| Port |\n| --- |\n| 22 |\n\nEnd."
    page.goto(f"/docs/{api.doc('Two', two)}")
    form = open_panel(page, "e", "document")
    form.locator(".editor-table").nth(1).hover()
    form.get_by_role("button", name="Show as Markdown").nth(1).click()
    written = form.get_by_label("Table in Markdown")
    menu(page, form, 0, 0, "Row", "Delete table")  # the one before it goes
    expect(written).to_have_value("| Port |\n| --- |\n| 22 |")
    written.fill("No table now")
    form.get_by_role("button", name="Show as a table").click()
    expect(form.locator(".editor-table")).to_have_count(0)
    says(form, "Who is where.\n\nAnd so on.\n\nNo table now\n\nEnd.")


def test_a_table_in_the_notes_of_hardware(page, api):
    asset = api.asset("pve1", notes="Bays:\n\n| Bay | Disk |\n| --- | --- |\n| 1 | 8 TB |")
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    cell(form, 1, 1).fill("12 TB")
    form.locator(".editor").get_by_label("Notes", exact=True).first.press("End")
    page.keyboard.type(" as built")
    form.get_by_role("button", name="Table", exact=True).click()
    page.keyboard.type("Fan")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    notes = page.locator(".prose--notes")
    expect(notes.locator("p")).to_have_text("Bays: as built")
    expect(notes.locator("th")).to_have_text(["Fan", "", "Bay", "Disk"])
    expect(notes.locator("td").last).to_have_text("12 TB")
