#!/usr/bin/env python3
"""Take the README's screenshots of the demo (seed-demo.py), into data/repo/.

    .venv/bin/python tools/screenshots.py            # all of them
    .venv/bin/python tools/screenshots.py dashboard  # one

The demo is made in a folder of its own and is gone afterwards.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.browser.conftest import Server  # noqa: E402

SIZE = {"width": 1440, "height": 900}


def dashboard(page: Page) -> None:
    page.goto("/")


def documents(page: Page) -> None:
    page.goto("/docs")


def add_hardware(page: Page) -> None:
    page.goto("/hardware")
    page.keyboard.press("a")
    page.locator("#panel .kind").first.wait_for()


def server(page: Page) -> None:
    page.goto("/hardware")
    page.get_by_role("link", name="atlas", exact=True).last.click()


def writing(page: Page) -> None:
    page.goto("/docs")
    page.get_by_role("link", name="Restore a virtual machine").last.click()
    page.wait_for_url("**/docs/*")
    page.keyboard.press("e")
    page.locator('#panel [data-form="document"]').wait_for()


SHOTS = {
    "dashboard": dashboard,
    "documents": documents,
    "add-hardware": add_hardware,
    "server": server,
    "writing": writing,
}


def take(url: str, names: list[str]) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--font-render-hinting=none"])
        page = browser.new_context(base_url=url, viewport=SIZE, device_scale_factor=2).new_page()
        page.set_default_timeout(8000)
        page.goto("/login")
        page.locator("[name=username]").fill("demo@example.com")
        page.locator("[name=password]").fill("punchdown-demo")
        page.locator("[name=password]").press("Enter")
        page.wait_for_url("**/")
        for name in names:
            SHOTS[name](page)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(500)
            page.screenshot(path=ROOT / f"data/repo/screenshot-{name}.png")
            print(name)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "DATA_DIR": folder, "WORKER_MINUTES": "0"}
        subprocess.run([sys.executable, str(ROOT / "tools/seed-demo.py")], env=env, check=True)
        with Server(Path(folder)) as server:
            take(server.url, sys.argv[1:] or list(SHOTS))
