"""Dialogs: closing from the backdrop, the page behind, and coming back after
a reload."""

import re

from playwright.sync_api import expect

from .conftest import SHORT, open_settings, scroll_partway


def test_a_backdrop_click_closes_a_modal(page):
    open_settings(page)
    page.mouse.click(15, 15)
    expect(page.locator("#settings-modal")).to_be_hidden()


def test_a_click_inside_does_not(page):
    open_settings(page)
    box = page.locator("#settings-modal").bounding_box()
    page.mouse.click(box["x"] + 3, box["y"] + box["height"] - 3)
    expect(page.locator("#settings-modal")).to_be_visible()


def test_a_drag_across_the_edge_does_not(page):
    open_settings(page, "account")
    box = page.locator("#acct-name").bounding_box()
    inside, outside = (box["x"] + 5, box["y"] + 5), (10, 10)
    for start, end in ((inside, outside), (outside, inside)):
        page.mouse.move(*start)
        page.mouse.down()
        page.mouse.move(*end, steps=5)
        page.mouse.up()
        expect(page.locator("#settings-modal")).to_be_visible()


def test_the_page_behind_a_dialog_does_not_scroll(page, api):
    api.docs(60)
    page.reload()
    page.mouse.wheel(0, 300)
    page.wait_for_function("window.scrollY >= 300")
    open_settings(page)
    page.mouse.move(15, 400)
    page.mouse.wheel(0, 600)
    page.wait_for_timeout(200)
    assert page.evaluate("window.scrollY") == 300
    page.keyboard.press("Escape")
    assert page.evaluate("window.scrollY") == 300


# ———— Coming back after a reload ————


def test_settings_come_back_with_their_section_and_scroll(new_page, api):
    page = new_page(api, viewport=SHORT)
    page.goto("/")
    open_settings(page, "admin")
    scrolled = scroll_partway(page.locator('.settings-pane[data-pane="admin"]'))
    page.reload()
    expect(page.locator("#settings-modal")).to_be_visible()
    expect(page.locator("#settings-section-title")).to_have_text("Admin")
    page.wait_for_function(f"document.querySelector('.settings-pane.is-active').scrollTop === {scrolled}")


def test_only_a_reload_brings_a_dialog_back(page, server):
    open_settings(page)
    page.goto(server.url + "/")
    page.wait_for_timeout(300)
    expect(page.locator("#settings-modal")).to_be_hidden()


def test_a_closed_dialog_does_not_come_back(page):
    open_settings(page)
    page.keyboard.press("Escape")
    page.reload()
    page.wait_for_timeout(300)
    expect(page.locator("#settings-modal")).to_be_hidden()


EXTRA_DIALOG = """
new MutationObserver(function (records, observer) {
  if (!document.body) return;
  observer.disconnect();
  var d = document.createElement("dialog");
  d.id = "extra-dialog";
  d.className = "modal";
  d.innerHTML = '<p>Nothing to remember</p>';
  document.body.appendChild(d);
}).observe(document, { childList: true, subtree: true });
"""


def test_a_dialog_with_nothing_to_remember_comes_back(page):
    page.add_init_script(EXTRA_DIALOG)
    page.reload()
    page.evaluate("document.getElementById('extra-dialog').showModal()")
    page.reload()
    expect(page.locator("#extra-dialog")).to_be_visible()


def test_restore_off_keeps_a_dialog_from_coming_back(page):
    page.goto("/ui-kit#gal-dialogs")
    page.locator('[data-open="gal-slideout"]').click()
    expect(page.locator("#gal-slideout")).to_be_visible()
    page.reload()
    page.wait_for_timeout(300)
    expect(page.locator("#gal-slideout")).to_be_hidden()


def test_a_slideout_animates_out(page):
    page.goto("/ui-kit#gal-dialogs")
    page.locator('[data-open="gal-slideout"]').click()
    page.keyboard.press("Escape")
    expect(page.locator("#gal-slideout")).to_have_class(re.compile("is-closing"))
    expect(page.locator("#gal-slideout")).to_be_hidden()
