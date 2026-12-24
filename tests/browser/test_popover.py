"""The kit's popover (popover.js), on the gallery's live examples: where it
opens, what closes it, and where its pointer is."""

import pytest
from playwright.sync_api import expect


@pytest.fixture()
def gallery(new_page, api):
    page = new_page(api)
    page.goto("/ui-kit#gal-dialogs")
    return page


def where(pop, btn) -> dict:
    """The popover's box, its button's, and the pointer's center in the page."""
    pop.evaluate("e => Promise.all(e.getAnimations({subtree: true}).map(a => a.finished))")
    pop_box, btn_box = pop.bounding_box(), btn.bounding_box()
    x, y = pop.evaluate(
        """e => { const s = getComputedStyle(e, '::after'), half = parseFloat(s.width) / 2;
                  return [parseFloat(s.left) + half, parseFloat(s.top) + half]; }"""
    )
    return {
        "pop": pop_box,
        "btn": btn_box,
        "pointer": pop_box["x"] + 1 + x,
        "pointer_y": pop_box["y"] + 1 + y,
    }


def add_button(page, target, css):
    """A button for a popover, fixed where css puts it."""
    page.evaluate(
        """([target, css]) => { const b = document.createElement('button');
                   b.className = 'btn'; b.id = 'placed'; b.textContent = 'Placed';
                   b.setAttribute('popovertarget', target);
                   b.style.cssText = 'position: fixed; z-index: 200; ' + css;
                   document.body.append(b); }""",
        [target, css],
    )
    return page.locator("#placed")


def test_it_opens_under_its_button_and_points_at_it(gallery):
    btn = gallery.locator('.gal-stage > [popovertarget="gal-popover"]')
    pop = gallery.locator("#gal-popover")
    btn.click()
    expect(pop).to_be_visible()
    expect(pop).to_have_attribute("role", "dialog")
    expect(pop).to_have_accessible_name("Share this list")
    box = where(pop, btn)
    assert round(box["pop"]["y"] - (box["btn"]["y"] + box["btn"]["height"])) == 8
    assert abs(box["pointer"] - (box["btn"]["x"] + box["btn"]["width"] / 2)) <= 1
    assert "is-above" not in (pop.get_attribute("class") or "")


def test_escape_a_click_outside_and_its_own_button_close_it(gallery):
    btn = gallery.locator('.gal-stage > [popovertarget="gal-popover"]')
    pop = gallery.locator("#gal-popover")
    btn.click()
    gallery.keyboard.press("Escape")
    expect(pop).to_be_hidden()
    btn.click()
    gallery.locator(".gal-intro").first.click()
    expect(pop).to_be_hidden()
    btn.click()
    pop.get_by_role("button", name="Cancel").click()
    expect(pop).to_be_hidden()


def test_near_the_corner_it_stays_inside_and_opens_above(gallery):
    # A button in the window's bottom right corner, for the same popover.
    gallery.evaluate(
        """() => { const b = document.createElement('button');
                   b.className = 'btn'; b.id = 'corner'; b.textContent = 'Corner';
                   b.setAttribute('popovertarget', 'gal-popover');
                   b.style.cssText = 'position: fixed; right: 4px; bottom: 4px; z-index: 200';
                   document.body.append(b); }"""
    )
    btn = gallery.locator("#corner")
    pop = gallery.locator("#gal-popover")
    btn.click()
    expect(pop).to_have_class("popover is-above")
    box = where(pop, btn)
    width = gallery.evaluate("document.documentElement.clientWidth")
    assert box["pop"]["x"] + box["pop"]["width"] <= width - 8 + 0.5
    assert round(box["btn"]["y"] - (box["pop"]["y"] + box["pop"]["height"])) == 8
    assert abs(box["pointer"] - (box["btn"]["x"] + box["btn"]["width"] / 2)) <= 1


