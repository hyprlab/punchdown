"""Settings > Import: a Hyprvolt library or a spreadsheet, what it would
bring, then bringing it. Nothing is kept between the two: the browser sends
the file again."""

import json
from contextlib import contextmanager

from flask import Blueprint, jsonify, request, url_for

from . import files, hyprvolt, spreadsheet, tagging
from .catalog import KINDS, SOFTWARE
from .models import db
from .security import admin_required
from .validation import json_body, refuse

bp = Blueprint("imports", __name__, url_prefix="/import")

SHOWN = 100  # rows, and things worth knowing, that a report lists


def _sent(missing: str):
    sent = request.files.get("file")
    if sent is None or not sent.filename:
        refuse(missing)
    return sent


@contextmanager
def _trying():
    """What is done inside is undone, unless it was asked to be kept. After a
    commit there is nothing left to undo."""
    try:
        yield request.form.get("save") == "1"
    finally:
        db.session.rollback()


def _made(counts) -> list[dict]:
    return [{"what": what, "count": count} for what, count in counts.most_common() if count]


@bp.post("/hyprvolt")
@admin_required
def from_hyprvolt():
    """Try the import, or with save=1 make it."""
    sent = _sent("Choose the file from Hyprvolt.")
    archive = hyprvolt.read(sent.stream, request.form.get("key", ""))
    with _trying() as save:
        report = hyprvolt.bring(archive, include_restricted=request.form.get("restricted") == "1")
        if save:
            tagging.sweep()
            for token, data in report.uploads:
                files.store(token, data)
            db.session.commit()
    return jsonify(
        ok=True,
        saved=save,
        made=_made(report.made),
        total=sum(report.made.values()),
        already=report.already,
        left=report.left,
    )


# ———— A spreadsheet ————


def _sheet() -> tuple[spreadsheet.Sheet, spreadsheet.Plan]:
    """The file, and what was chosen about it so far."""
    sent = _sent("Choose a CSV file, or paste the cells.")
    try:
        chosen = json.loads(request.form.get("plan") or "{}")
    except ValueError:
        chosen = {}
    plan = spreadsheet.Plan.of(chosen)
    headed = chosen.get("headed") if isinstance(chosen, dict) else None
    return spreadsheet.read(sent.stream, headed if isinstance(headed, bool) else None), plan


@bp.post("/csv/columns")
@admin_required
def csv_columns():
    """The file's columns, each with what it likely is."""
    sheet, plan = _sheet()
    return jsonify(ok=True, **spreadsheet.describe(sheet, plan, request.files["file"].filename))


@bp.post("/csv")
@admin_required
def from_csv():
    """Try the import, or with save=1 make it."""
    sheet, plan = _sheet()
    with _trying() as save:
        report = spreadsheet.bring(sheet, plan)
        if save:
            db.session.commit()
    return jsonify(
        ok=True,
        saved=save,
        batch=report.batch,
        made=_made(report.made),
        total=report.added,
        changed=report.changed,
        already=report.already,
        matches=report.matches,
        asks=report.asks,
        rows=report.rows[:SHOWN],
        more_rows=max(0, len(report.rows) - SHOWN),
        notes=report.notes[:SHOWN],
        more_notes=max(0, len(report.notes) - SHOWN),
        url=_url(report.made),
    )


def _url(made) -> str:
    """The list where most of what was added is, the newest first."""
    families = {kind.plural: kind.family for kind in KINDS.values()} | {"Documents": "documents"}
    counted = {family: 0 for family in ("hardware", SOFTWARE, "documents")}
    for what, count in made.items():
        if what in families:
            counted[families[what]] += count
    most = max(counted, key=counted.get)
    return url_for("documents.index" if most == "documents" else f"assets.{most}", sort="newest")


@bp.post("/csv/undo")
@admin_required
def undo_csv():
    """Move what one import added to the trash."""
    return jsonify(ok=True, count=spreadsheet.undo(str(json_body().get("batch") or "")))
