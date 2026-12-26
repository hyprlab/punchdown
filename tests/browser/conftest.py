"""Browser test fixtures.

Every test gets its own server (gunicorn, as in production, see serve.py) on
a free port with an empty data directory, so tests share nothing. Data is
arranged over HTTP with `Api`, the way the client itself talks to the server;
the browser is only used for what a person would do.

A page fails its test if any uncaught JavaScript error happens on it.
"""

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests

from .serve import GOOD_TOKEN

playwright_api = pytest.importorskip("playwright.sync_api")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DESKTOP = {"width": 1280, "height": 800}
PHONE = {"width": 390, "height": 844}
CSRF_RE = re.compile(r'name="csrf" content="([^"]+)"')

ADMIN = {"username": "admin@example.com", "password": "password1", "name": "Ada"}


def pytest_collection_modifyitems(items):
    for item in items:
        if HERE in Path(item.fspath).parents:
            item.add_marker(pytest.mark.browser)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Server:
    """The app in a gunicorn process of its own, with an empty data directory."""

    def __init__(self, data_dir: Path, **env):
        self.data_dir = data_dir
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.env = {"DATA_DIR": str(data_dir), "SECRET_KEY": "browser-tests", "WORKER_MINUTES": "0", **env}

    def __enter__(self):
        env = {**os.environ, **self.env}
        env.pop("WERKZEUG_RUN_MAIN", None)
        self.proc = subprocess.Popen(
            [sys.executable, str(HERE / "serve.py"), str(self.port)], cwd=ROOT, env=env
        )
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                if requests.get(self.url + "/healthz", timeout=1).ok:
                    return self
            except requests.RequestException:
                pass
            if self.proc.poll() is not None:
                raise RuntimeError("the test server exited")
            time.sleep(0.05)
        raise RuntimeError("the test server did not come up")

    def __exit__(self, *exc):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


class Api:
    """An HTTP client with its own session, for arranging data."""

    def __init__(self, server: Server):
        self.base = server.url
        self.http = requests.Session()
        self.token = CSRF_RE.search(self.http.get(self.base + "/login").text).group(1)

    def post(self, path: str, body: dict | None = None) -> dict:
        resp = self.http.post(self.base + path, json=body or {}, headers={"X-CSRF": self.token})
        assert resp.ok, f"{path}: {resp.status_code} {resp.text[:200]}"
        return resp.json() if resp.headers["Content-Type"] == "application/json" else {}

    def get(self, path: str) -> dict:
        resp = self.http.get(self.base + path, headers={"X-CSRF": self.token})
        assert resp.ok, f"{path}: {resp.status_code}"
        return resp.json()

    def setup(self, **fields) -> "Api":
        """Through the wizard, and past the guide after it."""
        self.post("/setup", {**ADMIN, "registration_open": True, **fields})
        self.post("/start")
        return self

    def login(self, username: str, password: str) -> "Api":
        resp = self.http.post(
            self.base + "/login",
            data={"_csrf": self.token, "username": username, "password": password},
            allow_redirects=False,
        )
        assert resp.status_code == 302, resp.status_code
        return self

    def doc(self, title: str, body: str = "", **more) -> int:
        return self.post("/docs", {"title": title, "body": body, **more})["id"]

    def docs(self, count: int, prefix: str = "Page") -> None:
        for n in range(count):
            self.doc(f"{prefix} {n:03d}")

    def asset(self, name: str, kind: str = "server", **more) -> int:
        return self.post("/assets", {"name": name, "kind": kind, **more})["id"]

    def reader(self, server: Server) -> "Api":
        """An account that can read and not edit, signed in."""
        bob = {"username": "bob@example.com", "password": "password1", "role": "viewer"}
        self.post("/admin/users", bob)
        return Api(server).login(bob["username"], bob["password"])

    def cookies(self) -> list[dict]:
        return [{"name": c.name, "value": c.value, "url": self.base} for c in self.http.cookies]


FAKE_TURNSTILE = (HERE / "fake_turnstile.js").read_text()


@pytest.fixture(scope="session")
def playwright():
    with playwright_api.sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def browser(playwright):
    """Chromium, or the one BROWSER names: firefox or webkit."""
    browser = getattr(playwright, os.environ.get("BROWSER") or "chromium").launch()
    yield browser
    browser.close()


@pytest.fixture()
def server(tmp_path):
    with Server(tmp_path / "data") as running:
        yield running


@pytest.fixture()
def api(server) -> Api:
    """The admin, set up through the wizard and signed in over HTTP."""
    return Api(server).setup()


