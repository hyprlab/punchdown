"""An open record, in the content pane: opening it from a card, a link or the
keyboard, the way back, its toggles, delete with Undo, copying the link, and
j and k."""

import re

from playwright.sync_api import expect

from .conftest import PHONE, card, open_record, wait_for_reload


def test_done_and_pin_from_the_topbar(page, api):
    item = api.item("Toggle me")
    page.reload()
    open_record(page, "Toggle me")
    expect(page.locator("#record-view")).to_be_visible()
    expect(page.locator("#record-kicker")).to_have_text("Open")
    page.locator("#record-done").click()
    expect(page.locator("#record-kicker")).to_have_text("Done")
    expect(page.locator("#record-done")).to_have_attribute("title", "Mark as open (d)")
    expect(card(page, "Toggle me")).to_have_class(re.compile(r"\bis-done\b"))
    expect(card(page, "Toggle me").locator(".card-meta")).to_have_text("Done")
    page.keyboard.press("p")
    expect(page.locator("#record-pin")).to_have_class(re.compile(r"\bis-pinned\b"))
    expect(page.locator("#record-pin")).to_have_attribute("title", "Unpin (p)")
    expect(card(page, "Toggle me").locator(".pinbtn")).to_have_class(re.compile(r"\bis-pinned\b"))
    page.keyboard.press("d")
    expect(page.locator("#record-kicker")).to_have_text("Open")
    saved = api.get(f"/items/{item['id']}")["item"]
    assert saved["pinned"] is True and saved["done"] is False


def test_delete_with_undo(new_page, api):
    api.item("Keep me")
    api.item("Doomed", body="Its body", pinned=True)
    page = new_page(api)
    page.goto("/")
    open_record(page, "Doomed")
    page.locator("#record-delete").click()
    expect(page.locator("#record-view")).to_be_hidden()
    expect(page.locator("#records-root")).to_be_visible()
    expect(card(page, "Doomed")).to_have_count(0)
    toast = page.locator("#toast")
    expect(toast).to_contain_text("Record deleted")
    wait_for_reload(page, lambda: toast.get_by_role("button", name="Undo").click())
    expect(page.locator("#toast")).to_have_text("Record restored")
    expect(page.locator(".card-title")).to_have_text(["Doomed", "Keep me"])
    expect(card(page, "Doomed").locator(".pinbtn")).to_have_class(re.compile(r"\bis-pinned\b"))


def test_a_delete_left_alone_stays_deleted(page, api):
    api.item("Gone")
    page.reload()
    open_record(page, "Gone")
    page.locator("#record-delete").click()
    expect(page.locator("#toast")).to_contain_text("Record deleted")
    # An Undo stays 8 seconds.
    expect(page.locator("#toast")).to_be_hidden(timeout=10000)
    page.reload()
    expect(page.locator(".empty-title")).to_have_text("Nothing here yet")


def test_a_record_takes_the_lists_place(page, api, server):
    item = api.item("Readable", body="First paragraph.\n\nSecond paragraph.")
    page.reload()
    card(page, "Readable").click()
    view = page.locator("#record-view")
    expect(view).to_be_visible()
    expect(page.locator("#records-root")).to_be_hidden()
    expect(page.locator("dialog[open]")).to_have_count(0)
    expect(page.locator("#record-title")).to_have_text("Readable")
    expect(page.locator("#record-body p")).to_have_text(["First paragraph.", "Second paragraph."])
    expect(page.locator("#record-meta")).to_contain_text("Created ")
    # The topbar carries the way back and the record's actions, not the list's.
    expect(page.locator("#record-back")).to_have_accessible_name("Back to Open")
    expect(page.locator(".topbar .searchpill")).to_be_hidden()
    expect(page).to_have_url(f"{server.url}/?open={item['id']}")
    page.keyboard.press("Escape")
    expect(view).to_be_hidden()
    expect(page.locator("#records-root")).to_be_visible()
    expect(page).to_have_url(f"{server.url}/")
    card(page, "Readable").focus()
    page.keyboard.press("Enter")
    expect(view).to_be_visible()
    page.locator("#record-back").click()
    expect(view).to_be_hidden()


def test_the_browser_back_button_returns_to_the_list_where_it_was(page, api, server):
    api.items(60)
    page.reload()
    page.mouse.wheel(0, 900)
    page.wait_for_function("window.scrollY >= 900")
    scrolled = page.evaluate("window.scrollY")
    page.locator("[data-item]").nth(30).click()
    expect(page.locator("#record-view")).to_be_visible()
    assert page.evaluate("window.scrollY") == 0
    page.go_back()
    expect(page).to_have_url(f"{server.url}/")
    expect(page.locator("#record-view")).to_be_hidden()
    page.wait_for_function(f"window.scrollY === {scrolled}")
    page.go_forward()
    expect(page.locator("#record-view")).to_be_visible()


