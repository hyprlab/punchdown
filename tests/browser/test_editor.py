"""The Markdown editor: its toolbar and keys, lists, suggestions for links and
tags, and files."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import open_panel

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f000501"
    "01ff7d1e5a5d0000000049454e44ae426082"
)


@pytest.fixture()
def area(page, api):
    api.asset("pve1")
    api.doc("Backups", tags=["storage/zfs"])
    page.reload()
    text = open_panel(page, "n", "document").locator("textarea")
    text.focus()
    return text


def select(area, start: int, end: int):
    area.evaluate("(a, [from, to]) => a.setSelectionRange(from, to)", [start, end])


def test_marks_go_around_the_selection_and_off_again(page, area):
    area.fill("a word here")
    for key, mark in (("b", "**"), ("i", "*"), ("e", "`")):
        select(area, 2, 6)
        page.keyboard.press(f"Control+{key}")
        expect(area).to_have_value(f"a {mark}word{mark} here")
        page.keyboard.press(f"Control+{key}")
        expect(area).to_have_value("a word here")


@pytest.mark.parametrize(
    "tool, text",
    [
        ("Heading", "## line"),
        ("List", "- line"),
        ("Numbered list", "1. line"),
        ("Checklist", "- [ ] line"),
        ("Callout", "> [!NOTE]\n> line"),
        ("Bold", "line****"),
        ("Table", "line\n\n| Name | Value |\n| --- | --- |\n|  |  |\n"),
        ("Link to a record", "line[["),
    ],
)
def test_the_toolbar(page, area, tool, text):
    area.fill("line")
    page.get_by_role("toolbar", name="Formatting").get_by_role("button", name=tool, exact=True).click()
    expect(area).to_have_value(text)
    expect(area).to_be_focused()


def test_what_a_button_wrote_can_be_undone(page, area):
    area.type("line")
    page.get_by_role("button", name="Heading", exact=True).click()
    page.keyboard.press("Control+z")
    expect(area).to_have_value("line")


def test_lists_go_on_by_themselves(page, area):
    area.type("- one\ntwo\n\nplain\n")
    expect(area).to_have_value("- one\n- two\nplain\n")
    area.fill("")
    area.type("- [x] one\ntwo")
    expect(area).to_have_value("- [x] one\n- [ ] two")
    area.fill("")
    area.type("9. one\ntwo")
    expect(area).to_have_value("9. one\n10. two")
    page.keyboard.press("Tab")
    expect(area).to_have_value("9. one\n  10. two")
    page.keyboard.press("Shift+Tab")
    expect(area).to_have_value("9. one\n10. two")


def test_tab_leaves_the_text(page, area):
    area.fill("plain")
    page.keyboard.press("Tab")
    expect(area).not_to_be_focused()


def test_suggestions_for_a_link(page, area):
    area.type("See [[pv")
    picks = page.locator(".suggest .pick")
    expect(picks).to_have_count(1)
    box, field = page.locator(".suggest").bounding_box(), area.bounding_box()
    assert field["x"] < box["x"] < field["x"] + field["width"]
    page.keyboard.press("Enter")
    expect(area).to_have_value("See [[pve1]]")
    area.type(" and [[Back")
    expect(picks).to_have_text([re.compile("Backups")])
    picks.first.click()
    expect(area).to_have_value("See [[pve1]] and [[Backups]]")
    expect(page.locator("#preview a.wikilink, #preview .prose a")).to_have_count(2)


def test_suggestions_for_a_tag(page, area):
    area.type("Kept on #sto")
    expect(page.locator(".suggest .pick")).to_have_text([re.compile("storage/zfs")])
    page.keyboard.press("Tab")
    expect(area).to_have_value("Kept on #storage/zfs ")
    area.type("#sto")
    expect(page.locator(".suggest")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".suggest")).to_have_count(0)
    expect(area).to_be_visible()  # the list's Escape, not the panel's


def test_adding_an_image_and_a_file(page, area):
    page.locator("#editor-file").set_input_files(
        [
            {"name": "rack.png", "mimeType": "image/png", "buffer": PNG},
            {"name": "notes.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7"},
        ]
    )
    expect(area).to_have_value(re.compile(r"!\[rack.*\]\(/files/.+\)\n\[notes\.pdf\]\(/files/.+\)\n"))
    expect(page.locator("#preview img")).to_have_js_property("naturalWidth", 1)


def test_a_file_that_is_refused_says_why(page, area):
    page.route("**/files", lambda route: route.fulfill(status=400, json={"error": "Too large."}))
    page.locator("#editor-file").set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": PNG})
    expect(page.locator("#toast")).to_have_text("Too large.")


@pytest.mark.parametrize("kind", ["paste", "drop"])
def test_pasting_and_dropping_a_file(page, area, kind):
    area.evaluate(
        """(area, [kind, bytes]) => {
          const held = new DataTransfer();
          held.items.add(new File([new Uint8Array(bytes)], "shot.png", { type: "image/png" }));
          const init = { bubbles: true, cancelable: true };
          area.dispatchEvent(kind === "paste" ? new ClipboardEvent("paste", { ...init, clipboardData: held })
                                              : new DragEvent("drop", { ...init, dataTransfer: held }));
        }""",
        [kind, list(PNG)],
    )
    expect(area).to_have_value(re.compile(r"!\[shot.*\]\(/files/.+\)"))
