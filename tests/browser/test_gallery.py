"""The UI kit gallery in the browser: the values it reads from the page,
its live examples, and the theme preview."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture()
def gallery(new_page, api):
    page = new_page(api)
    page.goto("/ui-kit")
    return page


def test_about_opens_it(page):
    page.get_by_role("button", name="Settings").click()
    page.locator('.settings-navitem[data-section="about"]').click()
    page.get_by_role("link", name="UI kit gallery").click()
    expect(page.locator("main > .topbar .context-title")).to_have_text(re.compile(r"^UI kit"))


def test_the_palette_shows_both_themes(gallery):
    accent = gallery.locator('[data-token-value="--accent"]')
    expect(accent.nth(0)).to_have_text("#555577")
    expect(accent.nth(1)).to_have_text("#F7DF1E")
    # The page's own theme is put back after reading the other.
    assert gallery.evaluate("document.documentElement.dataset.theme") == "light"
    wash = gallery.locator('[data-token-value="--wash"]').nth(0)
    expect(wash).to_have_text(re.compile(r"= #555577 at 10%$"))


def test_every_text_color_reads_on_every_surface(gallery):
    ratios = gallery.locator("td[data-fg] span")
    expect(ratios.first).to_have_text(re.compile(r"^\d+\.\d:1$"))
    assert ratios.count() == 2 * (5 * 6 + 1)
    assert gallery.locator("td.is-low").count() == 0


def test_an_unlisted_color_token_gets_a_row(new_page, api):
    page = new_page(api)

    def with_token(route):
        html = route.fetch().text().replace("</head>", "<style>:root { --brand-2: #ff8800; }</style></head>")
        route.fulfill(status=200, content_type="text/html", body=html)

    page.route("**/ui-kit", with_token)
    page.goto("/ui-kit")
    extra = page.locator("[data-gallery-extra]")
    expect(extra).to_be_visible()
    expect(extra.locator('[data-token-value="--brand-2"]').first).to_have_text("#ff8800")


def test_type_is_measured(gallery):
    body = gallery.locator("figure", has=gallery.locator("code", has_text=re.compile(r"^body$")))
    expect(body.locator("[data-gallery-measure]")).to_have_text("15px / 1.55 · 400 · 0")


def test_the_dock_previews_a_theme_without_saving_it(gallery, api):
    gallery.get_by_role("button", name="Preview the dark theme").click()
    assert gallery.evaluate("document.documentElement.dataset.theme") == "dark"
    expect(gallery.get_by_role("button", name="Preview the dark theme")).to_have_attribute(
        "aria-pressed", "true"
    )
    gallery.reload()
    assert gallery.evaluate("document.documentElement.dataset.theme") == "light"


def test_the_live_examples(gallery):
    gallery.locator("[data-gallery-toast=undo]").click()
    expect(gallery.locator("#toast")).to_contain_text("Record deleted")
    gallery.locator("[data-gallery-ask=danger]").click()
    expect(gallery.locator("#ask-modal")).to_be_visible()
    gallery.keyboard.press("Escape")
    expect(gallery.locator("#toast")).to_have_text("Answered no")
    busy = gallery.locator("[data-gallery-busy]").first
    busy.click()
    expect(busy).to_have_attribute("aria-busy", "true")
    gallery.locator('[data-open="gal-slideout"]').click()
    expect(gallery.locator("#gal-slideout")).to_be_visible()


def test_the_sidebar_follows_the_section_in_view(gallery):
    gallery.locator("#gal-dialogs").scroll_into_view_if_needed()
    gallery.evaluate("document.getElementById('gal-dialogs').scrollIntoView()")
    expect(gallery.locator('[data-gallery-nav="dialogs"]')).to_have_class(re.compile(r"\bis-active\b"))
    expect(gallery.locator('[data-gallery-nav="colors"]')).not_to_have_class(re.compile(r"\bis-active\b"))


def test_the_breakpoints_that_apply_are_marked(new_page, api):
    page = new_page(api, viewport={"width": 800, "height": 800})
    page.goto("/ui-kit")
    expect(page.locator('[data-gallery-media="(max-width: 900px)"]')).to_have_class("is-active")
    expect(page.locator('[data-gallery-media="(max-width: 700px)"]')).not_to_have_class("is-active")
    expect(page.locator("[data-gallery-viewport]")).to_have_text("800 × 800px")


def test_a_switch_in_a_field_is_still_a_switch(gallery):
    """The field's text-field look stops at a switch: no border, padding or ring."""
    gallery.evaluate(
        """() => document.body.insertAdjacentHTML("beforeend", '<div class="field">'
        + '<label class="switch"><input id="sw-in-field" type="checkbox"><span>On</span></label></div>')"""
    )
    switch = gallery.locator("#sw-in-field")
    switch.click()
    kit = {"border-top-width": "0px", "padding-left": "0px", "height": "20px", "box-shadow": "none"}
    for prop, value in kit.items():
        expect(switch).to_have_css(prop, value)
