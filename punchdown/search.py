"""Finding records: running a parsed query (query.py) against the index
(index.py), ranking what it finds, and what to narrow it by."""

import difflib
import re
from dataclasses import dataclass, field
from datetime import timedelta

from markupsafe import Markup, escape
from sqlalchemy import and_, false, func, or_, text

from . import tagging
from .catalog import FAMILIES, KINDS, find_kind
from .library import MODELS, Asset, Document
from .links import key
from .markdown import summary
from .models import db, utcnow
from .query import Query, Token, days, quoted

# Put around a match by SQLite, then made <mark> once the rest is escaped.
OPEN, CLOSE = "\x02", "\x03"
# How much a match counts by where it is: title, tags, extra, body.
WEIGHTS = "0, 12.0, 6.0, 4.0, 1.0"
FACET_TAGS, FACET_ASSETS = 12, 8


@dataclass
class Hit:
    record: Document | Asset
    title: Markup
    snippet: Markup


@dataclass
class Results:
    query: Query
    hits: list[Hit] = field(default_factory=list)
    # (heading, [(words, token, count, chosen)])
    facets: list[tuple[str, list[tuple]]] = field(default_factory=list)
    types: list[tuple] = field(default_factory=list)
    suggestion: str = ""


# ———— The words ————


def _phrase(words: str) -> str:
    """A word or phrase for FTS5, quoted so nothing in it is an operator.
    The last word may go on: "prox" finds Proxmox."""
    return '"' + words.replace('"', " ") + '" *'


def _match(expression: str) -> dict[str, tuple[float, str, str]]:
    """ref: (rank, title, snippet) for what the index finds, best first."""
    sql = text(
        f"SELECT ref, bm25(search_index, {WEIGHTS}) AS score,"
        " highlight(search_index, 1, :open, :close), snippet(search_index, 4, :open, :close, '…', 28)"
        " FROM search_index WHERE search_index MATCH :match ORDER BY score"
    )
    rows = db.session.execute(sql, {"match": expression, "open": OPEN, "close": CLOSE})
    return {ref: (score, title, snippet) for ref, score, title, snippet in rows}


def _inside(words: list[str]) -> dict[str, tuple[float, str, str]]:
    """Matches in the middle of a word ("mox" in Proxmox), which the index
    can't see: tried only when it finds nothing."""
    where = " AND ".join(
        f"(title LIKE :w{n} ESCAPE '\\' OR extra LIKE :w{n} ESCAPE '\\' OR body LIKE :w{n} ESCAPE '\\')"
        for n in range(len(words))
    )
    values = {f"w{n}": "%" + _escape_like(word) + "%" for n, word in enumerate(words)}
    rows = db.session.execute(text(f"SELECT ref, title FROM search_index WHERE {where}"), values)
    return {ref: (0.0, title, "") for ref, title in rows}


def _escape_like(word: str) -> str:
    return word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _word_matches(query: Query) -> dict | None:
    """What the query's words find, or None when it has none: every record."""
    wanted = [_phrase(word) for word in query.words]
    wanted += [
        f"title : {_phrase(t.value)}" for t in query.filters if t.operator == "title" and not t.negated
    ]
    if not wanted:
        return None
    found = _match(" AND ".join(wanted))
    return found or (_inside(query.words) if query.words else {})


def _excluded(query: Query) -> set[str]:
    refs: set[str] = set()
    for token in query.filters:
        if token.negated and token.operator in ("", "title"):
            column = "title : " if token.operator else ""
            refs |= _match(column + _phrase(token.value)).keys()
    return refs


# ———— The filters ————


def _by_type(model, value: str):
    if value.startswith("doc"):
        return model.id.isnot(None) if model is Document else false()
    if model is Document or value not in FAMILIES:
        return false()
    return Asset.kind.in_([kind.key for kind in KINDS.values() if kind.family == value])


def _by_kind(model, value: str):
    kind = find_kind(value)
    return Asset.kind == kind.key if model is Asset and kind else false()


def _by_asset(model, value: str):
    """Documents about an asset, and assets that run on it."""
    named = and_(func.lower(Asset.name) == key(value), Asset.deleted_at.is_(None))
    if model is Document:
        return Document.assets.any(named)
    ids = [row.id for row in db.session.query(Asset.id).filter(named)]
    return or_(Asset.host_id.in_(ids), Asset.id.in_(ids))


def _by_state(model, value: str):
    states = {"pinned": model.pinned.is_(True), "untagged": ~model.tags.any()}
    joined = model.assets.any() if model is Document else model.documents.any()
    states["loose"] = ~joined
    return states.get(value, false())


