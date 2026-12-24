"""Every make and model there is to pick from, far more than a form can hold:
the form asks for what matches as the person types (assets.models).

Each list is a text file in models/ to read and correct by hand: a maker in
brackets, its models under it one to a line, and after a tab what a model is
where its name doesn't say. Where they come from is in docs/CREDITS.md.
"""

import re
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import NamedTuple

LISTS = Path(__file__).parent / "models"
# Fields with a list of their own, and no field for the maker beside them.
WHOLE = {"battery", "board", "cpu", "gpu", "os", "psu"}
# Kinds whose makes and models are in more than their own list: a server is
# often a small PC, and one box can be a router or a firewall.
ALSO = {"server": ("pc",), "pc": ("server",), "router": ("firewall",), "firewall": ("router",)}
MOST = 60


class Model(NamedTuple):
    maker: str
    name: str
    hint: str = ""

    @property
    def whole(self) -> str:
        return f"{self.maker} {self.name}".strip()


def plain(text: str) -> str:
    """Without spaces and punctuation, so "i5 8500t" finds "Core i5-8500T"."""
    return re.sub(r"[^0-9a-z+]", "", text.lower())


@cache
def _read(name: str) -> tuple[tuple[str, Model], ...]:
    """A list's models, each with the text it is found by."""
    maker, found = "", []
    for line in (LISTS / f"{name}.txt").read_text("utf-8").splitlines():
        if line.startswith("["):
            maker = line.strip("[]")
        elif line:
            model = Model(maker, *line.split("\t"))
            found.append((plain(model.whole + model.hint), model))
    return tuple(found)


@cache
def lists_for(kind: str, key: str) -> tuple[str, ...]:
    """The lists a field picks from, none for most fields."""
    there = sorted(path.stem for path in LISTS.glob("*.txt"))
    if key in WHOLE:
        return (key,)
    if key not in ("maker", "model"):
        return ()
    if kind == "other_hardware":
        return tuple(name for name in there if name not in WHOLE)
    return (kind, *ALSO.get(kind, ())) if kind in there else ()


@cache
def _every(kind: str, key: str) -> tuple[tuple[str, Model], ...]:
    """What a field can be: the models of its lists, or their makers."""
    rows = [row for name in lists_for(kind, key) for row in _read(name)]
    if key != "maker":
        return tuple(rows)
    makers = dict.fromkeys(model.maker for _text, model in rows)
    return tuple((plain(maker), Model(maker, "")) for maker in makers)


def count(kind: str, key: str) -> int:
    return len(_every(kind, key))


@cache
def _makers(kind: str) -> dict[str, str]:
    """Who makes a model, by its name. The first list wins: a kind's own."""
    found: dict[str, str] = {}
    for _text, model in _every(kind, "model"):
        found.setdefault(model.name.lower(), model.maker)
    return found


def maker_of(kind: str, model: str) -> str:
    return _makers(kind).get(model.lower(), "")


def search(kind: str, key: str, query: str, maker: str = "") -> tuple[list[Model], int]:
    """The best matches for all the words of a query, and how many more there
    are. Only a maker's own, where it has any that match."""
    words = [word for word in map(plain, query.split()) if word]
    found = [row for row in _every(kind, key) if all(word in row[0] for word in words)]
    own = [row for row in found if row[1].maker.lower() == maker.lower()] if maker else []
    ranked = sorted(own or found, key=lambda row: _rank(row[1], words))
    return [model for _text, model in ranked[:MOST]], max(0, len(ranked) - MOST)


def _rank(model: Model, words: Iterable[str]) -> int:
    """0 for the very thing typed, 1 where it is how the name begins, 2 where
    each word begins one of the name's, 3 for the rest."""
    typed = "".join(words)
    names = (plain(model.name or model.maker), plain(model.whole))
    if typed in names:
        return 0
    if any(name.startswith(typed) for name in names):
        return 1
    parts = [plain(part) for part in re.split(r"[\s\-/()]+", model.whole)]
    return 2 if all(any(part.startswith(word) for part in parts) for word in words) else 3
