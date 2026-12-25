"""The search index: an SQLite FTS5 table with a row for each live record.

A document's row holds the names of what it is about, so "pve1 backup" finds
the backup document attached to pve1 whether or not it says pve1. An asset's
holds its addresses, serial number and every field. Nothing encrypted is ever
in it. Rows are written by put() from the one place that saves each kind of
record; rebuild() writes all of them again, at the first start of a version
whose rows hold something new.
"""

import json

from sqlalchemy import text

from .library import Asset, Document
from .markdown import plain
from .models import db, get_setting, set_setting

# Raise it when what a row holds changes.
VERSION = "1"

# Porter: "backups" finds "backup". The key is the record's ref (document:12).
CREATE = """
CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(
    ref UNINDEXED, title, tags, extra, body,
    tokenize = 'porter unicode61 remove_diacritics 2', prefix = '2 3'
)
"""


def ensure() -> None:
    db.session.execute(text(CREATE))
    db.session.commit()
    if get_setting("search_index") != VERSION:
        rebuild()
        set_setting("search_index", VERSION)


def rebuild() -> int:
    records = Document.live().all() + Asset.live().all()
    db.session.execute(text("DELETE FROM search_index"))
    for record in records:
        _insert(record)
    db.session.commit()
    return len(records)


def put(*records) -> None:
    """Index records again; one in the trash only leaves. Not committed."""
    db.session.flush()
    drop(*(record.ref for record in records))
    for record in records:
        if record.deleted_at is None:
            _insert(record)


def drop(*refs: str) -> None:
    """All at once: finding rows by ref reads the whole index each time."""
    gone = text("DELETE FROM search_index WHERE ref IN (SELECT value FROM json_each(:refs))")
    db.session.execute(gone, {"refs": json.dumps(refs)})


def _insert(record) -> None:
    extra = asset_words(record) if record.type == "asset" else document_words(record)
    row = {
        "ref": record.ref,
        "title": record.title,
        "tags": " ".join(tag.name for tag in record.tags),
        "extra": " ".join(filter(None, extra)),
        "body": plain(record.body),
    }
    insert = (
        "INSERT INTO search_index (ref, title, tags, extra, body) VALUES (:ref, :title, :tags, :extra, :body)"
    )
    db.session.execute(text(insert), row)


def document_words(document: Document) -> list[str]:
    return [asset.name for asset in document.live_assets]


def asset_words(asset: Asset) -> list[str]:
    host = asset.live_host
    rows = [value for row in asset.interfaces for value in row.values()]
    extras = [value for row in asset.extras for value in row.values()]
    fields = [str(value) for value in asset.details.values()]
    logins = [credential.label for credential in asset.credentials]
    return [asset.spec.label, *rows, *fields, *extras, *logins, host.name if host else ""]
