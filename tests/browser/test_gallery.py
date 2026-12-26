"""A document's featured image and its photos: in the form, on its page and
on its card."""

import io

import pytest
from PIL import Image
from playwright.sync_api import expect

from .conftest import PHONE, open_panel, wait_for_reload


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
    assert page.locator("#pane .doc-cover").evaluate("e => e.naturalWidth") == 900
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


@pytest.mark.parametrize("size", [None, PHONE])
def test_looking_at_the_photos(new_page, api, size):
    page = new_page(api, viewport=size)
    page.goto(f"/docs/{api.doc('The rack')}")
    add_photos(open_panel(page, "e", "document"), *THREE)
    save(page)
    page.locator(".gallery-thumb").nth(2).click()
    stage, count = page.locator(".gallery-stage"), page.locator(".gallery-count")
    expect(count).to_have_text("3 of 3")
    expect(stage.locator("img")).to_have_js_property("naturalWidth", 900)
    stage.get_by_role("button", name="Next photo").click()
    expect(count).to_have_text("1 of 3")
    page.keyboard.press("ArrowLeft")
    expect(count).to_have_text("3 of 3")
    expect(page.locator("dialog[open], :popover-open")).to_have_count(0)  # in the page, not over it
    stage.get_by_role("button", name="Close").click()
    expect(stage).to_have_count(0)
    expect(page.locator(".gallery-thumb").nth(2)).to_be_focused()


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