def test_it_follows_its_button_when_the_page_scrolls(gallery):
    btn = gallery.locator('.gal-stage > [popovertarget="gal-popover"]')
    pop = gallery.locator("#gal-popover")
    btn.click()
    expect(pop).to_be_visible()
    before = btn.bounding_box()["y"]
    gallery.mouse.wheel(0, 120)
    gallery.wait_for_function(
        "([b, y]) => b.getBoundingClientRect().y < y - 50", arg=[btn.element_handle(), before]
    )
    gallery.wait_for_function(
        """b => Math.round(document.getElementById('gal-popover').getBoundingClientRect().top
                          - b.getBoundingClientRect().bottom) === 8""",
        arg=btn.element_handle(),
    )


@pytest.mark.parametrize("side", ["left", "right"])
def test_it_opens_left_or_right_level_with_its_button(gallery, side):
    btn = gallery.locator(f'.gal-stage > [popovertarget="gal-popover-{side}"]')
    pop = gallery.locator(f"#gal-popover-{side}")
    btn.click()
    expect(pop).to_have_class(f"popover is-{side}")
    box = where(pop, btn)
    p, b = box["pop"], box["btn"]
    gap = b["x"] - (p["x"] + p["width"]) if side == "left" else p["x"] - (b["x"] + b["width"])
    assert round(gap) == 8
    assert abs(box["pointer_y"] - (b["y"] + b["height"] / 2)) <= 1
    edge = p["x"] + p["width"] if side == "left" else p["x"]
    assert abs(box["pointer"] - edge) <= 1.5


@pytest.mark.parametrize(
    ("side", "css", "went"),
    [
        ("right", "right: 4px; top: 300px", "is-left"),
        ("left", "left: 4px; top: 300px", "is-right"),
        ("above", "left: 400px; top: 4px", None),
        ("right", "left: 4px; right: 4px; top: 300px", None),
    ],
)
def test_without_room_it_goes_to_the_other_side(gallery, side, css, went):
    btn = add_button(gallery, f"gal-popover-{side}", css)
    pop = gallery.locator(f"#gal-popover-{side}")
    btn.click()
    expect(pop).to_be_visible()
    box = where(pop, btn)
    expect(pop).to_have_class(f"popover {went}" if went else "popover")
    if went is None:  # below it
        assert round(box["pop"]["y"] - (box["btn"]["y"] + box["btn"]["height"])) == 8


def test_its_pointer_stays_clear_of_the_rounded_corner(gallery):
    btn = add_button(gallery, "gal-popover", "left: 4px; top: 300px; width: 30px; padding: 0")
    pop = gallery.locator("#gal-popover")
    btn.click()
    expect(pop).to_be_visible()
    box = where(pop, btn)
    radius = pop.evaluate("e => parseFloat(getComputedStyle(e).borderTopLeftRadius)")
    half = 10 / 2**0.5  # a 10px square on its corner
    assert box["pointer"] - half - box["pop"]["x"] >= radius


def test_a_menu_on_a_narrow_button_reaches_past_it(gallery):
    """So its pointer, at the button's center, isn't on the menu's corner."""
    gallery.evaluate(
        """() => { const m = document.createElement('div');
                   m.className = 'menu is-open'; m.id = 'narrow';
                   m.style.cssText = 'position: fixed; right: 40px; top: 200px; width: 34px; height: 34px';
                   m.innerHTML = '<div class="menupop" role="menu">A menu</div>';
                   document.body.append(m); }"""
    )
    btn, pop = gallery.locator("#narrow"), gallery.locator("#narrow .menupop")
    pop.evaluate("e => Promise.all(e.getAnimations().map(a => a.finished))")
    b, p = btn.bounding_box(), pop.bounding_box()
    assert round(p["x"] + p["width"] - (b["x"] + b["width"] / 2)) == 23
    # Under a wide button it is level with its end.
    btn.evaluate("e => { e.style.width = '120px'; }")
    b, p = btn.bounding_box(), pop.bounding_box()
    assert round(p["x"] + p["width"] - b["x"] - b["width"]) == 0
