"""Tags: reading them from a field or a text, putting them on a record, and
what is found through them.

A document's tags are those given in its tags field and those written as #tag
in its text. A tag with a slash is nested: network/vlan is counted and found
under network as well.
"""

import re

from sqlalchemy import func, or_, select

from .library import Asset, Document, Tag, asset_tags, document_tags
from .links import outside_code, strip_code
from .models import db
from .validation import refuse

MAX_TAG = 80
MAX_TAGS = 40
# As in Obsidian: a letter somewhere, so #1 stays a number, and nothing
# before the # but a space or an opening bracket, so a URL's # isn't a tag.
INLINE = re.compile(r"(?:^|(?<=[\s(\[,;]))#([\w][\w/-]*)")


def clean(raw: str) -> str:
    """A tag as it is stored, or "" for something that isn't one."""
    words = re.sub(r"[^\w/-]+", "-", raw.strip().lstrip("#").lower())
    parts = [part.strip("-") for part in words.split("/")]
    name = "/".join(part for part in parts if part)
    return name if re.search(r"[^\W\d_]", name) else ""


def clean_list(raw) -> list[str]:
    names = {clean(str(item)) for item in raw} if isinstance(raw, list) else set()
    names.discard("")
    if any(len(name) > MAX_TAG for name in names):
        refuse(f"A tag can be at most {MAX_TAG} characters.")
    if len(names) > MAX_TAGS:
        refuse(f"A record can have at most {MAX_TAGS} tags.")
    return sorted(names)


def inline(text: str) -> set[str]:
    found = {clean(m.group(1)) for m in INLINE.finditer(strip_code(text))}
    return {name for name in found if name and len(name) <= MAX_TAG}


def ensure(names) -> dict[str, Tag]:
    """The tags by these names, made where they are new."""
    names = set(names)
    found = {tag.name: tag for tag in Tag.query.filter(Tag.name.in_(names))}
    for name in names - found.keys():
        found[name] = Tag(name=name)
        db.session.add(found[name])
    db.session.flush()
    return found


def tag_document(document: Document, given: list[str]) -> None:
    written = inline(document.body)
    tags = ensure(written | set(given))
    db.session.execute(document_tags.delete().where(document_tags.c.document_id == document.id))
    rows = [
        {"document_id": document.id, "tag_id": tag.id, "inline": name not in given}
        for name, tag in tags.items()
    ]
    if rows:
        db.session.execute(document_tags.insert(), rows)
    db.session.expire(document, ["tags"])


def given_tags(document: Document) -> list[str]:
    """The tags in a document's tags field: not those in its text."""
    query = (
        select(Tag.name)
        .join(document_tags)
        .where(document_tags.c.document_id == document.id, document_tags.c.inline.is_(False))
    )
    return sorted(db.session.scalars(query))


def tag_asset(asset: Asset, given: list[str]) -> None:
    asset.tags = list(ensure(given).values())


def sweep() -> None:
    """Forget tags nothing has, but for those made on purpose. Records in the
    trash still hold theirs."""
    used = select(document_tags.c.tag_id).union(select(asset_tags.c.tag_id))
    Tag.query.filter(Tag.id.not_in(used), Tag.kept.is_(False)).delete(synchronize_session=False)


# ———— Finding by tag ————


def under(name: str):
    """The condition for a tag or one nested in it."""
    return or_(Tag.name == name, Tag.name.startswith(name + "/", autoescape=True))


def tagged(model, name: str):
    """The condition for a record with the tag, or one nested in it."""
    return model.tags.any(under(name))


def counts() -> dict[str, int]:
    """How many live records have each tag, most used first."""
    totals: dict[str, int] = {}
    for model, table in ((Document, document_tags), (Asset, asset_tags)):
        column = table.c.document_id if model is Document else table.c.asset_id
        rows = (
            db.session.query(Tag.name, func.count())
            .join(table, table.c.tag_id == Tag.id)
            .join(model, model.id == column)
            .filter(model.deleted_at.is_(None))
            .group_by(Tag.name)
        )
        for name, count in rows:
            totals[name] = totals.get(name, 0) + count
    return dict(sorted(totals.items(), key=lambda item: (-item[1], item[0])))


