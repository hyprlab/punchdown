"""The backup archive: writing one, and checking one before it is restored.

A .tar.gz with backup.json (what is in it, and the version that made it),
punchdown.db (copied with SQLite's online backup, so it is whole while the app
runs) and uploads/, every file put in a document. The key of the saved
passwords is left out on purpose: a backup that goes astray gives none away
(encryption.py keeps a copy of it).
"""

import io
import json
import sqlite3
import tarfile
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from flask import current_app

from . import files, updates
from .models import utcnow
from .validation import refuse

DATABASE, MANIFEST, UPLOADS = "punchdown.db", "backup.json", "uploads"
COUNTS = {
    "documents": "SELECT COUNT(*) FROM documents WHERE deleted_at IS NULL",
    "assets": "SELECT COUNT(*) FROM assets WHERE deleted_at IS NULL",
    "users": "SELECT COUNT(*) FROM users",
    "files": "SELECT COUNT(*) FROM uploads",
}


def database() -> Path:
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///"):
        refuse("Only an SQLite database can be backed up here.")
    return Path(uri.removeprefix("sqlite:///"))


def copy_database(source: Path, target: Path) -> None:
    """One page after another under SQLite's own locks, whichever of the two
    is in use."""
    with (
        closing(sqlite3.connect(source, timeout=60)) as src,
        closing(sqlite3.connect(target, timeout=60)) as dst,
    ):
        src.backup(dst)


def _count(db_file: Path) -> dict[str, int]:
    with closing(sqlite3.connect(db_file)) as conn:
        return {name: conn.execute(sql).fetchone()[0] for name, sql in COUNTS.items()}


# ———— Writing ————


def write(target: Path, kind: str) -> None:
    """Under another name until it is whole, so a list never shows half of one."""
    from . import __version__

    part = target.with_name(f".{target.name}.part")
    try:
        with tempfile.TemporaryDirectory(dir=target.parent) as folder, tarfile.open(part, "w:gz") as tar:
            copy = Path(folder) / DATABASE
            copy_database(database(), copy)
            made = utcnow().isoformat(timespec="seconds")
            manifest = {
                "app": "punchdown",
                "version": __version__,
                "made": made,
                "kind": kind,
                **_count(copy),
            }
            raw = json.dumps(manifest, indent=1).encode()
            entry = tarfile.TarInfo(MANIFEST)
            entry.size = len(raw)
            tar.addfile(entry, io.BytesIO(raw))  # the first, so a list reads only this
            tar.add(copy, arcname=DATABASE)
            tar.add(files.folder(), arcname=UPLOADS)
        part.rename(target)
    finally:
        part.unlink(missing_ok=True)


# ———— Reading ————

NOT_ONE = "This isn't a Punchdown backup."


def manifest(path: Path) -> dict:
    """What an archive says it holds; {} when it isn't one of ours."""
    try:
        with tarfile.open(path) as tar:
            first = tar.next()
            if first is None or first.name != MANIFEST or not first.isfile() or first.size > 10_000:
                return {}
            found = json.loads(tar.extractfile(first).read())
            ours = found["app"] == "punchdown" and datetime.fromisoformat(found["made"]).tzinfo is None
    except (tarfile.TarError, OSError, EOFError, ValueError, KeyError, TypeError):
        return {}
    return found if ours else {}


def unpack(path: Path, folder: Path) -> dict:
    """The database and the uploads in a folder, once the archive is known to
    hold nothing else and to work. Returns its manifest."""
    from . import __version__

    said = manifest(path) or refuse(NOT_ONE)
    if updates.newer_than(f"{__version__}-0", [str(said.get("version"))]) not in (None, __version__):
        refuse(f"It was made by version {said['version']}, and this is {__version__}. Update this one first.")
    try:
        with tarfile.open(path) as tar:
            for entry in tar:
                if not _expected(entry):
                    refuse("There is something in this archive that no backup has, so it isn't restored.")
                tar.extract(entry, folder, filter="data")
    except (tarfile.TarError, OSError, EOFError):
        refuse("This backup is damaged: it can't be read to the end.")
    _check(folder / DATABASE)
    return said


def _expected(entry: tarfile.TarInfo) -> bool:
    if entry.isdir():
        return entry.name == UPLOADS
    at = Path(entry.name)
    known = entry.name in (MANIFEST, DATABASE) or (str(at.parent) == UPLOADS and at.name.isalnum())
    return entry.isfile() and known


def _check(db_file: Path) -> None:
    if not db_file.is_file():
        refuse(NOT_ONE)
    try:
        with closing(sqlite3.connect(db_file)) as conn:
            whole = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            admins = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin").fetchone()[0]
        _count(db_file)
    except sqlite3.DatabaseError:
        refuse("The database in this backup is damaged.")
    if not whole:
        refuse("The database in this backup is damaged.")
    if not admins:
        refuse("This backup has no admin account, so nobody could run what it brings back.")
