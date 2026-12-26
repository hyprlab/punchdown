"""The sync button of one record. Tiles is a stand-in on a port of its own."""

import pytest
from playwright.sync_api import expect

from ..tiles import FakeTiles, Served, service
from .conftest import wait_for_reload


@pytest.fixture()
def tiles(api):
    """One service in both, whose purpose and page aren't the same."""
    fake = FakeTiles(service("w", "Karakeep", "https://keep.example.com", description="Bookmarks"))
    details = {"url": "https://keep.example.com", "purpose": "Bookmarks"}
    ident = api.asset("Karakeep", "service", details=details)
    with Served(fake) as served:
        api.post("/admin/tiles/connect", {"link": served.link})
        ways = {"tiles": "ask", "here": "ask"}
        api.post("/admin/tiles/bring", {"plan": {"matches": {"w": ident}}, "ways": ways, "save": True})
        fake.set("w", description="Read later")
        api.post(
            f"/assets/{ident}", {"name": "Karakeep", "details": {**details, "url": "https://k.example.com"}}
        )
        api.post("/admin/tiles/sync")
        fake.page = f"/assets/{ident}"
        yield fake


@pytest.fixture()
def pop(page, tiles):
    page.goto(tiles.page)
    page.get_by_role("button", name="Sync with Tiles").click()
    return page.locator("#sync-pop")


def test_pushing_one_field_and_pulling_the_rest(page, pop, tiles):
    said = pop.locator(".sync-said")
    expect(said).to_have_text("2 fields differ")
    address = pop.locator("li", has_text="Address")
    address.get_by_role("button", name="Use what Punchdown has").click()
    expect(page.locator("#toast")).to_have_text("1 field pushed to Tiles")
    expect(said).to_have_text("1 field differs")
    assert tiles.services["w"]["fields"]["url"] == "https://k.example.com"
    wait_for_reload(page, lambda: pop.get_by_role("button", name="Pull from Tiles").click())
    expect(page.locator(".page-lede")).to_have_text("Read later")
    button = page.get_by_role("button", name="Sync with Tiles")
    expect(button).not_to_have_class("has-dot")
    button.click()
    expect(said).to_have_text("Both are the same.")
    expect(pop.get_by_role("button", name="Push to Tiles")).to_be_disabled()


def test_a_way_of_its_own_and_disconnecting(page, pop, tiles):
    pop.get_by_label("Keep in sync").select_option("Only when I say so")
    expect(page.locator("#toast")).to_have_text("Saved")
    expect(pop.get_by_role("button", name="Sync now")).to_be_disabled()
    pop.get_by_role("button", name="Disconnect from Tiles").click()
    expect(page.locator("#sync-open")).to_be_hidden()
    page.locator("#toast").get_by_role("button", name="Undo").click()
    expect(page.locator("#sync-open")).to_be_visible()
    page.reload()
    page.locator("#sync-open").click()
    expect(pop.get_by_label("Keep in sync")).to_have_value("hand")


def test_tiles_being_down_is_said(page, tiles):
    tiles.down = True
    page.goto(tiles.page)
    page.locator("#sync-open").click()
    expect(page.locator("#sync-pop")).to_contain_text("can't read its services.yaml")
    expect(page.locator("#sync-pop").get_by_role("button", name="Pull from Tiles")).to_be_disabled()
