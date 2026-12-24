"""The kit's popover (popover.js), on this app's own: under its button with
its pointer at it, and closed by Escape. The rest is tested in Hyprapp."""

from playwright.sync_api import expect


def check(page, button, pop):
    button.click()
    expect(pop).to_be_visible()
    pop.evaluate("e => Promise.all(e.getAnimations({subtree: true}).map(a => a.finished))")
    box, under = pop.bounding_box(), button.bounding_box()
    pointer = pop.evaluate(
        "e => { const s = getComputedStyle(e, '::after'); return parseFloat(s.left) + parseFloat(s.width) / 2; }"
    )
    assert round(box["y"] - (under["y"] + under["height"])) == 8
    assert abs(box["x"] + 1 + pointer - (under["x"] + under["width"] / 2)) <= 1
    page.keyboard.press("Escape")
    expect(pop).to_be_hidden()


def test_attaching_a_document(page, api):
    page.goto(f"/assets/{api.asset('pve1')}")
    page.wait_for_load_state()
    check(page, page.get_by_role("button", name="Attach"), page.locator("#attach-pop"))


def test_renaming_a_tag(page, api):
    api.doc("Backups", tags=["backup"])
    page.goto("/tags/backup")
    page.wait_for_load_state()
    check(page, page.get_by_role("button", name="Rename the tag"), page.locator("#tag-rename"))
