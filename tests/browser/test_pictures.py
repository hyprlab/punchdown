"""The icon and the photo of hardware and software: the chooser, uploads,
and the logos offered for a name. The libraries are libraries.py."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import HERE, PHONE, open_panel, wait_for_reload

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path fill="#a00" d="M0 0h9v9H0z"/></svg>'


def file(name="mine.svg"):
    return {"name": name, "mimeType": "image/svg+xml", "buffer": SVG.encode()}


def edit(page, asset):
    page.goto(f"/assets/{asset}")
    return open_panel(page, "e", "asset")


def choosing(page, form):
    form.locator("[data-icon-field]").get_by_role("button", name="Choose", exact=True).click()
    dialog = page.locator("#icon-chooser")
    expect(dialog).to_be_visible()
    return dialog


def save(page):
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))


def test_choosing_an_icon(page, api):
    outside = []
    page.on("request", lambda request: outside.append(request.url))
    form = edit(page, api.asset("web-01"))
    dialog = choosing(page, form)
    expect(dialog.get_by_label("Search icons")).to_be_focused()
    dialog.get_by_role("button", name="server", exact=True).click()
    expect(dialog.locator("#icon-status")).to_have_text("6 icons")
    # One a library lists and doesn't have is taken away.
    expect(dialog.locator(".iconpick", has_text="server-gone")).to_have_count(0)
    dialog.get_by_role("tab", name="Material").click()
    expect(dialog.locator(".iconpick")).to_have_count(3)
    dialog.locator('[data-key="mdi:server"] button').click()
    expect(dialog).to_be_hidden()
    drawn = form.locator("[data-icon-field] .plate use")
    expect(drawn).to_have_attribute("href", re.compile(r"^/artwork/\d+#i$"))
    save(page)
    expect(page.locator(".page-title")).to_have_text("web-01")
    use = page.locator("#pane .plate use").first
    expect(use).to_have_attribute("href", re.compile(r"^/artwork/\d+#i$"))
    box = use.evaluate("e => e.getBoundingClientRect().width")
    assert box > 10, "the icon is not drawn"
    assert all(url.startswith((page.url.split("/assets")[0], "data:", "blob:")) for url in outside)
    form = open_panel(page, "e", "asset")
    form.locator("[data-icon-field]").get_by_role("button", name="Remove").click()
    save(page)
    expect(page.locator("#pane .plate use")).to_have_count(0)


def test_an_icon_in_a_color(page, api, server):
    form = edit(page, api.asset("web-01"))
    dialog = choosing(page, form)
    dialog.get_by_role("tab", name="App logos").click()
    expect(dialog.get_by_role("switch", name="Color")).to_be_disabled()
    dialog.get_by_role("tab", name="Font Awesome").click()
    dialog.get_by_label("Search icons").fill("server")
    dialog.get_by_role("switch", name="Color").check()
    dialog.get_by_label("The icon's color").fill("#22aa66")
    glyph = dialog.locator('[data-key="fa6-solid:server"] .glyph')
    expect(glyph).to_have_css("color", "rgb(34, 170, 102)")
    glyph.click()
    image = form.locator("[data-icon-field] .plate image")
    expect(image).to_have_attribute("href", re.compile(r"^/artwork/\d+$"))
    assert "color:#22aa66" in api.http.get(server.url + image.get_attribute("href")).text


def test_logos_that_match_the_name(page, api):
    form = edit(page, api.asset("web-01", "service"))
    logos = form.locator("[data-logos]")
    expect(logos).to_be_hidden()
    form.get_by_label("Name", exact=True).fill("Jellyfin")
    expect(logos.get_by_role("button")).to_have_count(2)
    logos.get_by_role("button", name="Use the jellyfin-light logo").click()
    expect(form.locator("[data-icon-field] .art--pale")).to_be_visible()
    expect(logos).to_be_hidden()
    save(page)
    expect(page.locator("#pane .plate .art--pale")).to_be_visible()


def test_uploading_an_icon_and_deleting_it(page, api):
    asset = api.asset("web-01")
    form = edit(page, asset)
    dialog = choosing(page, form)
    dialog.get_by_role("tab", name="Your uploads").click()
    expect(dialog.locator("#icon-blank")).to_contain_text("Nothing uploaded yet")
    dialog.locator("#icon-file").set_input_files(file())
    expect(dialog).to_be_hidden()  # it is chosen at once
    save(page)
    expect(page.locator("#pane .plate image")).to_be_visible()
    dialog = choosing(page, open_panel(page, "e", "asset"))
    dialog.locator("#icon-file").set_input_files([file("a.svg"), file("b.svg")])
    expect(dialog.locator(".iconpick")).to_have_count(3)
    expect(dialog.get_by_role("tab", selected=True)).to_contain_text("Your uploads")
    dialog.locator(".iconpick", has_text="mine").hover()
    dialog.get_by_role("button", name="Delete mine").click()
    page.locator("dialog[open] [data-answer=yes]").click()
    expect(dialog.locator(".iconpick")).to_have_count(2)
    page.goto(f"/assets/{asset}")
    expect(page.locator("#pane .plate image")).to_have_count(0)


def test_nothing_matches(page, api):
    dialog = choosing(page, edit(page, api.asset("web-01")))
    dialog.get_by_label("Search icons").fill("jelly")
    dialog.get_by_role("tab", name="Everywhere").press("ArrowDown")
    expect(dialog.get_by_role("tab", name="App logos")).to_be_focused()
    expect(dialog.locator(".iconpick")).to_have_count(2)
    page.keyboard.press("ArrowDown")
    expect(dialog.locator("#icon-blank")).to_contain_text("Nothing matches “jelly” here")
    dialog.get_by_role("button", name="Look everywhere").click()
    expect(dialog.locator(".iconpick")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(page.locator('#panel [data-form="asset"]')).to_be_visible()


def test_a_library_that_does_not_answer(page, api):
    page.route("**/artwork/search*", lambda route: route.fulfill(status=502, json={"error": "Out of reach."}))
    dialog = choosing(page, edit(page, api.asset("web-01")))
    dialog.get_by_label("Search icons").fill("jellyfin")
    expect(dialog.locator("#icon-status")).to_have_text("Out of reach.")
    expect(dialog.locator(".iconpick")).to_have_count(2)  # the logos did
    dialog.get_by_role("tab", name="Iconify").click()
    expect(dialog.locator("#icon-blank")).to_contain_text("The search didn't finish")
    page.unroute("**/artwork/search*")
    dialog.get_by_label("Search icons").fill("server")
    expect(dialog.locator(".iconpick")).to_have_count(5)


@pytest.mark.parametrize("size", [None, PHONE])
def test_a_photo(new_page, api, size):
    page = new_page(api, viewport=size)
    asset = api.asset("web-01")
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    field = form.locator("[data-photo-field]")
    field.locator("input[type=file]").set_input_files(HERE / "rack.png")
    expect(field.get_by_alt_text("The photo")).to_be_visible()
    save(page)
    photo = page.locator(".photo img")
    expect(photo).to_be_visible()
    assert photo.evaluate("e => e.naturalWidth") == 600
    form = open_panel(page, "e", "asset")
    form.locator("[data-photo-field]").get_by_role("button", name="Remove").click()
    save(page)
    expect(page.locator(".photo")).to_have_count(0)


def test_a_photo_that_is_none(page, api):
    form = edit(page, api.asset("web-01"))
    form.locator("[data-photo-field] input[type=file]").set_input_files(file("mine.txt"))
    expect(page.locator(".toast")).to_contain_text("A photo must be a JPEG, PNG or WebP image.")


def test_a_draft_has_the_icon_too(page, api):
    asset = api.asset("web-01", "service")
    form = edit(page, asset)
    form.get_by_label("Name", exact=True).fill("Jellyfin")
    form.get_by_role("button", name="Use the jellyfin logo").click()
    expect(form.locator("[data-icon-field] .plate image")).to_be_visible()
    page.wait_for_timeout(800)  # until the draft is written
    page.once("dialog", lambda ask: ask.accept())
    form = edit(page, asset)
    expect(form.locator("[data-icon-field] .plate image")).to_be_visible()
