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


def saved(record, renamed_from: str = "") -> None:
    """Finish a create or an update, and commit it."""
    db.session.add(record)
    db.session.flush()
    others = neighbors(record)
    if renamed_from:
        others += links.rename(renamed_from, record.title)
    record.updated_at = utcnow()
    record.updated_by_id = current_user.id
    links.record_links(record)
    index.put(record, *others)
    tagging.sweep()
    db.session.commit()


def neighbors(record) -> list:
    """The records whose index rows hold this one's name."""
    if record.type == "document":
        return []
    return list(record.documents) + list(record.guests)


def trash(record) -> None:
    record.deleted_at = utcnow()
    index.put(record, *neighbors(record))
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
