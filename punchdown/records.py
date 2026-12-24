"""What can be done to any record, document or asset: pin it, put it in the
trash, bring it back, remove it for good. And the trash itself."""

from flask import Blueprint, jsonify
from flask_login import login_required

from . import links, saving, shell, tagging
from .library import MODELS
from .models import db
from .security import editor_required
from .validation import json_body

bp = Blueprint("records", __name__)

# Days a deleted record stays in the trash.
KEEP_DAYS = 30


@bp.post("/records/<record_type>/<int:record_id>/pin")
@editor_required
def pin(record_type, record_id):
    record = saving.find(record_type, record_id)
    record.pinned = bool(json_body().get("pinned"))
    db.session.commit()
    return jsonify(ok=True, pinned=record.pinned)


@bp.post("/records/<record_type>/<int:record_id>/delete")
@editor_required
def delete(record_type, record_id):
    saving.trash(saving.find(record_type, record_id))
    return jsonify(ok=True)


@bp.post("/records/<record_type>/<int:record_id>/restore")
@editor_required
def restore(record_type, record_id):
    record = saving.find(record_type, record_id, trashed=True)
    saving.restore(record)
    return jsonify(ok=True, url=links.url_of(record))


@bp.post("/records/<record_type>/<int:record_id>/purge")
@editor_required
def purge(record_type, record_id):
    saving.purge(saving.find(record_type, record_id, trashed=True))
    db.session.flush()
    tagging.sweep()
    db.session.commit()
    return jsonify(ok=True)


def trashed() -> list:
    found = [r for model in MODELS.values() for r in model.query.filter(model.deleted_at.isnot(None))]
    return sorted(found, key=lambda record: record.deleted_at, reverse=True)


@bp.get("/trash")
@login_required
def trash():
    return shell.page("trash.html", records=trashed(), keep_days=KEEP_DAYS)


@bp.post("/trash/empty")
@editor_required
def empty_trash():
    count = saving.purge_older(0)
    db.session.commit()
    return jsonify(ok=True, count=count)
