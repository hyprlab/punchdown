"""Links between records, written in their text.

[[Title]] links to the document or asset of that name, [[Title#Heading]] to a
part of it and [[Title|words]] shows other words. A document wins over an
asset of the same name. An ordinary Markdown link to /docs/12 or /assets/7
counts too, which is what the editor writes when a name isn't unique. Every
save records what the text links to (Link), which is where "Linked from"
comes from, and renaming a record rewrites the links that name it.
"""

import re
from dataclasses import dataclass

from flask import url_for
from sqlalchemy import func

from .library import Asset, Document, Link
from .models import db

# Not in code: see strip_code().
# In a table the | before the words is written \|, which is no part of the name.
WIKI = re.compile(r"\[\[([^\[\]|#\n]{1,200}?)(?:#([^\[\]|\n]{1,200}?))?(?:\\?\|([^\[\]\n]{1,200}))?\]\]")
ADDRESS = re.compile(r"\]\(/(docs|assets)/(\d{1,12})(?:[-#?][^)\s]*)?\)")
CODE = re.compile(r"(^|\n)(```|~~~).*?\n\2[^\n]*|`[^`\n]+`", re.S)
PREFIXES = {"docs": "document", "assets": "asset"}


@dataclass
class Target:
    """Where a [[link]] goes: a record, or nothing yet."""

    name: str
    record: Document | Asset | None

    @property
    def url(self) -> str:
        return url_of(self.record) if self.record else ""


def url_of(record: Document | Asset) -> str:
    endpoint = "documents.page" if record.type == "document" else "assets.page"
    return url_for(endpoint, record_id=record.id)


def strip_code(text: str) -> str:
    """The text without its code, where [[x]] and #x mean something else."""
    return CODE.sub(lambda m: m.group(1) or "", text)


def outside_code(text: str, change) -> str:
    """The text with change() applied to everything that isn't code."""
    out, at = [], 0
    for match in CODE.finditer(text):
        out += [change(text[at : match.start()]), match.group(0)]
        at = match.end()
    return "".join([*out, change(text[at:])])


def key(title: str) -> str:
    return " ".join(title.split()).lower()


def targets_in(text: str) -> set[str]:
    plain = strip_code(text)
    named = {key(m.group(1)) for m in WIKI.finditer(plain)}
    addressed = {f"{PREFIXES[m.group(1)]}:{int(m.group(2))}" for m in ADDRESS.finditer(plain)}
    return named | addressed


def resolve(names) -> dict[str, Target]:
    """Each name's record, looked up together."""
    wanted = {key(name): name for name in names}
    found = {k: Target(name, None) for k, name in wanted.items()}
    # Documents second, so they win.
    for model, column in ((Asset, Asset.name), (Document, Document.title)):
        for record in model.live().filter(func.lower(column).in_(wanted)).order_by(model.id.desc()):
            found[key(record.title)] = Target(record.title, record)
    return found


def record_links(*records: Document | Asset) -> None:
    """Write down what records' texts link to, in place of what they did."""
    for owner, column in (("document", Link.document_id), ("asset", Link.asset_id)):
        ids = [record.id for record in records if record.type == owner]
        if ids:
            Link.query.filter(column.in_(ids)).delete(synchronize_session=False)
    db.session.add_all(
        Link(target=target, **{f"{record.type}_id": record.id})
        for record in records
        for target in sorted(targets_in(record.body))
    )


def linked_from(record: Document | Asset) -> list[Document | Asset]:
    """The live records whose text links to this one."""
    names = {record.ref}
    winner = resolve([record.title])[key(record.title)].record
    if winner is not None and winner.ref == record.ref:
        names.add(key(record.title))
    sources = {link.source.ref: link.source for link in Link.query.filter(Link.target.in_(names))}
    sources.pop(record.ref, None)
    return sorted((s for s in sources.values() if s.deleted_at is None), key=lambda s: s.title.lower())


def linked_assets(text: str) -> list[Asset]:
    """The hardware and software a text links to, by name or by address."""
    targets = targets_in(text)
    named = [target.record for target in resolve(targets).values() if target.record]
    ids = [int(target.removeprefix("asset:")) for target in targets if re.fullmatch(r"asset:\d+", target)]
    found = {record.id: record for record in named if record.type == "asset"}
    found |= {asset.id: asset for asset in Asset.live().filter(Asset.id.in_(ids))}
    return sorted(found.values(), key=lambda asset: asset.name.lower())


def rename(old: str, new: str) -> list[Document | Asset]:
    """Point the [[links]] that name a record at its new name. Returns the
    records changed, so they are indexed again."""
    if key(old) == key(new) or resolve([old])[key(old)].record is not None:
        return []  # another record still answers to the old name

    def swap(match):
        if key(match.group(1)) != key(old):
            return match.group(0)
        return "[[" + new + match.group(0)[2 + len(match.group(1)) :]

    changed = []
    for link in Link.query.filter_by(target=key(old)):
        source = link.source
        text = outside_code(source.body, lambda part: WIKI.sub(swap, part))
        if source.type == "document":
            source.body = text
        else:
            source.notes = text
        changed.append(source)
    record_links(*changed)
    return changed


def insertion(record: Document | Asset) -> str:
    """What the editor writes to link to a record: its name in brackets when
    that finds it, its address when another record has the name."""
    target = resolve([record.title])[key(record.title)].record
    if target is not None and target.ref == record.ref and not re.search(r"[\[\]|#]", record.title):
        return f"[[{record.title}]]"
    label = re.sub(r"([\[\]])", r"\\\1", record.title)
    return f"[{label}]({url_of(record)})"
