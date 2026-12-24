"""Search, in the content pane: the topbar's field, and the results in the
list's place."""

import re

from playwright.sync_api import expect

from .conftest import card


def test_opening_and_closing_search(page, server):
    field = page.locator("#search-input")
    expect(page.locator("#search-kbd")).to_have_text("Ctrl K")
    expect(page.locator("#search-form")).to_be_hidden()
    page.keyboard.press("Control+k")
    expect(field).to_be_focused()
    expect(page.locator(".topbar .context-title")).to_be_hidden()
    expect(page.locator("dialog[open]")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator("#search-form")).to_be_hidden()
    expect(page.locator(".topbar .context-title")).to_have_text("Open")
    page.wait_for_function("document.activeElement === document.body")
    page.keyboard.press("/")
    expect(field).to_be_focused()
    page.locator("#search-close").click()
    expect(page.locator("#search-form")).to_be_hidden()
    page.locator("#search-btn").click()
    expect(field).to_be_focused()
    expect(page).to_have_url(f"{server.url}/")


def test_neither_key_reaches_past_an_open_dialog(page):
    page.keyboard.press("n")
    expect(page.locator("#item-modal")).to_be_visible()
    page.locator("#item-title").click()
    page.keyboard.press("Control+k")
    page.locator("#item-modal .modal-head").click()
    page.keyboard.press("/")
    expect(page.locator("#search-form")).to_be_hidden()
    expect(page.locator("#item-modal")).to_be_visible()


def test_results_take_the_lists_place_with_the_match_marked(page, api, server):
    api.item("Groceries", body="milk and eggs")
    api.item("Milkshake")
    api.item("Done thing with milk", done=True)
    api.item("Unrelated")
    page.reload()
    page.keyboard.press("Control+k")
    page.locator("#search-input").fill("m")
    page.wait_for_timeout(300)
    expect(page.locator(".card-title")).to_have_count(3)  # one letter: still the list
    page.locator("#search-input").fill("milk")
    titles = page.locator(".card-title")
    expect(titles).to_have_text(["Done thing with milk", "Milkshake", "Groceries"])
    expect(page).to_have_url(f"{server.url}/?q=milk")
    expect(titles.nth(1).locator("mark")).to_have_text("Milk")
    expect(titles.nth(2).locator("mark")).to_have_count(0)  # matched in the notes
    expect(card(page, "Done thing")).to_have_class(re.compile(r"\bis-done\b"))
    page.keyboard.press("Escape")
    expect(page.locator(".card-title")).to_have_text(["Unrelated", "Milkshake", "Groceries"])
    expect(page).to_have_url(f"{server.url}/")


def test_nothing_matches(page, api):
    api.item("Something")
    page.keyboard.press("Control+k")
    page.locator("#search-input").fill("zzz")
    expect(page.locator(".empty-text")).to_have_text("Nothing matches “zzz”.")


def test_enter_opens_the_first_result_and_back_returns_to_the_results(page, api):
    for title in ("Gamma", "Beta", "Alpha"):
        api.item(title + " term")
    api.item("Other")
    page.reload()
    page.keyboard.press("Control+k")
    page.locator("#search-input").fill("term")
    page.keyboard.press("Enter")
    expect(page.locator("#record-title")).to_have_text("Alpha term")
    expect(page.locator("#record-back")).to_have_text("Search")
    page.keyboard.press("j")
    expect(page.locator("#record-title")).to_have_text("Beta term")
    page.keyboard.press("Escape")
    expect(page.locator("#search-input")).to_have_value("term")
    expect(page.locator(".card-title")).to_have_count(3)
    # Down from the field reaches the results; Enter on one opens it.
    page.locator("#search-input").focus()
    page.keyboard.press("ArrowDown")
    expect(page.locator("[data-item]").first).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#record-title")).to_have_text("Alpha term")


def test_a_result_opens_with_a_click(page, api):
    api.item("One hit")
    api.item("Two hit")
    page.keyboard.press("Control+k")
    page.locator("#search-input").fill("hit")
    expect(page.locator(".card-title")).to_have_count(2)
    card(page, "One hit").click()
    expect(page.locator("#record-title")).to_have_text("One hit")


def test_search_from_an_open_record_returns_to_the_list_first(page, api, server):
    api.item("Reading this")
    page.reload()
    card(page, "Reading this").click()
    expect(page.locator("#record-view")).to_be_visible()
    page.keyboard.press("Control+k")
    expect(page.locator("#record-view")).to_be_hidden()
    expect(page.locator("#search-input")).to_be_focused()
    expect(page).to_have_url(f"{server.url}/")


def test_a_slow_answer_never_replaces_a_newer_one(page, api):
    api.item("apple")
    api.item("apricot")
    slow = []

    def hold_first(route):
        if "q=ap&" in route.request.url and not slow:
            slow.append(route)
            return
        route.continue_()

    page.route(re.compile(r"partial=1"), hold_first)
    page.keyboard.press("Control+k")
    page.locator("#search-input").fill("ap")
    page.wait_for_timeout(300)
    page.locator("#search-input").fill("apr")
    expect(page.locator(".card-title")).to_have_text(["apricot"])
    slow[0].continue_()
    page.wait_for_timeout(300)
    expect(page.locator(".card-title")).to_have_text(["apricot"])


def test_a_link_to_a_search(new_page, api):
    api.item("Linked result")
    api.item("Not this")
    page = new_page(api)
    page.goto("/?q=linked")
    expect(page.locator("#search-input")).to_have_value("linked")
    expect(page.locator(".card-title")).to_have_text(["Linked result"])
