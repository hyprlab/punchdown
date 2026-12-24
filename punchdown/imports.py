"""The import page: a file from Hyprvolt, what it would bring, then bringing
it. Nothing is kept between the two: the browser sends the file again."""

from flask import Blueprint, jsonify, request

from . import files, hyprvolt, shell, tagging
from .models import db
from .security import admin_required
from .validation import refuse

bp = Blueprint("imports", __name__)


@bp.get("/import")
@admin_required
def page():
    return shell.page("import.html")


@bp.post("/import/hyprvolt")
@admin_required
def from_hyprvolt():
    """Try the import, or with save=1 make it."""
    sent = request.files.get("file")
    if sent is None or not sent.filename:
        refuse("Choose the file from Hyprvolt.")
    archive = hyprvolt.read(sent.stream, request.form.get("key", ""))
    save = request.form.get("save") == "1"
    try:
        report = hyprvolt.bring(archive, include_restricted=request.form.get("restricted") == "1")
        if save:
            tagging.sweep()
            for token, data in report.uploads:
                files.store(token, data)
            db.session.commit()
    finally:
        # A try is undone here; after a commit there is nothing left to undo.
        db.session.rollback()
    return jsonify(
        ok=True,
        saved=save,
        made=[{"what": what, "count": count} for what, count in report.made.most_common()],
        total=sum(report.made.values()),
        already=report.already,
        left=report.left,
    )
