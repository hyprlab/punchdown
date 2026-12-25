"""Landing on the dashboard, and the ways on from it."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import PHONE


@pytest.fixture()
def homelab(api):
    host = api.asset("pve1", interfaces=[{"ip": "10.0.20.5"}])
    api.asset("Jellyfin", "service", host_id=host)
    api.doc("Backup schedule")
    return host


def test_the_app_opens_on_it(page, homelab):
    page.locator(".brand").click()
    expect(page.locator(".page-title")).to_have_text("Welcome back, Ada")
    expect(page.locator(".sidebar .is-active")).to_have_text("Dashboard")
    page.locator(".host .guest").click()
    expect(page.locator("#pane h1.page-title")).to_have_text("Jellyfin")


def test_the_whole_card_leads_to_the_host(page, homelab):
    page.goto("/")
    page.locator(".host").click(position={"x": 6, "y": 6})
    expect(page.locator("#pane h1.page-title")).to_have_text("pve1")


def test_writing_what_is_missing(page, homelab):
    page.goto("/")
    page.get_by_role("button", name="Write about pve1").click()
    form = page.locator('#panel [data-form="document"]')
    expect(form).to_be_visible()
    expect(form).to_contain_text("pve1")
    form.locator('[name="title"]').fill("How pve1 is set up")
    page.keyboard.press("Control+Enter")
    expect(page).to_have_url(re.compile(r"/docs/\d+$"))
    page.goto("/")
    expect(page.locator(".rail")).to_have_count(0)


def test_on_a_phone(new_page, api, homelab):
    page = new_page(api, viewport=PHONE)
    page.goto("/")
    expect(page.locator(".host")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