def _by_age(model, value: str):
    span = days(value)
    return model.updated_at >= utcnow() - timedelta(days=span) if span else false()


FILTERS = {
    "tag": lambda model, value: tagging.tagged(model, tagging.clean(value)),
    "type": _by_type,
    "kind": _by_kind,
    "on": _by_asset,
    "is": _by_state,
    "edited": _by_age,
}


def _conditions(model, tokens: list[Token]):
    for token in tokens:
        if token.operator in FILTERS:
            condition = FILTERS[token.operator](model, token.value.lower())
            yield ~condition if token.negated else condition


# ———— Putting it together ————


def _records(query: Query, found: dict | None) -> list:
    excluded, records = _excluded(query), []
    for name, model in MODELS.items():
        rows = model.live().filter(*_conditions(model, query.filters))
        if found is not None:
            ids = [int(ref.partition(":")[2]) for ref in found if ref.startswith(name + ":")]
            rows = rows.filter(model.id.in_(ids))
        records += [record for record in rows if record.ref not in excluded]
    if found is None:
        return sorted(records, key=lambda r: r.updated_at, reverse=True)
    return sorted(records, key=lambda r: found[r.ref][0])


def _marked(marked_text: str) -> Markup:
    safe = str(escape(marked_text)).replace(OPEN, "<mark>").replace(CLOSE, "</mark>")
    return Markup(safe)


def _hit(record, found: dict | None) -> Hit:
    _score, title, snippet = (found or {}).get(record.ref, (0, record.title, ""))
    if OPEN not in snippet:
        # Found by its title, its tags or a field: show how it starts instead.
        snippet = summary(record.body) if record.type == "document" else ""
    return Hit(record, _marked(title), _marked(snippet))


def run(query: Query, limit: int, offset: int = 0) -> Results:
    if query.empty:
        return Results(query)
    found = _word_matches(query)
    records = _records(query, found)
    results = Results(query, [_hit(record, found) for record in records[offset : offset + limit]])
    results.types = _types(query, found)
    results.facets = _facets(query, records)
    if not records and query.words:
        results.suggestion = _suggest(query)
    return results


def _types(query: Query, found: dict | None) -> list[tuple]:
    """(words, query, count, chosen) for All, Documents, Hardware and
    Software: counted without type: and kind:, so choosing one shows what the
    others hold."""
    others = [t for t in query.tokens if t.operator not in ("type", "kind")]
    rest = Query(tokens=others)
    counts = dict.fromkeys(("document", *FAMILIES), 0)
    for record in _records(rest, found):
        counts[record.type if record.type == "document" else record.spec.family] += 1
    chosen = next((name for name in counts if f"type:{name}" in query), "")
    base = rest.adding("").strip()
    rows = [("All", base, sum(counts.values()), not chosen)]
    names = {"document": "Documents", **FAMILIES}
    return rows + [(names[n], rest.adding(f"type:{n}"), count, n == chosen) for n, count in counts.items()]


def _facets(query: Query, records: list) -> list[tuple[str, list[tuple]]]:
    """What the results have in common, to narrow them by."""
    kinds: dict[str, int] = {}
    assets: dict[str, int] = {}
    for record in records:
        if record.type == "asset":
            kinds[record.kind] = kinds.get(record.kind, 0) + 1
        for asset in record.live_assets if record.type == "document" else []:
            assets[asset.name] = assets.get(asset.name, 0) + 1
    rows = {
        "Kind": [(KINDS[kind].label, f"kind:{kind}", n) for kind, n in _most(kinds)],
        "Tags": [(name, f"tag:{name}", n) for name, n in tagging.alongside(records)[:FACET_TAGS]],
        "Connected to": [(name, quoted("on", name), n) for name, n in _most(assets)[:FACET_ASSETS]],
    }
    return [
        (heading, [(words, token, count, token in query) for words, token, count in found])
        for heading, found in rows.items()
        if found
    ]


def _most(counts: dict[str, int]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda item: (-item[1], item[0].lower()))


def _suggest(query: Query) -> str:
    """The query with its unknown words as the nearest known ones, or "".
    Read from the records' own text, since the index holds only stems."""
    texts = db.session.execute(
        text("SELECT title || ' ' || tags || ' ' || extra || ' ' || body FROM search_index")
    )
    known = {word for row in texts for word in re.findall(r"[^\W\d_]{4,}", row[0].lower())}
    swapped = query.raw
    for word in query.words:
        near = difflib.get_close_matches(word.lower(), known, n=1, cutoff=0.72) if len(word) > 3 else []
        if near and near[0] != word.lower():
            swapped = swapped.replace(word, near[0])
    return swapped if swapped != query.raw else ""
