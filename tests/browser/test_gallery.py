"""A document's featured image and its photos: in the form, on its page and
on its card."""

import io
import re

import pytest
from PIL import Image
from playwright.sync_api import expect

from .conftest import open_panel, wait_for_reload
from .sample import photo


def shot(name: str, color: str) -> dict:
    out = io.BytesIO()
    Image.new("RGB", (900, 600), color).save(out, "PNG")
    return {"name": f"{name}.png", "mimeType": "image/png", "buffer": out.getvalue()}


THREE = [shot("rack", "teal"), shot("cables", "tomato"), shot("label", "gold")]


@pytest.fixture()
def form(page, api):
    page.goto(f"/docs/{api.doc('The rack', 'How it is wired.')}")
    return open_panel(page, "e", "document")


def add_photos(form, *shots):
    before = form.locator(".gallery-item").count()
    form.get_by_label("Photos files").set_input_files(list(shots))
    expect(form.locator(".gallery-item:not(.is-sending)")).to_have_count(before + len(shots))


def names(form) -> list[str]:
    urls = form.locator('.gallery-item [data-name="url"]').evaluate_all("all => all.map((one) => one.value)")
    return [url.rpartition("/")[2].removesuffix(".webp") for url in urls]


def save(page):
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))


def test_a_featured_image(page, form):
    form.get_by_label("Featured image file").set_input_files(THREE[0])
    expect(page.locator("#preview .doc-cover")).to_be_visible()
    save(page)
    assert page.locator("#pane .doc-cover img").evaluate("e => e.naturalWidth") == 900
    page.goto("/docs?view=cards")
    expect(page.locator(".card-cover")).to_have_js_property("naturalWidth", 640)
    page.go_back()
    open_panel(page, "e", "document").get_by_role("button", name="Remove: Featured image").click()
    expect(page.locator("#preview .doc-cover")).to_be_hidden()
    save(page)
    expect(page.locator(".doc-cover")).to_have_count(0)


def test_a_gallery(page, form):
    add_photos(form, *THREE)
    assert names(form) == ["rack", "cables", "label"]
    expect(page.locator("#preview .gallery-grid img")).to_have_count(3)
    items = form.locator(".gallery-item")
    items.nth(2).focus()
    page.keyboard.press("ArrowLeft")
    assert names(form) == ["rack", "label", "cables"]
    items.nth(0).drag_to(items.nth(2), target_position={"x": 50, "y": 20})
    assert names(form) == ["label", "cables", "rack"]
    items.nth(1).hover()
    items.nth(1).get_by_role("button", name="Remove this photo").click()
    assert names(form) == ["label", "rack"]
    save(page)
    thumbs = page.locator(".gallery-thumb")
    expect(thumbs).to_have_count(2)
    expect(page.locator(".gallery .block-title")).to_have_text("Photos 2")


@pytest.fixture()
def rack(page, api):
    """A document with a featured image and three photos, on its page."""
    page.goto(f"/docs/{api.doc('The rack')}")
    form = open_panel(page, "e", "document")
    form.get_by_label("Featured image file").set_input_files(shot("front", "navy"))
    expect(page.locator("#preview .doc-cover")).to_be_visible()
    add_photos(form, *THREE)
    save(page)
    return page.locator("#lightbox")


def test_looking_through_the_photos(page, rack):
    count, photo = rack.locator(".lightbox-count"), rack.locator("img")
    page.locator(".doc-cover").click()
    expect(count).to_have_text("1 of 4")
    expect(photo).to_have_js_property("naturalWidth", 900)
    rack.get_by_role("button", name="Photo before").click()
    expect(count).to_have_text("4 of 4")
    page.keyboard.press("ArrowLeft")
    expect(count).to_have_text("3 of 4")
    page.keyboard.press("Escape")
    expect(rack).to_be_hidden()
    thumb = page.locator(".gallery-thumb").nth(1)
    thumb.click()
    expect(count).to_have_text("3 of 4")
    page.mouse.click(30, 700)  # beside the photo
    expect(rack).to_be_hidden()


SCALE = "e => Math.round(e.getBoundingClientRect().width / e.offsetWidth * 100) / 100"