@pytest.fixture(scope="session")
def css_usage():
    from .css_usage import CssUsage

    usage = CssUsage(os.environ.get("CSS_COVERAGE"))
    yield usage
    usage.write()


@pytest.fixture()
def new_page(browser, server, css_usage):
    """Make a page, optionally signed in as an Api's session.

    With stub_cloudflare, Cloudflare's widget script is replaced by
    fake_turnstile.js. It is off by default because routing any request turns
    off the browser's HTTP cache, and a reload that refetches the font lays
    the page out late.
    """
    contexts, errors, watched = [], [], []

    def make(api: Api | None = None, viewport=None, color_scheme="light", stub_cloudflare=False, **options):
        context = browser.new_context(
            base_url=server.url, viewport=viewport or DESKTOP, color_scheme=color_scheme, **options
        )
        context.set_default_timeout(5000)
        if stub_cloudflare:
            context.route(
                "https://challenges.cloudflare.com/**",
                lambda route: route.fulfill(
                    status=200,
                    content_type="text/javascript",
                    body=FAKE_TURNSTILE.replace("GOOD_TOKEN", GOOD_TOKEN),
                ),
            )
        if api is not None:
            context.add_cookies(api.cookies())
        page = context.new_page()
        page.on("pageerror", lambda err: errors.append(f"{page.url}: {err}"))
        watched.append(css_usage.watch(page))
        contexts.append(context)
        return page

    yield make
    for item in watched:
        css_usage.collect(item)
    for context in contexts:
        context.close()
    assert not errors, "JavaScript errors:\n" + "\n".join(errors)


@pytest.fixture()
def page(new_page, api):
    """The admin's browser, on the desktop, at the documents."""
    page = new_page(api)
    page.goto("/docs")
    return page


def card(page, title):
    """A record's card or row in a list, or its search result."""
    return page.locator("article.card, article.row, article.hit").filter(
        has=page.locator(".card-link", has_text=title)
    )


def pointer_offset(host):
    """How far a host's pointer (its ::after) is from the host's center, in px."""
    return host.evaluate(
        """e => { const s = getComputedStyle(e, '::after');
                  return Math.round(parseFloat(s.left) + parseFloat(s.width) / 2 - e.offsetWidth / 2); }"""
    )


def open_record(page, title):
    """Go to a record's page from the list, and wait until it shows."""
    card(page, title).locator(".card-link").click()
    playwright_api.expect(page.locator("#pane h1.page-title")).to_have_text(title)
    page.wait_for_load_state()  # its scripts have run


def open_panel(page, key: str, form: str):
    """Press the key that opens a form in the panel, and wait for the form."""
    page.keyboard.press(key)
    opened = page.locator(f'#panel [data-form="{form}"]')
    playwright_api.expect(opened).to_be_visible()
    return opened


def open_settings(page, section: str | None = None):
    page.locator(".sidebar-foot").get_by_role("button", name="Settings").click()
    playwright_api.expect(page.locator("#settings-modal")).to_be_visible()
    if section:
        page.locator(f'.settings-navitem[data-section="{section}"]').click()
        playwright_api.expect(page.locator(f'.settings-pane[data-pane="{section}"]')).to_be_visible()


# Short enough that the Admin pane overflows.
SHORT = {"width": 1280, "height": 420}


def scroll_partway(pane) -> int:
    """Scroll a pane as far as 250px, or as far as it goes, and say where."""
    reach = pane.evaluate("p => p.scrollHeight - p.clientHeight")
    assert reach > 0, "the pane has nothing to scroll"
    target = min(250, reach)
    pane.evaluate(f"p => p.scrollTop = {target}")
    return target


def wait_for_reload(page, action):
    """Run an action that reloads the page, and wait until the new one has run its scripts."""
    with page.expect_navigation(wait_until="load"):
        action()


def choose(page, button, *names):
    """Open a dropdown and tick what is on its list."""
    button.click()
    for name in names:
        start = re.escape(name).replace("/", r"\/")  # which ends a pattern in a selector
        page.locator(".choices:popover-open").get_by_role(
            "checkbox", name=re.compile(rf"^{start}(\s|$)")
        ).check()


def type_own(page, button, text):
    """Open a dropdown and type what isn't on its list."""
    button.click()
    page.locator(".choices:popover-open").get_by_label("Find or add").fill(text)
    page.keyboard.press("Enter")
    if page.locator(".choices:popover-open").count():  # where only one can be, that closed it
        page.keyboard.press("Escape")
