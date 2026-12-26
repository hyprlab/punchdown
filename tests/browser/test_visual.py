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

import pytest
from playwright.sync_api import expect

from .conftest import DESKTOP, PHONE, Api, Server, open_panel, open_settings
from .sample import CSV, fill
from .visual import compare, needs_ci_fonts
from .waiting import start_from, tiles_server  # noqa: F401  (a fixture)

# Between the breakpoints: 820px is past 1060 and 900, 640px past 700 too
# but not 560, so a media query applied out of order shows up here.
TABLET = {"width": 820, "height": 1000}
SMALL = {"width": 640, "height": 900}
ABOUT = [".about-version", ".about-links"]
MASKS = [*ABOUT, ".settings-nav-version", "p:has(code)", ".token-setup", ".label-qr"]
SECTIONS = [
    *("appearance", "account", "tokens", "tags", "labels", "import", "tiles"),
    *("admin", "users", "backups", "encryption", "security", "about"),
]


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


def shot(name, viewport=DESKTOP, user="admin", fresh=False, on="shots_server"):
    def register(scene):
        SHOTS[name] = (viewport, user, "fresh_server" if fresh else on, scene)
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


def guided(page):
    expect(page.locator("#guide-body .guide")).to_be_visible()


def guided_form(page):
    page.locator("#guide-body .kind", has_text="Server").click()
    expect(page.locator("#panel .guide-tips")).to_be_visible()


GUIDE = ("basics", "bring", "hardware", "software", "documents", "find")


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
    "document-new": ("/docs", start_from),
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
    **{f"guide-{step}": (f"/?guide={step}", guided) for step in GUIDE},
    "guide-form": ("/?guide=hardware", guided_form),
}
# On every size, and only on the desktop.
EVERYWHERE = [
    "dashboard",
    "documents",
    "document",
    "document-form",
    "document-new",
    "asset",
    "asset-form",
    "icons",
    "search",
    "labels",
    "guide-basics",
    "guide-form",
    "guide-software",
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


def import_csv(page, phone):
    page.goto("/")
    settings(page, "import", phone=phone)
    page.get_by_role("button", name="Import a CSV file").click()
    page.locator("#csv-file").set_input_files({"name": "list.csv", "mimeType": "text/csv", "buffer": CSV})
    expect(page.locator("#csv-columns li").first).to_be_visible()


for _prefix, _size in (("", DESKTOP), ("phone-", PHONE)):

    @shot(f"{_prefix}settings-csv-columns", viewport=_size)
    def _csv_columns(page, phone=bool(_prefix)):
        import_csv(page, phone)

    @shot(f"{_prefix}settings-csv-check", viewport=_size)
    def _csv_check(page, phone=bool(_prefix)):
        import_csv(page, phone)
        for step in ("Say what these mean", "Check what it brings"):
            page.locator("#csv-next").click()
            expect(page.get_by_role("heading", name=step)).to_be_visible()


for _prefix, _size in (("", DESKTOP), ("phone-", PHONE)):

    @shot(f"{_prefix}tiles", viewport=_size, on="tiles_server")
    def _tiles(page):
        page.goto("/tiles")
        for button in page.locator(".row--tiles .select").all():
            expect(button).to_be_enabled()

    @shot(f"{_prefix}settings-tiles-matches", viewport=_size, on="tiles_server")
    def _tiles_matches(page, phone=bool(_prefix)):
        page.goto("/")
        settings(page, "tiles", phone=phone)
        page.locator("#tiles-open").click()
        expect(page.locator("#tiles-matches li")).to_have_count(2)


@pytest.mark.parametrize("theme", ["light", "dark"])
@needs_ci_fonts
@pytest.mark.parametrize("name", list(SHOTS))
def test_looks_unchanged(browser, request, name, theme):
    viewport, user, on, scene = SHOTS[name]
    found = request.getfixturevalue(on)
    server, sessions = (found, {}) if on == "fresh_server" else found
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