def test_zooming(page, rack):
    page.locator(".gallery-thumb").first.click()
    photo = rack.locator("img")
    expect(photo).to_have_js_property("naturalWidth", 900)
    closer, farther = (rack.get_by_role("button", name=f"Zoom {way}") for way in ("in", "out"))
    expect(farther).to_be_disabled()
    box = photo.bounding_box()
    corner = (box["x"] + 330, box["y"] + 260)
    page.mouse.click(*corner)
    page.wait_for_timeout(350)
    assert photo.evaluate(SCALE) == 2
    # What was clicked is still under the pointer.
    now = photo.bounding_box()
    assert abs(now["x"] + 660 - corner[0]) < 2 and abs(now["y"] + 520 - corner[1]) < 2
    page.mouse.down()
    page.mouse.move(corner[0] - 90, corner[1] - 40, steps=4)
    page.mouse.up()
    assert abs(photo.bounding_box()["x"] - (now["x"] - 90)) < 2
    page.keyboard.press("0")
    page.wait_for_timeout(350)
    assert photo.evaluate(SCALE) == 1
    page.mouse.wheel(0, -200)
    page.wait_for_timeout(100)
    assert 1.4 < photo.evaluate(SCALE) < 2.2
    for _ in range(4):
        closer.click(force=True)
    expect(closer).to_be_disabled()
    page.keyboard.press("ArrowRight")  # the next one starts whole
    expect(rack.locator(".lightbox-count")).to_have_text("3 of 4")
    expect(farther).to_be_disabled()


def test_a_swipe_goes_to_the_next(page, rack):
    page.locator(".gallery-thumb").first.click()
    expect(rack.locator(".lightbox-count")).to_have_text("2 of 4")
    page.mouse.move(700, 400)
    page.mouse.down()
    page.mouse.move(560, 410, steps=4)
    page.mouse.up()
    expect(rack.locator(".lightbox-count")).to_have_text("3 of 4")


def test_a_draft_keeps_its_photos(page, form):
    add_photos(form, *THREE[:2])
    page.locator("#panel").get_by_role("button", name="Close").click()
    again = open_panel(page, "e", "document")
    assert names(again) == ["rack", "cables"]
    expect(again.locator(".gallery-item img").first).to_have_js_property("naturalWidth", 640)


def test_a_file_that_is_no_photo(page, form):
    form.get_by_label("Photos files").set_input_files(
        [THREE[0], {"name": "a.txt", "mimeType": "text/plain", "buffer": b"text"}]
    )
    expect(page.locator("#toast")).to_have_text("A photo must be a JPEG, PNG or WebP image.")
    expect(form.locator(".gallery-item")).to_have_count(1)


def test_the_images_in_a_text(page, api):
    first, second = photo(api), photo(api)
    text = f'![Front]({first})\n\n<img src="{second}" alt="Back">\n\n[![Linked]({first})](/hardware)'
    page.goto(f"/docs/{api.doc('The rack', text)}")
    box, count = page.locator("#lightbox"), page.locator(".lightbox-count")
    page.locator("#pane").get_by_alt_text("Back").click()
    expect(count).to_have_text("2 of 2")
    page.keyboard.press("ArrowLeft")
    expect(box.locator("img")).to_have_attribute("alt", "Front")
    page.keyboard.press("Escape")
    open_panel(page, "e", "document")
    page.locator("#preview").get_by_alt_text("Front").click()
    expect(count).to_have_text("1 of 2")
    page.keyboard.press("Escape")
    expect(box).to_be_hidden()
    expect(page.locator("#panel [data-form]")).to_be_visible()  # only the photo closed
    page.locator("#panel").get_by_role("button", name="Close").click()
    page.locator("#pane").get_by_alt_text("Linked").click()
    expect(page).to_have_url(re.compile("/hardware$"))


def test_an_image_in_notes(page, api):
    page.goto(f"/assets/{api.asset('pve1', notes=f'![Front]({photo(api)})')}")
    page.locator(".prose--notes img").click()
    expect(page.locator("#lightbox img")).to_have_js_property("naturalWidth", 600)
