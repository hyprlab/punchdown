"""The visual baseline: every page, and every settings section, on the
desktop and a phone, in light and dark. See visual.py for the comparison.

The data is fixed, dates included, so the pages look the same on every run.
Masked: the version and the links that name it, which change with each release,
the labels' codes, which hold the test server's port, and any paragraph with
<code> in it, which is drawn in the system's monospace font. Run with
tools/browser-tests.sh: the baselines hold the fonts of CI's container, so
anywhere else these tests are skipped.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import expect

from .conftest import DESKTOP, HERE, PHONE, Api, Server, open_panel, open_settings
from .visual import compare, needs_ci_fonts

# Between the breakpoints: 820px is past 1060 and 900, 640px past 700 too
# but not 560, so a media query applied out of order shows up here.
TABLET = {"width": 820, "height": 1000}
SMALL = {"width": 640, "height": 900}
ABOUT = [".about-version", ".about-links"]
MASKS = [*ABOUT, ".settings-nav-version", "p:has(code)", ".token-setup", ".label-qr"]
SECTIONS = [
    *("appearance", "account", "tokens", "tags", "labels", "import"),
    *("admin", "users", "backups", "encryption", "security", "about"),
]
GUIDE = """Swap a failed disk without taking the pool offline. #zfs

> [!WARNING] Check the serial number first
> Pulling the wrong disk degrades the pool twice.

## Find it

Run `zpool status` on [[pve1]] and note the name.

- [x] Order the disk
- [ ] Put it in bay 4

| Bay | Disk |
| --- | --- |
| 3 | IronWolf 8 TB |
| 4 | IronWolf 8 TB |

## Swap it

Pull the old one, wait ten seconds, and put the new one in.
"""


def photo(admin: Api) -> str:
    """The address of a photo that was sent, as a form's field holds it."""
    sent = {"file": (HERE / "rack.png").read_bytes()}
    headers = {"X-CSRF": admin.token}
    return admin.http.post(admin.base + "/files/photo", files=sent, headers=headers).json()["url"]


def fill(admin: Api) -> dict[str, int]:
    """A small library: what each page of the app looks like in use."""
    pve = admin.asset(
        "pve1",
        details={
            "maker": "Dell",
            "model": "PowerEdge R630",
            "serial": "7XK2Q13",
            "ram": "128",
            "purpose": "Runs the VMs",
        },
        interfaces=[{"name": "mgmt", "ip": "10.0.20.5", "mac": "d0:94:66:4a:1b:20"}],
        credentials=[{"label": "Web", "username": "root", "password": "hunter2"}],
        tags=["proxmox"],
    )
    admin.asset("core-sw", "switch", interfaces=[{"ip": "10.0.20.2"}], details={"maker": "Cisco"})
    vm = admin.asset("docker-01", "vm", host_id=pve, interfaces=[{"ip": "10.0.20.31"}])
    logo = admin.post("/artwork/use", {"source": "jellyfin.svg"})["icon"]
    admin.asset("Jellyfin", "service", host_id=vm, tags=["media"], icon=logo, photo=photo(admin))
    renews = (datetime.now(UTC) + timedelta(days=9)).date().isoformat()
    admin.asset("example.com", "domain", details={"renews": renews})
    doc = admin.doc("Replace a disk", GUIDE, assets=[pve], tags=["runbook"])
    admin.doc("Backup schedule", "Nightly at two, kept for thirty days.", tags=["backup"])
    admin.doc("Trunks between the switches", "What each port carries.", tags=["network/vlan"])
    admin.post(f"/records/document/{doc}/pin", {"pinned": True})
    gone = admin.doc("Old notes")
    admin.post(f"/records/document/{gone}/delete")
    return {"asset": pve, "doc": doc}


@pytest.fixture(scope="module")
def shots_server(tmp_path_factory):
    """One instance with fixed data for every shot in this module."""
    with Server(tmp_path_factory.mktemp("visual")) as server:
        admin = Api(server).setup()
        fill(admin)
        bob = admin.reader(server)
        with closing(sqlite3.connect(server.data_dir / "punchdown.db")) as db:
            db.execute("UPDATE users SET created_at = '2024-01-15 09:00:00.000000'")
            for table in ("documents", "assets"):
                db.execute(
                    f"UPDATE {table} SET created_at = datetime('2024-03-01', '+' || id || ' days'), "
                    "updated_at = datetime('2024-03-01', '+' || id || ' days')"
                )
            db.execute("UPDATE documents SET deleted_at = '2024-03-10 00:00:00' WHERE deleted_at IS NOT NULL")
            db.commit()
        yield server, {"admin": admin, "bob": bob}


@pytest.fixture(scope="module")
def fresh_server(tmp_path_factory):
    with Server(tmp_path_factory.mktemp("fresh")) as server:
        yield server


SHOTS = {}


def shot(name, viewport=DESKTOP, user="admin", fresh=False):
    def register(scene):
        SHOTS[name] = (viewport, user, fresh, scene)
        return scene

    return register


