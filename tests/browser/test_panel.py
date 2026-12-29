"""The panel on the right: opening and closing it, drafts, and its width."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, open_panel, open_settings, type_own


@pytest.fixture()
def form(page):
    opened = open_panel(page, "n", "document")
    opened.get_by_label("Title").fill("Half written")
    return opened


def test_it_is_beside_the_page_and_nothing_floats(page, form):
    page.wait_for_timeout(300)
    panel, content = page.locator("#panel").bounding_box(), page.locator("#content").bounding_box()
    assert content["x"] + content["width"] == panel["x"]
    expect(page.locator("dialog[open]")).to_have_count(0)


HALFWAY = """() => {
  const panel = document.getElementById("panel");
  const [move] = panel.getAnimations();
  move.pause();
  move.currentTime = move.effect.getTiming().duration / 4;
  const page = document.getElementById("content").getBoundingClientRect();
  const left = panel.getBoundingClientRect().left;
  const wide = document.documentElement.scrollWidth > innerWidth;
  move.play();
  return { width: page.width, gap: Math.abs(page.right - left), wide };
}"""


def test_the_page_moves_over_with_it(page):
    page.goto("/hardware")
    page.add_style_tag(content=".sidepanel { animation-duration: 3s !important; }")
    content = page.locator("#content")
    whole = content.bounding_box()["width"]
    page.keyboard.press("a")
    expect(page.locator("#panel")).to_have_class(re.compile("is-opening"))
    opening = page.evaluate(HALFWAY)
    page.evaluate("document.getElementById('panel').getAnimations()[0].finish()")
    beside = content.bounding_box()["width"]
    page.evaluate("document.querySelector('[data-close-panel]').click()")
    closing = page.evaluate(HALFWAY)
    for moving in (opening, closing):
        assert beside < moving["width"] < whole
        assert moving["gap"] < 1 and not moving["wide"]
    expect(page.locator("#panel")).to_be_hidden()
    assert content.bounding_box()["width"] == whole


def test_closing_keeps_a_draft(page, form):
    form.get_by_label("Tags", exact=True).fill("zfs,")
    page.locator("#panel").get_by_role("button", name="Close").click()
    expect(page.locator("#panel")).to_have_attribute("inert", "")
    expect(page.locator("#toast")).to_contain_text("Kept as a draft")
    expect(page.locator("#preview")).to_be_hidden()
    expect(page.locator("#pane")).to_be_visible()
    again = open_panel(page, "n", "document")
    expect(again.get_by_label("Title")).to_have_value("Half written")
    expect(again.locator(".chipin")).to_have_text(["zfs"])
    toast = page.locator("#toast")
    expect(toast).to_contain_text("Your unsaved changes are back")
    toast.get_by_role("button", name="Start over").click()
    expect(again.get_by_label("Title")).to_have_value("")


def test_starting_over_on_a_slow_line(page, form):
    page.locator("#panel").get_by_role("button", name="Close").click()
    open_panel(page, "n", "document")
    held = []
    page.route("**/docs/form*", lambda route: held.append(route))
    page.locator("#panel").get_by_label("Title").fill("Half written, and more")
    page.locator("#toast").get_by_role("button", name="Start over").click()
    page.wait_for_timeout(600)  # past the moment a draft is kept
    held[0].continue_()
    expect(page.locator("#panel").get_by_label("Title")).to_have_value("")


def test_a_draft_can_be_thrown_away(page, form):
    page.locator("#panel").get_by_role("button", name="Close").click()
    page.locator("#toast").get_by_role("button", name="Discard").click()
    expect(open_panel(page, "n", "document").get_by_label("Title")).to_have_value("")


def test_escape_closes_it_and_returns_the_focus(page):
    opener = page.locator(".topbar").get_by_role("button", name="New document")
    opener.click()
    expect(page.locator("#panel").get_by_label("Title")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#panel")).to_have_attribute("inert", "")
    expect(opener).to_be_focused()
    expect(page.locator("#toast")).to_be_hidden()  # nothing was typed


def test_discard_and_undo(page, form):
    form.get_by_role("button", name="Discard").click()
    expect(page.locator("#toast")).to_contain_text("Changes discarded")
    page.locator("#toast").get_by_role("button", name="Undo").click()
    expect(page.locator("#panel").get_by_label("Title")).to_have_value("Half written")


def test_a_reload_brings_it_back(page, form):
    page.reload()
    expect(page.locator("#panel").get_by_label("Title")).to_have_value("Half written")
    page.keyboard.press("Escape")
    page.goto("/hardware")
    expect(page.locator("#panel")).to_have_attribute("inert", "")


def test_it_comes_along_to_another_page(page, form):
    """Which shows that page, until one goes on with the text."""
    form.locator("textarea").fill("**Strong**")
    page.locator(".sidebar").get_by_role("link", name="Hardware").click()
    page.wait_for_url("**/hardware")
    title = page.locator("#panel").get_by_label("Title")
    expect(title).to_have_value("Half written")
    expect(title).not_to_be_focused()
    expect(page.locator("#pane")).to_be_visible()
    page.locator("#panel textarea").first.click()
    expect(page.locator("#preview strong")).to_have_text("Strong")


def test_a_document_has_a_width_of_its_own(page, form):
    page.wait_for_timeout(300)
    panel, grip = page.locator("#panel"), page.get_by_role("separator", name="Width of the panel")
    grip.focus()
    page.keyboard.press("ArrowRight")
    document = panel.bounding_box()["width"]
    page.keyboard.press("Escape")
    open_panel(page, "a", "kinds")
    page.wait_for_timeout(300)
    assert panel.bounding_box()["width"] == 460 != document


def test_a_password_is_never_in_a_draft(page):
    page.goto("/hardware")
    open_panel(page, "a", "kinds").locator(".kind", has_text="Server").first.click()
    form = page.locator('#panel [data-form="asset"]')
    form.get_by_label("Name", exact=True).fill("pve1")
    type_own(page, form.get_by_role("button", name="Username"), "root")
    form.get_by_label("Password", exact=True).fill("hunter2")
    page.keyboard.press("Escape")
    kept = page.evaluate("JSON.stringify({ ...localStorage, ...sessionStorage })")
    assert "pve1" in kept and "hunter2" not in kept


def test_what_was_chosen_comes_back_by_name(page, api):
    api.asset("pve1")
    form = open_panel(page, "n", "document")
    form.get_by_label("Connected to", exact=True).fill("pve")
    page.locator(".suggest .pick").click()
    expect(form.locator(".chipin")).to_have_text("pve1")
    page.reload()
    expect(page.locator("#panel .chipin")).to_have_text("pve1")
    page.keyboard.press("Backspace")
    page.locator("#panel").get_by_label("Connected to", exact=True).press("Backspace")
    expect(page.locator("#panel .chipin")).to_have_count(0)


def test_a_draft_keeps_the_icons_of_what_was_chosen(page, api):
    doc = api.doc("Notes", assets=[api.asset("pve1")])
    page.goto(f"/docs/{doc}")
    form = open_panel(page, "e", "document")
    shown = page.locator("#panel .chipin > svg use")
    expect(page.locator("#panel .chipin > svg")).to_have_count(1)
    form.get_by_label("Title").fill("Changed")
    page.reload()
    expect(page.locator("#panel .chipin")).to_have_text("pve1")
    expect(shown).to_have_attribute("href", re.compile("#i-kind-server$"))


def test_shortcuts_wait_while_typing_or_in_a_dialog(page, form):
    form.locator("textarea").click()
    page.keyboard.type("napkin /e")
    expect(form.locator("textarea")).to_have_value("napkin /e")
    page.keyboard.press("Escape")
    open_settings(page)
    page.keyboard.press("n")
    page.keyboard.press("Escape")
    expect(page.locator("#settings-modal")).to_be_hidden()
    expect(page.locator("#panel")).to_have_attribute("inert", "")


def test_its_width(page, form):
    panel, grip = page.locator("#panel"), page.get_by_role("separator", name="Width of the panel")
    page.wait_for_timeout(300)
    before = panel.bounding_box()["width"]
    grip.focus()
    page.keyboard.press("ArrowRight")
    assert abs(panel.bounding_box()["width"] - (before - 24)) < 1
    box = grip.bounding_box()
    page.mouse.move(box["x"] + 4, 300)
    page.mouse.down()
    page.mouse.move(box["x"] - 36, 300, steps=4)
    page.mouse.up()
    dragged = panel.bounding_box()["width"]
    assert 0 < dragged - before < 24
    page.reload()
    expect(page.locator("#panel").get_by_label("Title")).to_be_visible()
    assert panel.bounding_box()["width"] == dragged
    grip.dblclick()
    assert panel.bounding_box()["width"] == before


def test_a_form_that_is_refused(page):
    page.route("**/docs/form", lambda route: route.fulfill(status=403, json={"error": "No."}))
    page.keyboard.press("n")
    expect(page.locator("#toast")).to_have_text("No.")
    expect(page.locator("#toast")).to_have_class(re.compile("toast--error"))
    expect(page.locator("#panel")).to_have_attribute("inert", "")


def test_adding_is_in_the_corner_of_every_screen(page, api):
    asset = api.asset("pve1")
    for path, label in (
        ("/", "Add hardware or software"),
        (f"/assets/{asset}", "Add hardware or software"),
        ("/software", "Add software"),
        ("/hardware?kind=server", "Add server"),
    ):
        page.goto(path)
        bar = page.locator(".topbar-add")
        expect(bar.get_by_role("button")).to_have_count(2)
        expect(bar.get_by_role("button", name="New document")).to_be_visible()
        expect(bar.get_by_role("button", name=label, exact=True)).to_be_visible()
    # From a list of one kind it goes straight to that kind's form.
    page.wait_for_load_state()
    bar.get_by_role("button", name="Add server").click()
    expect(page.locator("#panel .sidepanel-title")).to_have_text("New server")


def test_on_a_phone_a_record_has_the_bar_to_itself(new_page, api):
    page = new_page(api, viewport=PHONE)
    page.goto(f"/assets/{api.asset('pve1')}")
    expect(page.locator(".topbar-add")).to_be_hidden()
    page.goto("/hardware")
    expect(page.locator(".topbar-add")).to_be_visible()
