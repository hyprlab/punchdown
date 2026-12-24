"""Hardware and software: adding it from the right, its page, its sign-ins,
the documents about it, its label, and adding several at once."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import card, choose, open_panel, type_own, wait_for_reload

ROOT = [{"label": "Web", "username": "root", "password": "hunter2"}]


@pytest.fixture()
def clipboard(new_page, api):
    return new_page(api, permissions=["clipboard-read", "clipboard-write"])


def copied(page) -> str:
    return page.evaluate("navigator.clipboard.readText()")


def test_adding_a_server(page, api, server):
    kinds = open_panel(page, "a", "kinds")
    kinds.get_by_label("Find a kind").fill("server")
    expect(kinds.locator(".kind:visible").first).to_contain_text("Server")
    page.keyboard.press("Enter")
    form = page.locator('#panel [data-form="asset"]')
    expect(form.locator(".panel-title")).to_have_text("New server")
    expect(form.get_by_label("Name", exact=True)).to_be_focused()
    form.get_by_label("Name", exact=True).fill("pve1")
    nets = form.locator('[data-rows="interfaces"]')
    nets.get_by_label("IP address").fill("10.0.20.5")
    nets.get_by_label("MAC address").fill("D0-94-66-4A-1B-20")
    nets.get_by_role("button", name="Add an address").click()
    expect(nets.get_by_label("IP address").nth(1)).to_be_focused()
    nets.get_by_label("IP address").nth(1).fill("10.0.99.5")
    logins = form.locator('[data-rows="credentials"]')
    type_own(page, logins.get_by_role("button", name="Username"), "root")
    secret = logins.get_by_label("Password", exact=True)
    secret.fill("hunter2")
    logins.get_by_role("button", name="Show the password").click()
    expect(secret).to_have_attribute("type", "text")
    choose(page, form.get_by_role("button", name="Memory"), "128")
    form.locator('[data-rows="extras"]').get_by_role("button", name="Add a field").click()
    type_own(page, form.get_by_role("button", name="Field name"), "Rack unit")
    form.get_by_label("Value", exact=True).fill("U12")
    page.keyboard.press("Control+Enter")
    expect(page).to_have_url(re.compile(rf"^{server.url}/assets/\d+$"))
    rail = page.locator(".rail")
    expect(rail.locator(".address .mono:not(.address-mac)")).to_have_text(["10.0.20.5", "10.0.99.5"])
    expect(rail.locator(".address-mac")).to_have_text("d0:94:66:4a:1b:20")
    expect(rail.locator(".fact", has_text="Rack unit")).to_contain_text("U12")
    expect(rail.locator(".fact", has_text="Memory")).to_contain_text("128 GB")
    assert "hunter2" not in page.content()


def test_no_kind_matches(page):
    kinds = open_panel(page, "a", "kinds")
    kinds.get_by_label("Find a kind").fill("toaster")
    expect(kinds.locator("#kind-none")).to_be_visible()
    expect(kinds.locator(".kind:visible")).to_have_count(0)


def test_a_field_that_is_wrong_says_which(page):
    page.goto("/hardware")
    open_panel(page, "a", "kinds").locator(".kind", has_text="Server").first.click()
    form = page.locator('#panel [data-form="asset"]')
    form.get_by_label("Name", exact=True).fill("pve1")
    form.get_by_label("MAC address").fill("d0:94")
    form.get_by_role("button", name="Add", exact=True).click()
    expect(form.locator("[data-error]")).to_contain_text("d0:94 is not a MAC address")


def test_a_password_is_fetched_when_asked_for(clipboard, api):
    asset = api.asset("pve1", credentials=ROOT)
    page = clipboard
    page.goto(f"/assets/{asset}")
    login = page.locator(".login")
    expect(login.locator("output")).to_have_text("••••••••")
    login.get_by_role("button", name="Show the password").click()
    expect(login.locator("output")).to_have_text("hunter2")
    login.locator("[data-login-show]").click()
    expect(login.locator("output")).to_have_text("••••••••")
    login.get_by_role("button", name="Copy the password").click()
    expect(login.locator("[data-login-copy]")).to_have_class(re.compile("is-copied"))
    assert copied(page) == "hunter2"
    login.get_by_role("button", name="Copy the username").click()
    page.wait_for_function("async () => await navigator.clipboard.readText() === 'root'")


def test_copying_without_a_secure_address(page, api):
    """Over plain HTTP on a LAN there is no navigator.clipboard."""
    asset = api.asset("pve1", interfaces=[{"ip": "10.0.20.5"}])
    page.add_init_script("Object.defineProperty(window, 'isSecureContext', { value: false })")
    page.goto(f"/assets/{asset}")
    page.get_by_title("Copy the address").click()
    expect(page.get_by_title("Copy the address")).to_have_class(re.compile("is-copied"))


def test_a_password_left_alone_stays(page, api):
    asset = api.asset("pve1", credentials=ROOT)
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    expect(form.get_by_label("Password", exact=True)).to_have_attribute("placeholder", "Unchanged")
    type_own(page, form.get_by_role("button", name="Username"), "admin")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".login")).to_contain_text("admin")
    page.get_by_role("button", name="Show the password").click()
    expect(page.locator(".login output")).to_have_text("hunter2")


def test_changing_its_kind_keeps_what_it_has(page, api):
    asset = api.asset("box", details={"serial": "7XK2", "form": "Rack mount"})
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    form.get_by_label("Kind").select_option(label="NAS")
    expect(form.locator('input[name="kind"]')).to_have_value("nas")
    expect(form.get_by_label("Serial")).to_have_value("7XK2")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".page-meta")).to_contain_text("NAS")


def test_what_runs_on_it(page, api):
    server = api.asset("pve1")
    guest = api.asset("docker-01", "vm")
    page.goto(f"/assets/{guest}")
    form = open_panel(page, "e", "asset")
    choose(page, form.get_by_label("Runs on", exact=True), "pve1")
    expect(page.locator("#choices-host_id")).to_be_hidden()
    expect(form.locator('[data-chips="host_id"] .chipin')).to_have_text("pve1")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    page.locator(".page-meta").get_by_role("link", name="pve1").click()
    expect(page.locator("#pane h1.page-title")).to_have_text("pve1")
    page.wait_for_load_state()
    runs = page.locator(".block", has_text="Runs here")
    expect(card(page, "docker-01")).to_be_visible()
    runs.get_by_role("button", name="Add").click()
    page.locator(".kind", has_text="Service").first.click()
    form = page.locator('#panel [data-form="asset"]')
    expect(form.locator('[data-chips="host_id"] .chipin')).to_have_text("pve1")
    form.locator(".chipin").get_by_role("button", name="Remove pve1").click()
    expect(form.locator('[data-chips="host_id"] .chipin')).to_have_count(0)
    assert server


def test_documents_about_it(page, api):
    asset = api.asset("pve1")
    api.doc("Replace a disk")
    api.doc("Something else")
    page.goto(f"/assets/{asset}")
    page.get_by_role("button", name="Attach").click()
    find = page.get_by_label("Find a document by title")
    expect(find).to_be_focused()
    find.fill("disk")
    expect(page.locator(".picks .pick")).to_have_text(["Replace a disk"])
    wait_for_reload(page, lambda: page.keyboard.press("Enter"))
    documents = page.locator(".block", has_text="Documents")
    expect(documents.locator(".row-title")).to_have_text(["Replace a disk"])
    documents.get_by_role("button", name="New document").click()
    form = page.locator('#panel [data-form="document"]')
    expect(form.locator('[data-chips="assets"] .chipin')).to_have_text("pve1")
    form.get_by_label("Title").fill("BIOS settings")
    page.keyboard.press("Control+s")
    expect(page.locator(".asset-chip")).to_have_text(["pve1"])
    page.locator(".asset-chip").click()
    expect(documents.locator(".row-title")).to_have_count(2)


def test_adding_several_at_once(page, server):
    page.goto("/guide")
    page.locator('.guide-kind[data-kind="server"]').click()
    row = page.locator(".guide-row")
    expect(row.get_by_label("Server name")).to_be_focused()
    page.keyboard.type("pve1")
    row.get_by_label("IP address").fill("10.0.20.5")
    page.keyboard.press("Enter")
    expect(page.locator(".guide-done a")).to_have_text("pve1")
    # What was just added can be what the next one runs on.
    page.locator('.guide-kind[data-kind="service"]').click()
    row.get_by_role("button", name="Add").click()
    expect(row.locator(".form-error")).to_be_visible()
    row.get_by_label("Service name").fill("Jellyfin")
    row.get_by_label("Runs on").select_option(label="pve1")
    row.get_by_role("button", name="Add").click()
    expect(page.locator(".guide-done a")).to_have_text(["pve1", "Jellyfin"])
    page.locator('.guide-kind[data-kind="switch"]').click()
    row.get_by_role("button", name="Remove this row").click()
    expect(row).to_have_count(0)
    page.get_by_role("link", name="Done").click()
    expect(page).to_have_url(server.url + "/hardware")


def test_a_row_not_saved_is_not_lost_by_leaving(page):
    page.goto("/guide")
    page.locator('.guide-kind[data-kind="server"]').click()
    page.keyboard.type("pve1")
    asked = []
    page.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    page.get_by_role("link", name="Done").click()
    page.wait_for_timeout(300)
    assert asked == ["beforeunload"]
    expect(page.get_by_label("Server name")).to_have_value("pve1")


def test_its_label(page, api):
    asset = api.asset("pve1", interfaces=[{"ip": "10.0.20.5"}], details={"serial": "7XK2"})
    page.goto(f"/assets/{asset}")
    page.get_by_role("link", name="Print a label").click()
    expect(page.locator("h1.page-title")).to_have_text("1 label")
    label = page.locator(".label")
    expect(label).to_contain_text("pve1")
    expect(label).to_contain_text("7XK2")
    box = label.bounding_box()
    assert abs(box["width"] / box["height"] - 4) < 0.02
    with page.expect_download() as download:
        page.get_by_title("Download PDF").click()
    assert download.value.path().read_bytes().startswith(b"%PDF")
    # On paper there are only the labels, an inch high and four wide.
    page.emulate_media(media="print")
    expect(page.locator(".sidebar")).to_be_hidden()
    expect(page.locator(".topbar")).to_be_hidden()
    box = label.bounding_box()
    assert (round(box["width"]), round(box["height"])) == (384, 96)