def everything() -> dict[str, int]:
    """Every tag there is by name, with its count: 0 for one made in Settings
    that nothing has yet."""
    counted = counts()
    unused = (tag.name for tag in Tag.query.filter(Tag.kept.is_(True)))
    return dict(sorted((dict.fromkeys(unused, 0) | counted).items()))


def make(raw) -> Tag:
    """A tag to pick from later, on nothing yet."""
    name = clean(str(raw or ""))
    if not name or len(name) > MAX_TAG:
        refuse("Give the tag a name with at least one letter in it.")
    tag = ensure([name])[name]
    if tag.kept or name in counts():
        refuse(f"There is a tag called {name} already.", 409)
    tag.kept = True
    return tag


def alongside(records, name: str = "") -> list[tuple[str, int]]:
    """The other tags on some records, most common first: what to narrow by,
    and what a tag usually goes with."""
    totals: dict[str, int] = {}
    for record in records:
        for tag in record.tags:
            if tag.name != name:
                totals[tag.name] = totals.get(tag.name, 0) + 1
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))


def related(document: Document, skip: set[str], limit: int = 6) -> list[tuple[Document, list[str]]]:
    """Documents that share tags or assets with this one, and what they
    share, closest first. skip holds refs already shown as links."""
    names = [tag.name for tag in document.tags]
    asset_ids = [asset.id for asset in document.live_assets]
    if not names and not asset_ids:
        return []
    shares = or_(Document.tags.any(Tag.name.in_(names)), Document.assets.any(Asset.id.in_(asset_ids)))
    found = []
    for other in Document.live().filter(Document.id != document.id, shares):
        if other.ref in skip:
            continue
        # An asset in common says more than a tag, so it is listed first and counts double.
        assets = [asset.name for asset in other.live_assets if asset.id in asset_ids]
        tags = ["#" + tag.name for tag in other.tags if tag.name in names]
        found.append((len(assets) * 2 + len(tags), other, assets + tags))
    found.sort(key=lambda row: (-row[0], row[1].title.lower()))
    return [(other, shared) for _score, other, shared in found[:limit]]


# ———— Renaming ————


def rename(old: str, new: str) -> list[Document | Asset]:
    """Give a tag, and those nested in it, a new name on every record; ""
    takes it off. Returns the records changed. Links to it made in a text
    follow, since the text is what makes the tag."""

    def renamed(name: str) -> str:
        if name == old:
            return new
        return f"{new}/{name[len(old) + 1 :]}".strip("/") if name.startswith(old + "/") else name

    def in_text(match: re.Match) -> str:
        name = clean(match.group(1))
        if renamed(name) == name:
            return match.group(0)
        return f"#{renamed(name)}" if renamed(name) else match.group(1)

    changed: list[Document | Asset] = []
    for document in Document.query.filter(tagged(Document, old)).all():
        given = sorted({renamed(name) for name in given_tags(document)} - {""})
        document.body = outside_code(document.body, lambda text: INLINE.sub(in_text, text))
        document.version += 1
        tag_document(document, given)
        changed.append(document)
    for asset in Asset.query.filter(tagged(Asset, old)).all():
        tag_asset(asset, sorted({renamed(tag.name) for tag in asset.tags} - {""}))
        changed.append(asset)
    _rename_kept(old, renamed)
    return changed


def _rename_kept(old: str, renamed) -> None:
    """The same for the tags kept without a record: their new names are."""
    for tag in Tag.query.filter(under(old), Tag.kept.is_(True)).all():
        tag.kept = False
        if name := renamed(tag.name):
            ensure([name])[name].kept = True
