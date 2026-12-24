"""The icon libraries a person can choose from: everything Iconify has
(Material, Font Awesome and some 150 sets more) and the app logos of Dashboard
Icons. As in Tiles, whose icon chooser this is.

A browser is never sent to them itself. A search shows over a hundred icons, and
one request to Iconify for each gets the whole network rate limited; and who
looks at what is nobody else's business. They are asked for here, a set at a
time, made safe (svg.py) and kept on disk.
"""

import hashlib
import json
import os
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from . import svg

ICONIFY = "https://api.iconify.design"
LOGOS = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons"
LOGO_LIST = f"{LOGOS}@main/tree.json"

# Nothing else is asked for, so a name can't lead out of the cache's folder.
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
SEARCH_TTL, LIST_TTL = 3600, 86400
MOST_KEPT = 20_000  # about 400 bytes each
AT_ONCE = 100
TIMEOUT = 15
LOGO_MAX = 1024 * 1024


class RateLimited(Exception):
    """Iconify asked this network to wait."""


class IconLibrary:
    def __init__(self, folder: Path):
        self.icons, self.lists, self.drawn = folder / "iconify", folder / "lists", folder / "logos"
        self.wait_until = 0.0
        self.written = 0

    # ———— Asking ————

    def _ask(self, url: str, **params) -> dict:
        if time.time() < self.wait_until:
            raise RateLimited
        response = requests.get(url, params=params, timeout=TIMEOUT)
        if response.status_code == 429:
            told = response.headers.get("Retry-After", "")
            self.wait_until = time.time() + max(30, min(int(told) if told.isdigit() else 300, 3600))
            raise RateLimited
        response.raise_for_status()
        return response.json()

    def _kept(self, name: str, ttl: int, ask):
        """An answer kept for a while. An old one is better than none."""
        path = self.lists / f"{name}.json"
        found = _read(path)
        if found and time.time() - found["at"] < ttl:
            return found["data"]
        try:
            data = ask()
        except (RateLimited, requests.RequestException):
            if found:
                return found["data"]
            raise
        _write(path, {"at": time.time(), "data": data})
        return data

    def search(self, text: str, prefix: str = "", limit: int = 120) -> list[str]:
        """The names ("mdi:server") of the icons that go by a word."""
        params = {"query": text, "limit": limit, **({"prefix": prefix} if prefix else {})}
        name = hashlib.sha256(json.dumps(params).encode()).hexdigest()[:32]
        return self._kept(name, SEARCH_TTL, lambda: self._ask(f"{ICONIFY}/search", **params).get("icons", []))

    def logos(self) -> list[str]:
        """The file names of the app logos: plex.svg."""
        return self._kept("logos", LIST_TTL, lambda: _get(LOGO_LIST).json().get("svg", []))

    def logo(self, name: str) -> bytes:
        """One of them, by its file name, which the caller has checked."""
        path = self.drawn / name
        if path.is_file():
            return path.read_bytes()
        drawing = _get(f"{LOGOS}/svg/{name}").content
        if len(drawing) > LOGO_MAX or b"<svg" not in drawing:
            raise requests.RequestException(f"{name} is not a logo")
        _keep(path, drawing)
        return drawing

    # ———— Icons ————

    def glyphs(self, names: list[str]) -> tuple[dict[str, dict], bool]:
        """The drawings of these icons, and whether Iconify had to be left
        alone: then what isn't there may only be missing for now."""
        found, wanted = {}, defaultdict(list)
        for full in dict.fromkeys(names):
            prefix, _colon, name = full.partition(":")
            if not (NAME.fullmatch(prefix) and NAME.fullmatch(name)):
                continue
            entry = _read(self.icons / prefix / f"{name}.json")
            if entry is None:
                wanted[prefix].append(name)
            elif entry:
                found[full] = entry
        # A search can span forty sets, so they are asked for side by side.
        tasks = [
            (prefix, some[at : at + AT_ONCE])
            for prefix, some in wanted.items()
            for at in range(0, len(some), AT_ONCE)
        ]
        limited = False
        with ThreadPoolExecutor(max_workers=8) as pool:
            for entries, refused in pool.map(lambda task: self._fetch(*task), tasks):
                found |= entries
                limited = limited or refused
        return found, limited

    def _fetch(self, prefix: str, names: list[str]) -> tuple[dict[str, dict], bool]:
        try:
            data = self._ask(f"{ICONIFY}/{prefix}.json", icons=",".join(names))
        except (RateLimited, requests.RequestException) as problem:
            return {}, isinstance(problem, RateLimited)
        found = {}
        for name in names:
            entry = _entry(data, name) if isinstance(data, dict) else {}
            # One that isn't there is remembered as {}, not asked for again.
            _write(self.icons / prefix / f"{name}.json", entry)
            if entry:
                found[f"{prefix}:{name}"] = entry
        self.written += len(names)
        if self.written >= 500:
            self.written = 0
            self._prune()
        return found, False

    def _prune(self) -> None:
        kept = sorted(self.icons.glob("*/*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
        for path in kept[MOST_KEPT:]:
            path.unlink(missing_ok=True)


def _get(url: str) -> requests.Response:
    response = requests.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    return response


def _entry(data: dict, name: str) -> dict:
    raw = _resolved(data, name)
    body = svg.clean_body(raw.get("body", ""))
    if not body:
        return {}
    return {
        "body": body,
        "width": raw.get("width", data.get("width", 16)),
        "height": raw.get("height", data.get("height", 16)),
        **{key: raw.get(key, 0) for key in ("left", "top", "rotate")},
        **{key: bool(raw.get(key)) for key in ("hFlip", "vFlip")},
    }


def _resolved(data: dict, name: str, depth: int = 0) -> dict:
    """An icon in a set's answer, through the names it also goes by, each of
    which can turn or mirror it."""
    icon = (data.get("icons") or {}).get(name)
    if icon:
        return dict(icon)
    alias = (data.get("aliases") or {}).get(name)
    if not alias or depth > 8:
        return {}
    parent = _resolved(data, alias.get("parent", ""), depth + 1)
    parent["rotate"] = (parent.get("rotate", 0) + alias.get("rotate", 0)) % 4
    for flip in ("hFlip", "vFlip"):
        parent[flip] = bool(parent.get(flip)) != bool(alias.get(flip))
    return parent | {key: alias[key] for key in ("width", "height", "left", "top") if key in alias}


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, data) -> None:
    _keep(path, json.dumps(data).encode())


def _keep(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Two requests may want the same icon at once: each writes its own file.
    mine = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    mine.write_bytes(data)
    mine.replace(path)
