"""The sidebar's sections and the fades at the ends of its scrolling middle."""

import pytest
from playwright.sync_api import expect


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
