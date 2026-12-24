"""Search: the field in the topbar, results in the pane as one types, the
filters that change the query, and the way back."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, card, open_panel


@pytest.fixture()
def library(page, api):
    server = api.asset("pve1", tags=["proxmox"], interfaces=[{"ip": "10.0.20.5"}])
    api.doc("Replace a disk", "Run zpool status first.", assets=[server], tags=["zfs"])
    api.doc("Zpool layout", "Two mirrors.", tags=["zfs"])
    api.doc("Router setup", "Trunks and VLANs.")
    page.goto("/")
    return page


def search(page, text: str):
    page.keyboard.press("Control+k")
    page.keyboard.type(text)


def titles(page):
    return page.locator(".hit-title .card-link")


def test_the_keys_that_reach_it(library):
    page, field = library, library.locator("#search-input")
    for press in ("Control+k", "/"):
        page.keyboard.press(press)
        expect(field).to_be_focused()
        page.keyboard.press("Escape")
        expect(field).not_to_be_focused()
    page.get_by_role("toolbar", name="Tools").get_by_role("button", name="Search").click()
    expect(field).to_be_focused()


def test_not_while_a_dialog_is_open(library):
    page = library
    page.locator(".sidebar-foot").get_by_role("button", name="Settings").click()
    page.keyboard.press("Control+k")
    expect(page.locator("#search-input")).not_to_be_focused()


def test_results_take_the_pane_and_leave_it(library, server):
    page = library
    search(page, "zpool")
    expect(titles(page)).to_have_text(["Zpool layout", "Replace a disk"])
    expect(page).to_have_url(server.url + "/search?q=zpool")
    expect(page).to_have_title("zpool · Punchdown")
    expect(titles(page).first.locator("mark")).to_have_text("Zpool")
    expect(card(page, "Replace a disk").locator(".hit-snippet mark")).to_have_text("zpool")
    page.keyboard.press("Escape")
    expect(page).to_have_url(server.url + "/")
    expect(page.locator(".card-title")).to_have_count(3)
    expect(page.locator("#search-input")).to_have_value("")


def test_clearing_it(library, server):
    page = library
    search(page, "zpool")
    expect(titles(page)).to_have_count(2)
    page.get_by_role("button", name="Clear the search").click()
    expect(page).to_have_url(server.url + "/")
    expect(page.locator("#search-input")).to_be_focused()
    expect(page.locator("#search-clear")).to_be_hidden()


def test_an_address_finds_its_machine(library):
    search(library, "10.0.20")
    expect(titles(library)).to_have_text(["pve1"])


def test_the_arrows_choose_and_enter_opens(library):
    page = library
    search(page, "zpool")
    expect(titles(page)).to_have_count(2)
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(page.locator(".hit.is-current")).to_contain_text("Replace a disk")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(page.locator("h1.page-title")).to_have_text("Zpool layout")
    page.go_back()
    expect(titles(page)).to_have_count(2)
    expect(page.locator("#search-input")).to_have_value("zpool")


def test_narrowing_with_the_filters(library, server):
    page = library
    search(page, "zpool")
    facets = page.locator(".facets")
    facets.get_by_text("pve1").click()
    field = page.locator("#search-input")
    expect(field).to_have_value("zpool on:pve1")
    expect(titles(page)).to_have_text(["Replace a disk"])
    facets.locator(".facet.is-active").click()
    expect(field).to_have_value("zpool")
    expect(titles(page)).to_have_count(2)
    page.get_by_role("navigation", name="Type").get_by_text("Documents").click()
    expect(field).to_have_value(re.compile("zpool .+"))
    page.reload()
    expect(titles(page)).to_have_count(2)


def test_what_can_be_typed(library):
    page = library
    page.goto("/search")
    expect(page.locator(".syntax dt").first).to_be_visible()
    page.locator(".search-start .tag", has_text="zfs").click()
    expect(page.locator("#search-input")).to_have_value("tag:zfs")
    expect(titles(page)).to_have_count(2)


def test_nothing_matches_offers_to_write_it(library):
    page = library
    search(page, "backups")
    expect(page.locator(".empty-title")).to_have_text("No matches")
    page.get_by_role("button", name="Write “backups”").click()
    expect(page.locator("#panel").get_by_label("Title")).to_have_value("backups")


def test_a_word_misspelled(library):
    page = library
    search(page, "zpol")
    page.locator(".empty-text .link").click()
    expect(page.locator("#search-input")).to_have_value("zpool")
    expect(titles(page)).to_have_count(2)


def test_a_slow_answer_never_replaces_a_newer_one(library):
    page, held = library, []

    def hold(route):
        if route.request.url.endswith("q=zp&partial=1"):
            held.append(route)
        else:
            route.continue_()

    page.route("**/search?*", hold)
    search(page, "zp")
    page.wait_for_timeout(400)
    page.keyboard.type("ool layout")
    expect(titles(page)).to_have_text(["Zpool layout"])
    assert len(held) == 1
    held[0].continue_()
    page.wait_for_timeout(300)
    expect(titles(page)).to_have_text(["Zpool layout"])


def test_the_server_gone(library, server):
    page = library
    page.route("**/search?*", lambda route: route.abort())
    search(page, "zpool")
    expect(page.locator("#toast")).to_have_text("Can't reach the server.")
    expect(page.locator(".card-title")).to_have_count(3)


def test_looking_something_up_while_writing(library):
    page = library
    form = open_panel(page, "n", "document")
    form.get_by_label("Title").fill("Half written")
    form.locator("textarea").fill("As in the other one")
    page.locator("#search-input").click()
    page.keyboard.type("zpool")
    expect(titles(page)).to_have_count(2)
    expect(form.locator("textarea")).to_have_value("As in the other one")
    form.locator("textarea").focus()
    expect(page.locator("#preview .page-title")).to_have_text("Half written")


def test_on_a_phone(new_page, api):
    api.doc("Zpool layout")
    page = new_page(api, viewport=PHONE)
    page.goto("/")
    page.locator("#search-input").click()
    page.keyboard.type("zpool")
    expect(titles(page)).to_have_text(["Zpool layout"])
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