def test_a_record_shows_text_as_text(page, api):
    api.item("<b>not bold</b>", body="<img src=x onerror=alert(1)>")
    page.reload()
    page.locator("[data-item]").first.click()
    expect(page.locator("#record-title")).to_have_text("<b>not bold</b>")
    expect(page.locator("#record-body")).to_have_text("<img src=x onerror=alert(1)>")
    expect(page.locator("#record-body img")).to_have_count(0)


def test_a_record_from_a_link(new_page, api, server):
    item = api.item("Linked")
    api.item("Another")
    page = new_page(api)
    page.goto(f"/?open={item['id']}")
    expect(page.locator("#record-view")).to_be_visible()
    expect(page.locator("#records-root")).to_be_hidden()
    expect(page.locator("#record-title")).to_have_text("Linked")
    page.locator("#record-back").click()
    expect(page).to_have_url(f"{server.url}/")
    expect(page.locator(".card-title")).to_have_text(["Another", "Linked"])


def test_a_link_to_a_missing_record_says_so(new_page, api, server):
    page = new_page(api)
    page.goto("/?open=999")
    expect(page.locator("#toast")).to_have_text(re.compile("not found", re.I))
    expect(page.locator("#record-view")).to_be_hidden()
    expect(page.locator(".empty-title")).to_have_text("Nothing here yet")
    expect(page).to_have_url(f"{server.url}/")


def test_copying_the_link(new_page, api, server):
    item = api.item("Share me")
    page = new_page(api, permissions=["clipboard-read", "clipboard-write"])
    page.goto(f"/?open={item['id']}")
    page.locator("#record-copy").click()
    expect(page.locator("#record-copy")).to_have_class(re.compile(r"\bshow-tip\b"))
    assert page.evaluate("navigator.clipboard.readText()") == f"{server.url}/?open={item['id']}"
    expect(page.locator("#record-copy")).not_to_have_class(re.compile(r"\bshow-tip\b"), timeout=3000)


def test_j_and_k_move_through_the_list(page, api, server):
    for title in ("Third", "Second", "First"):
        api.item(title)
    page.reload()
    open_record(page, "First")
    page.keyboard.press("j")
    expect(page.locator("#record-title")).to_have_text("Second")
    page.keyboard.press("j")
    expect(page.locator("#record-title")).to_have_text("Third")
    page.keyboard.press("j")
    expect(page.locator("#record-title")).to_have_text("Third")
    page.keyboard.press("k")
    expect(page.locator("#record-title")).to_have_text("Second")
    page.locator("#record-prev").click()
    expect(page.locator("#record-title")).to_have_text("First")
    page.locator("#record-next").click()
    expect(page.locator("#record-title")).to_have_text("Second")
    # Moving between records is not a step back: one Back reaches the list.
    page.go_back()
    expect(page).to_have_url(f"{server.url}/")
    expect(page.locator("#record-view")).to_be_hidden()


def test_keys_are_ignored_while_typing(page, api):
    page.keyboard.press("n")
    page.fill("#item-title", "")
    page.locator("#item-title").type("nj/")
    expect(page.locator("#item-title")).to_have_value("nj/")
    expect(page.locator("#search-form")).to_be_hidden()


def test_a_toggle_in_list_view_keeps_the_row_in_its_grid(page, api):
    api.item("Row")
    page.goto("/?view=list")
    row = page.locator(".row", has_text="Row")
    open_record(page, "Row")
    page.keyboard.press("d")
    expect(page.locator("#record-kicker")).to_have_text("Done")
    page.keyboard.press("Escape")
    expect(row).to_have_class(re.compile(r"\bis-done\b"))
    expect(row.locator(".new-dot")).to_be_hidden()
    box = row.locator(".row-title").bounding_box()
    open_record(page, "Row")
    page.keyboard.press("d")
    expect(page.locator("#record-kicker")).to_have_text("Open")
    page.keyboard.press("Escape")
    expect(row).not_to_have_class(re.compile(r"\bis-done\b"))
    assert row.locator(".row-title").bounding_box() == box


def test_on_a_phone_the_bar_fits(new_page, api):
    api.item("A record with a title long enough to need the room")
    page = new_page(api, viewport=PHONE)
    page.goto("/")
    page.locator("[data-item]").click()
    expect(page.locator("#record-back")).to_be_visible()
    expect(page.locator("#record-prev")).to_be_hidden()
    expect(page.locator(".topbar-menu")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
    box = page.locator("#record-delete").bounding_box()
    assert box["x"] + box["width"] <= PHONE["width"]
