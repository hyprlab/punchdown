"""Settings > Backups, for admins: making them, by hand and on a schedule,
downloading, uploading and restoring them. The archive is backup_files.py's.

They are kept in BACKUP_DIR, which is backups/ in the data folder unless set.
A restore first backs up what is here, so it can be undone by restoring that.
"""

import re
import shutil
import tempfile
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, request, send_file, session
from flask_login import current_user, login_user, logout_user

from . import backup_files, files, index, migrations
from .models import User, db, int_setting, set_setting, utcnow
from .security import admin_required
from .validation import bounded_int, json_body, refuse

bp = Blueprint("backups", __name__, url_prefix="/admin/backups")

KINDS = {"manual": "Made by hand", "auto": "Automatic", "before": "Before a restore", "uploaded": "Uploaded"}
NAME = re.compile(rf"punchdown-({'|'.join(KINDS)})-[0-9-]{{17,24}}\.tar\.gz")
SCHEDULE = {
    # key: (lowest, highest, how the error names it, what it is until set)
    "backup_hours": (0, 720, "The hours between backups", 24),
    "backup_keep": (1, 365, "The number of backups to keep", 7),
}


def folder() -> Path:
    path = Path(current_app.config["BACKUP_DIR"])
    path.mkdir(parents=True, exist_ok=True)
    return path


def _new(kind: str) -> Path:
    """A name of its own: the time, and a number when that isn't enough."""
    stamp = utcnow().strftime("%Y-%m-%d-%H%M%S")
    names = [f"punchdown-{kind}-{stamp}{more}.tar.gz" for more in ("", *(f"-{n}" for n in range(2, 100)))]
    return next(folder() / name for name in names if not (folder() / name).exists())


def make(kind: str) -> Path:
    path = _new(kind)
    backup_files.write(path, kind)
    return path


# ———— What there is ————


@lru_cache(maxsize=512)
def _manifest(path: Path, _changed: int) -> dict:
    return backup_files.manifest(path)


def when(made: datetime) -> str:
    return made.strftime("%b %-d, %Y at %H:%M UTC")


def listing() -> list[dict]:
    """Every backup, the newest first."""
    found = []
    for path in folder().iterdir():
        kind = NAME.fullmatch(path.name)
        if not kind or not path.is_file():
            continue
        stat = path.stat()
        said = _manifest(path, stat.st_mtime_ns)
        made = datetime.fromisoformat(said["made"]) if said else datetime.fromtimestamp(stat.st_mtime)
        found.append(
            {
                **said,
                "name": path.name,
                "kind": kind[1],
                "size": stat.st_size,
                "made": made,
                "when": when(made),
            }
        )
    return sorted(found, key=lambda row: row["made"], reverse=True)


def schedule() -> dict[str, int]:
    return {key: int_setting(key, start) for key, (_low, _high, _label, start) in SCHEDULE.items()}


def status() -> dict:
    return {**schedule(), "folder": str(folder()), "kinds": KINDS, "found": listing()}


def scheduled() -> int:
    """The worker's: make one when it is time, and keep only the newest of
    those it made. The rest stay until someone deletes them."""
    hours, keep = schedule().values()
    mine = [row for row in listing() if row["kind"] == "auto"]
    # A little early counts, so a pass just short of the hour doesn't skip it.
    due = not mine or utcnow() - mine[0]["made"] >= timedelta(hours=hours) - timedelta(minutes=5)
    if not hours or not due:
        return 0
    make("auto")
    for row in mine[keep - 1 :]:
        (folder() / row["name"]).unlink(missing_ok=True)
    return 1


# ———— Restoring ————


def restore(path: Path) -> Path:
    """Put this instance back to what a backup holds. Returns the backup made
    of what was here."""
    with tempfile.TemporaryDirectory(dir=current_app.config["DATA_DIR"], prefix=".restore-") as name:
        work = Path(name)
        backup_files.unpack(path, work)
        before = make("before")
        db.session.remove()
        db.engine.dispose()
        backup_files.copy_database(work / backup_files.DATABASE, backup_files.database())
        shutil.move(files.folder(), work / "old")
        (work / backup_files.UPLOADS).mkdir(exist_ok=True)
        shutil.move(work / backup_files.UPLOADS, files.folder(make=False))
    db.create_all()
    migrations.migrate(current_app._get_current_object())
    index.ensure()
    # A token taken back since would work again.
    db.session.execute(db.text("DELETE FROM api_tokens"))
    db.session.commit()
    return before


# ———— From Settings ————


def _find(name: str) -> Path:
    path = folder() / name
    if not NAME.fullmatch(name) or not path.is_file():
        abort(404, description="There is no such backup.")
    return path


@bp.post("")
@admin_required
def create():
    return jsonify(ok=True, name=make("manual").name)


@bp.post("/schedule")
@admin_required
def set_schedule():
    data = json_body()
    for key, (low, high, label, _start) in SCHEDULE.items():
        if key in data:
            set_setting(key, str(bounded_int(data[key], low, high, label)))
    return jsonify(ok=True)


@bp.post("/upload")
@admin_required
def upload():
    """One downloaded earlier or from another server, kept once it checks out."""
    sent = request.files.get("file")
    if sent is None or not sent.filename:
        refuse("Choose a backup file.")
    path = _new("uploaded")
    part = path.with_name(f".{path.name}.part")
    try:
        sent.save(part)
        with tempfile.TemporaryDirectory(dir=folder()) as work:
            said = backup_files.unpack(part, Path(work))
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)
    return jsonify(ok=True, name=path.name, when=when(datetime.fromisoformat(said["made"])))


@bp.get("/<name>")
@admin_required
def download(name):
    return send_file(_find(name), mimetype="application/gzip", as_attachment=True, max_age=0)


@bp.post("/<name>/restore")
@admin_required
def bring_back(name):
    path, username = _find(name), current_user.username
    restore(path)
    # Whoever restored stays signed in if the backup has their admin account.
    user, csrf = User.find(username), session.get("_csrf")
    logout_user()
    if user is not None and user.is_admin:
        login_user(user)
        session["_csrf"] = csrf
    return jsonify(ok=True)


@bp.post("/<name>/delete")
@admin_required
def delete(name):
    _find(name).unlink()
    return jsonify(ok=True)
