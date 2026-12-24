"""Static files reach the browser versioned, so a redeploy is never served
from a stale cache. The JavaScript modules import each other by relative
paths, which carry no version; the import map in base.html adds it."""

import json
import os
import posixpath
import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "punchdown" / "static"
# The app's modules and the UI kit's, by path from the static folder.
MODULES = sorted(
    p.relative_to(STATIC).as_posix() for folder in ("js", "ui/js") for p in (STATIC / folder).glob("*.js")
)
# The specifier of every import "x", import ... from "x", export ... from "x",
# and dynamic import("x").
SPECIFIER = re.compile(
    r"""^\s*import\s*["']([^"']+)["']"""
    r"""|^\s*(?:import|export)\b[^;"']*?\bfrom\s*["']([^"']+)["']"""
    r"""|\bimport\(\s*["']([^"']+)["']""",
    re.M,
)


def page(client, path):
    html = client.get(path).data.decode()
    import_map = json.loads(re.search(r'<script type="importmap">(.*?)</script>', html, re.S).group(1))
    preloads = re.findall(r'<link rel="modulepreload" href="([^"]+)">', html)
    entries = re.findall(r'<script type="module" src="([^"]+)"></script>', html)
    return import_map["imports"], preloads, entries


def versioned(rel: str) -> str:
    return f"/static/{rel}?v={int(os.path.getmtime(STATIC / rel))}"


def imports_of(rel: str) -> list[str]:
    """The modules rel imports, as paths from the static folder."""
    text = (STATIC / rel).read_text(encoding="utf-8")
    specs = [next(g for g in groups if g) for groups in SPECIFIER.findall(text)]
    return [posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec)) for spec in specs]


def test_every_import_is_a_relative_path_to_a_module_here():
    for rel in MODULES:
        text = (STATIC / rel).read_text(encoding="utf-8")
        for groups in SPECIFIER.findall(text):
            spec = next(g for g in groups if g)
            assert re.fullmatch(r"\.{1,2}/[\w./-]+\.js", spec), f"{rel} imports {spec!r}"
        for target in imports_of(rel):
            assert target in MODULES, f"{rel} imports {target}, which is missing"


def test_the_kit_never_imports_the_app():
    for rel in MODULES:
        if rel.startswith("ui/"):
            assert all(t.startswith("ui/js/") for t in imports_of(rel)), rel


@pytest.mark.parametrize("path", ["/setup", "/login"])
def test_every_module_is_mapped_to_its_versioned_url(client, csrf, path):
    if path == "/login":
        client.post(
            "/setup", json={"username": "a@example.com", "password": "password1"}, headers={"X-CSRF": csrf}
        )
        client.post("/logout", headers={"X-CSRF": csrf})
    mapping, _, _ = page(client, path)
    assert mapping == {f"/static/{rel}": versioned(rel) for rel in MODULES}


def test_the_entry_and_its_modules_are_versioned_and_preloaded(client, csrf, admin):
    _, preloads, entries = page(client, "/")
    assert entries == [versioned("js/app.js")]
    reachable, queue = [], ["js/app.js"]
    while queue:
        rel = queue.pop(0)
        if rel not in reachable:
            reachable.append(rel)
            queue += imports_of(rel)
    assert sorted(preloads) == sorted(versioned(rel) for rel in reachable)
    assert "js/wizard.js" not in reachable


def test_the_wizard_page_loads_its_own_module(client):
    _, _, entries = page(client, "/setup")
    assert entries == [versioned("js/wizard.js"), versioned("js/app.js")]


def test_stylesheets_and_images_are_versioned(client, csrf, admin):
    html = client.get("/").data.decode()
    for url in re.findall(r'(?:href|src)="(/static/[^"]+)"', html):
        assert re.search(r"\?v=\d+$", url), url


@pytest.mark.parametrize("query", ["", "?v=1", "?v=nope", "CURRENT"])
def test_static_files_are_revalidated_on_every_use(client, query):
    url = versioned("ui/js/api.js") if query == "CURRENT" else "/static/ui/js/api.js" + query
    resp = client.get(url)
    assert resp.status_code == 200 and resp.headers["Cache-Control"] == "no-cache"


def test_a_missing_module_does_not_break_the_page(app, client, csrf, admin, monkeypatch):
    from punchdown import templating

    real = templating.IMPORT_RE

    class WithAGhost:
        def findall(self, text):
            return real.findall(text) + ["ghost.js"]

    monkeypatch.setattr(templating, "IMPORT_RE", WithAGhost())
    templating._js_assets.cache_clear()
    assert client.get("/").status_code == 200
    templating._js_assets.cache_clear()
