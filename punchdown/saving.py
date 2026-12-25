"""What every change to a record ends with, in one place: who changed it, its
version, the links its text makes, the index rows that mention it, and the
tags nothing uses any more."""

from datetime import timedelta

from flask import abort
from flask_login import current_user

from . import index, links, tagging
from .library import MODELS, Asset, Document
from .models import db, utcnow
from .validation import refuse


def find(record_type: str, record_id: int, trashed: bool = False) -> Document | Asset:
    """The record, or a 404. One in the trash is only found when asked for."""
    model = MODELS.get(record_type)
    record = db.session.get(model, record_id) if model else None
    if record is None or (record.deleted_at is not None) != trashed:
        abort(404)
    return record


def check_version(record, data: dict) -> None:
    """Refuse a form that was opened before someone else's save. The form
    keeps what was typed; force is the person's choice to write over it."""
    if data.get("version") not in (None, record.version) and not data.get("force"):
        refuse("This was changed somewhere else since you opened it.", 409)


def saved(*records, renamed_from: str = "") -> None:
    """Finish a create or an update, and commit it. An import finishes all of
    its records at once."""
    settle(*records, renamed_from=renamed_from)
    db.session.commit()


def settle(*records, renamed_from: str = "") -> None:
    """The same without the commit, for an import that is only tried."""
    db.session.add_all(records)
    db.session.flush()
    touched = {other.ref: other for record in records for other in [record, *neighbors(record)]}
    if renamed_from:
        touched |= {other.ref: other for other in links.rename(renamed_from, records[0].title)}
    for record in records:
        record.updated_at = utcnow()
        # Nobody is signed in when it is kept in step with Tiles by itself.
        record.updated_by_id = getattr(current_user, "id", None)
    links.record_links(*records)
    index.put(*touched.values())
    tagging.sweep()


def neighbors(record) -> list:
    """The records whose index rows hold this one's name."""
    if record.type == "document":
        return []
    return list(record.documents) + list(record.guests)


def trash(*records) -> None:
    for record in records:
        record.deleted_at = utcnow()
    index.put(*{each.ref: each for record in records for each in [record, *neighbors(record)]}.values())
    db.session.commit()


def restore(record) -> None:
    record.deleted_at = None
    index.put(record, *neighbors(record))
    db.session.commit()


def purge(record) -> None:
    """Remove a record from the trash for good. Not committed."""
    index.drop(record.ref)
    db.session.delete(record)


def purge_older(days: int) -> int:
    """Empty the trash of what has been in it this long: the worker's job."""
    count = 0
    for model in MODELS.values():
        for record in model.query.filter(model.deleted_at < utcnow() - timedelta(days=days)):
            purge(record)
            count += 1
    db.session.flush()
    tagging.sweep()
    return count
