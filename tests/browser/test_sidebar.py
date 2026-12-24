"""The sidebar's tool dock and the fades at the ends of its scrolling middle."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, pointer_offset


@pytest.fixture()
def page(page, api):
    """With a tag, so the sidebar has a section that folds."""
    api.doc("Notes", tags=["media"])
    page.reload()
    return page


FILL = """() => {
  const list = document.querySelector(".sidelist");
  for (let i = 0; i < 40; i++) {
    const li = document.createElement("li");
    li.innerHTML = '<a class="sideitem" href="#">Row ' + i + '</a>';
    list.appendChild(li);
  }
}"""


def wait_for_fade(page, value: str):
    """Wait until the top fade is set to value."""
    page.wait_for_function(
        "v => document.querySelector('.sidebar-scroll').style.getPropertyValue('--fade-top') === v", arg=value
    )


def test_the_top_fade_follows_the_scroll(page):
    page.evaluate(FILL)
    scroller = page.locator(".sidebar-scroll")
    wait_for_fade(page, "0px")
    scroller.evaluate("n => { n.scrollTop = 15; }")
    wait_for_fade(page, "15px")
    # It stops growing at 40px, and is gone back at the top.
    scroller.evaluate("n => { n.scrollTop = 300; }")
    wait_for_fade(page, "40px")
    scroller.evaluate("n => { n.scrollTop = 0; }")
    wait_for_fade(page, "0px")


def test_dock_buttons_name_themselves(page):
    dock = page.get_by_role("toolbar", name="Tools")
    search = dock.get_by_role("button", name="Search")
    tip = search.locator(".dockbtn-tip")
    expect(tip).to_have_css("opacity", "0")
    search.hover()
    expect(tip).to_have_css("opacity", "1")
    expect(tip).to_contain_text("Ctrl K")
    # The first and last tooltips line up with the dock's edges, inside the sidebar.
    sidebar = page.locator("#sidebar").bounding_box()
    for button in (search, dock.get_by_role("button", name="Admin")):
        button.hover()
        box = button.locator(".dockbtn-tip").bounding_box()
        assert sidebar["x"] <= box["x"] and box["x"] + box["width"] <= sidebar["x"] + sidebar["width"]
        # Its pointer shows with it, at the button's center all the same.
        page.wait_for_function(
            "e => getComputedStyle(e, '::after').opacity === '1'", arg=button.element_handle()
        )
        assert pointer_offset(button) == 0


def test_dock_buttons_do_their_jobs(page):
    dock = page.get_by_role("toolbar", name="Tools")
    dock.get_by_role("button", name="Search").click()
    expect(page.locator("#search-input")).to_be_focused()
    page.keyboard.press("Escape")
    dock.get_by_role("button", name="New document").click()
    expect(page.locator('#panel [data-form="document"]')).to_be_visible()
    page.keyboard.press("Escape")
    dock.get_by_role("button", name="Add hardware or software").click()
    expect(page.locator('#panel [data-form="kinds"]')).to_be_visible()
    page.keyboard.press("Escape")
    dock.get_by_role("button", name="Admin").click()
    expect(page.locator("#settings-admin")).to_be_visible()


def test_dock_search_shuts_the_phone_drawer(new_page, api):
    page = new_page(api, viewport=PHONE)
    page.goto("/")
    page.get_by_role("button", name="Open menu").click()
    sidebar = page.locator("#sidebar")
    expect(sidebar).to_have_class(re.compile(r"\bis-open\b"))
    page.get_by_role("toolbar", name="Tools").get_by_role("button", name="Search").click()
    expect(page.locator("#search-input")).to_be_focused()
    expect(sidebar).not_to_have_class(re.compile(r"\bis-open\b"))


def test_a_section_folds_and_stays_folded(page):
    toggle = page.get_by_role("button", name="Tags", exact=True)
    rows = page.locator("#sidebar-section-tags")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(rows).to_be_hidden()
    # Folded again before first paint after a reload, with no slide.
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    assert page.evaluate("document.getElementById('sidebar-section-tags').hidden")
    toggle.click()
    expect(rows).to_be_visible()
    page.wait_for_function("!document.getElementById('sidebar-section-tags').getAnimations().length")
    page.reload()
    expect(rows).to_be_visible()


def test_a_click_mid_slide_reverses_it(page):
    toggle = page.get_by_role("button", name="Tags", exact=True)
    toggle.click()
    assert page.evaluate("document.getElementById('sidebar-section-tags').getAnimations().length") == 1
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(page.locator("#sidebar-section-tags")).to_be_visible()
    page.wait_for_function("!document.getElementById('sidebar-section-tags').getAnimations().length")
    assert not page.evaluate("document.getElementById('sidebar-section-tags').hidden")


def test_a_section_heading_lines_up_with_the_rows(page):
    row = page.locator(".navitem").first
    label = page.get_by_role("button", name="Tags", exact=True).locator("span")
    chevron = page.locator(".sidebar-section-chev")
    row_box, icon_box = row.bounding_box(), row.locator("svg").bounding_box()
    assert label.bounding_box()["x"] == icon_box["x"]
    chev = chevron.bounding_box()
    assert chev["x"] + chev["width"] == row_box["x"] + row_box["width"] - 10