def settings(page, section=None, phone=False):
    if phone:
        page.get_by_role("button", name="Open menu").click()
    open_settings(page, section)


# ———— pages ————


@shot("login", user=None)
def _login(page):
    page.goto("/login")


@shot("register", user=None)
def _register(page):
    page.goto("/register")


@shot("setup-welcome", user=None, fresh=True)
def _setup(page):
    page.goto("/setup")


@shot("setup-account", user=None, fresh=True)
def _setup_account(page):
    page.goto("/setup")
    page.get_by_role("button", name="Get started").click()
    page.locator("#wiz-name").blur()


@shot("error-404")
def _error(page):
    page.goto("/no-such-page")


# The screens: name, address, and what to do there before the picture.
def add_server(page):
    open_panel(page, "a", "kinds").locator(".kind", has_text="Server").first.click()
    expect(page.locator('#panel [data-form="asset"]')).to_be_visible()


def choose_icon(page):
    form = open_panel(page, "e", "asset")
    expect(form.locator("[data-logos] img")).to_have_count(1)
    form.locator("[data-icon-field] .btn").first.click()
    page.locator("#icon-search").fill("server")
    expect(page.locator("#icon-status")).to_have_text("6 icons")
    expect(page.locator("#icon-results .glyph")).to_have_count(5)


def write(page):
    open_panel(page, "e", "document")
    expect(page.locator(".prose .callout").last).to_be_attached()


SCREENS = {
    "dashboard": ("/", None),
    "documents": ("/docs", None),
    "documents-cards": ("/docs?view=cards", None),
    "sort-menu": ("/docs?sort=title", lambda page: page.locator("#sort-menu .menubtn").click()),
    "hardware": ("/hardware", None),
    "software-cards": ("/software?view=cards", None),
    "document": ("/docs/1", None),
    "document-form": ("/docs/1", write),
    "asset": ("/assets/1", None),
    "asset-pictures": ("/assets/4", None),
    "icons": ("/assets/2", choose_icon),
    "kinds": ("/hardware", lambda page: open_panel(page, "a", "kinds")),
    "asset-form": ("/hardware", add_server),
    "search": ("/search?q=disk", None),
    "search-start": ("/search", None),
    "tags": ("/tags", None),
    "tag": ("/tags/runbook", None),
    "trash": ("/trash", None),
    "labels": ("/labels", None),
    "import": ("/import", None),
}
# On every size, and only on the desktop.
EVERYWHERE = [
    "dashboard",
    "documents",
    "document",
    "document-form",
    "asset",
    "asset-form",
    "icons",
    "search",
    "labels",
]


def scene_of(address, act):
    def scene(page):
        page.goto(address)
        if act:
            act(page)

    return scene


for _name, _screen in SCREENS.items():
    shot(_name)(scene_of(*_screen))
for _prefix, _viewport in (("phone", PHONE), ("tablet", TABLET), ("small", SMALL)):
    for _name in EVERYWHERE:
        shot(f"{_prefix}-{_name}", viewport=_viewport)(scene_of(*SCREENS[_name]))
shot("reader", user="bob")(scene_of("/assets/1", None))


@shot("phone-login", viewport=PHONE, user=None)
def _phone_login(page):
    page.goto("/login")


@shot("phone-drawer", viewport=PHONE)
def _phone_drawer(page):
    page.goto("/")
    page.get_by_role("button", name="Open menu").click()


@shot("phone-settings", viewport=PHONE)
def _phone_settings(page):
    page.goto("/")
    settings(page, phone=True)


for _section in SECTIONS:

    @shot(f"settings-{_section}")
    def _settings(page, section=_section):
        page.goto("/")
        settings(page, section)

    @shot(f"phone-settings-{_section}", viewport=PHONE)
    def _phone_section(page, section=_section):
        page.goto("/")
        settings(page, section, phone=True)


@pytest.mark.parametrize("theme", ["light", "dark"])
@needs_ci_fonts
@pytest.mark.parametrize("name", list(SHOTS))
def test_looks_unchanged(browser, shots_server, fresh_server, name, theme):
    viewport, user, fresh, scene = SHOTS[name]
    server, sessions = (fresh_server, {}) if fresh else shots_server
    context = browser.new_context(
        base_url=server.url,
        viewport=viewport,
        color_scheme=theme,
        reduced_motion="reduce",
        locale="en-US",
        timezone_id="UTC",
    )
    context.set_default_timeout(5000)
    errors = []
    try:
        if user:
            context.add_cookies(sessions[user].cookies())
        page = context.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        scene(page)
        page.wait_for_load_state("networkidle")
        page.evaluate("document.fonts.ready")
        page.mouse.move(0, 0)
        png = page.screenshot(
            animations="disabled", caret="hide", mask=[page.locator(selector) for selector in MASKS]
        )
    finally:
        context.close()
    assert not errors, errors
    compare(png, f"{name}-{theme}")
