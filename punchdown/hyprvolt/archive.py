"""Reading what Hyprvolt wrote: the JSON export, or a backup (.tar.gz) with the
database and the files. Both come out as the same tables of rows."""

import json
import shutil
import sqlite3
import tarfile
import tempfile
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from ..validation import refuse

MAX_DATABASE = 1024**3
WRONG = "This isn't a Hyprvolt export (.json) or backup (.tar.gz)."


@dataclass
class Archive:
    tables: dict[str, list[dict]]
    # Attached files by the name Hyprvolt stored them under: only in a backup.
    files: dict[str, bytes] = field(default_factory=dict)
    is_backup: bool = False
    key: Fernet | None = None

    def rows(self, table: str) -> list[dict]:
        return self.tables.get(table, [])

    def secret(self, ciphertext: str | None) -> str | None:
        """A password as it was typed, or None without the key it needs."""
        if self.key is None or not ciphertext:
            return None
        try:
            return self.key.decrypt(ciphertext.encode()).decode()
        except InvalidToken:
            refuse(
                "That key doesn't open the passwords in this backup. It is in secrets.key beside Hyprvolt's data."
            )


def read(stream, key: str = "") -> Archive:
    start = stream.read(1)
    stream.seek(0)
    archive = _export(stream) if start == b"{" else _backup(stream)
    if key:
        try:
            archive.key = Fernet(key.strip())
        except ValueError:
            refuse("That is not a key: Hyprvolt's is 44 letters and digits, ending in =.")
    return archive


def _export(stream) -> Archive:
    try:
        data = json.load(stream)
        tables = data["tables"] if data["format"] == "hyprvolt-export" else {}
    except (ValueError, KeyError, TypeError):
        refuse(WRONG)
    if not isinstance(tables, dict) or "entities" not in tables:
        refuse(WRONG)
    return Archive(tables)


def _backup(stream) -> Archive:
    try:
        with tarfile.open(fileobj=stream, mode="r:*") as tar, tempfile.TemporaryDirectory() as folder:
            database = tar.extractfile("hyprvolt.db")
            if tar.getmember("hyprvolt.db").size > MAX_DATABASE:
                refuse("The database in this backup is larger than an import takes.")
            path = Path(folder) / "hyprvolt.db"
            with path.open("wb") as copy:
                shutil.copyfileobj(database, copy)
            files = {
                Path(member.name).name: tar.extractfile(member).read()
                for member in tar
                if member.isfile() and member.name.startswith("attachments/")
            }
            return Archive(_tables(path), files, is_backup=True)
    except (tarfile.TarError, KeyError, OSError, EOFError, sqlite3.Error):
        refuse(WRONG)


def _tables(path: Path) -> dict[str, list[dict]]:
    # immutable: the copy is only read, so SQLite needs no journal beside it.
    with closing(sqlite3.connect(f"file:{path}?immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        names = [row["name"] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {name: [dict(row) for row in db.execute(f'SELECT * FROM "{name}"')] for name in names}
