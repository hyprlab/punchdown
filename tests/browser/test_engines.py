"""What is laid out differently from one browser to the next, in each of them."""

import pytest

from .conftest import DESKTOP, open_panel

TABLE = "Before.\n\n| Machine | For |\n| --- | --- |\n| [[pfSense]] | {} |\n\nAfter.".format(
    "Virtual machines " * 20
)


@pytest.fixture(params=["firefox", "webkit"])
def other(request, playwright, server, api):
    """A signed-in page in a browser that isn't Chromium."""
    engine = getattr(playwright, request.param).launch()
    context = engine.new_context(base_url=server.url, viewport=DESKTOP)
    context.add_cookies(api.cookies())
    yield context.new_page()
    engine.close()


def test_the_cells_of_a_table_hold_their_text(other, api):
    other.goto(f"/docs/{api.doc('Who is where', TABLE)}")
    form = open_panel(other, "e", "document")
    heights = form.locator(".editor-table tr").evaluate_all("all => all.map((row) => row.offsetHeight)")
    assert heights[0] > 30 and heights[1] > 70
    for area in form.locator(".editor-flow textarea").all():
        assert area.evaluate("e => e.scrollHeight <= e.clientHeight + 1")
    name = form.locator(".editor-table td textarea").first
    assert name.evaluate("e => e.scrollHeight") < 45  # on one line, whole
    # Under the one line of a cell, beside one with many.
    form.locator(".editor-table td").first.click(position={"x": 20, "y": heights[1] - 8})
    other.keyboard.type("!")
    assert name.input_value() == "[[pfSense]]!"
