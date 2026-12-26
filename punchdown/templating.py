"""What every template can use: globals, the context processor, filters,
and the versioned URLs of the static files they link (static_url() for any
file, an import map for the JavaScript modules)."""

import os
import posixpath
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from flask import Flask, current_app, request, url_for

from . import auth, drives, files, find, guide, icons, links, maps, markdown, turnstile, updates
from .models import utcnow
from .security import csrf_token


def _version(filename: str) -> int:
    try:
        return int(os.path.getmtime(os.path.join(current_app.static_folder, filename)))
    except OSError:
        return 0


def static_url(filename: str) -> str:
    """Static URL with an mtime cache-buster, so a redeploy invalidates
    browser caches at once."""
    return url_for("static", filename=filename, v=_version(filename))


# import ... from "./x.js" or "../ui/js/x.js", the only forms the modules use:
# a relative path, resolved against the importing module's folder.
IMPORT_RE = re.compile(r"""^\s*import\s+(?:[^"';]+?\s+from\s+)?["'](\.{1,2}/[\w./-]+\.js)["']""", re.M)
ENTRY = "js/app.js"
# The app's modules, and the UI kit's.
JS_FOLDERS = ("js", "ui/js")


@lru_cache(maxsize=16)
def _js_assets(static: str, base: str, stamp: tuple) -> tuple[dict, tuple[str, ...]]:
    """The import map, and the versioned URLs of the entry module and every
    module it imports. Paths are relative to the static folder. Cached until
    a module changes."""
    versioned = {rel: f"{base}{rel}?v={int(mtime)}" for rel, mtime in stamp}
    graph, queue = [], [ENTRY]
    while queue:
        rel = queue.pop(0)
        path = Path(static) / rel
        # A missing module breaks the page's scripts, which check-code.py
        # reports; it must not break the page itself.
        if rel not in graph and path.is_file() and rel in versioned:
            graph.append(rel)
            here = posixpath.dirname(rel)
            queue += [
                posixpath.normpath(posixpath.join(here, spec))
                for spec in IMPORT_RE.findall(path.read_text(encoding="utf-8"))
            ]
    import_map = {"imports": {f"{base}{rel}": url for rel, url in versioned.items()}}
    return import_map, tuple(versioned[rel] for rel in graph)


def _js() -> tuple[dict, tuple[str, ...]]:
    static = current_app.static_folder
    # st_mtime, as static_url() reads it, so the versions agree.
    stamp = tuple(
        sorted(
            (f"{folder}/{e.name}", e.stat().st_mtime)
            for folder in JS_FOLDERS
            if os.path.isdir(os.path.join(static, folder))
            for e in os.scandir(os.path.join(static, folder))
            if e.name.endswith(".js")
        )
    )
    return _js_assets(static, url_for("static", filename=""), stamp)


def js_import_map() -> dict:
    """Every module's plain URL mapped to its versioned one. A module imports
    another by a relative path, which has no version on it; the browser looks
    the resolved URL up here, so a redeploy is never served from a stale cache."""
    return _js()[0]


def js_preloads() -> tuple[str, ...]:
    """The entry module and everything it imports, for modulepreload: fetched
    at once, rather than discovered one import at a time."""
    return _js()[1]


def ago(dt: datetime) -> str:
    seconds = int((utcnow() - dt).total_seconds())
    if seconds < 60:
        return "now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 7:
        return f"{days}d ago"
    if days < 365:
        return dt.strftime("%b %-d")
    return dt.strftime("%b %-d, %Y")


def day(text: str) -> str:
    """A stored date (2026-03-14) as people write it."""
    try:
        return datetime.fromisoformat(text).strftime("%b %-d, %Y")
    except ValueError:
        return text


def here(**changes) -> str:
    """This page's address with some of its query changed; None takes one out."""
    args = {**(request.view_args or {}), **request.args.to_dict(flat=False), **changes}
    return url_for(request.endpoint, **{key: value for key, value in args.items() if key != "partial"})


def as_chip(item) -> tuple:
    """(value, words, icon) for a chips field: of an asset, or a tag's name."""
    return (item, item, "") if isinstance(item, str) else (item.id, item.name, item.icon)


def init_app(app: Flask, version: str) -> None:
    from . import site  # it links static files through this module

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": csrf_token,
            "turnstile_site_key": (turnstile.config() or {}).get("site_key", ""),
            "allow_registration": auth.registration_open(),
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "source_url": app.config["SOURCE_URL"],
            "releases_url": updates.repo_page("releases"),
            "issues_url": updates.repo_page("issues"),
            "app_version": version,
            "icons_version": site.ICONS_VERSION,
            # The package name, which is also the container name in compose.
            "app_package": app.import_name,
        }

    app.add_template_global(static_url)
    app.add_template_global(icons.icon)
    app.add_template_global(js_preloads)
    app.add_template_global(js_import_map)
    app.add_template_filter(ago)
    app.add_template_global(here)
    app.add_template_filter(as_chip)
    app.add_template_filter(day)
    app.add_template_filter(drives.parse, "drives")
    app.add_template_filter(maps.parse, "map_rows")
    app.add_template_filter(files.url_of, "file_url")
    app.add_template_filter(files.face_url, "face_url")
    app.add_template_filter(markdown.summary, "summary")
    app.add_template_filter(links.url_of, "url_of")
    app.add_template_global(find.operators, "search_operators")
    app.add_template_global(guide.waiting, "guide_waits")
    app.add_template_global(guide.steps, "guide_steps")
