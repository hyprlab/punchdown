"""A small Hyprvolt library in each form Hyprvolt writes: the tables of its
JSON export, and a backup with the database, the files and encrypted
passwords. tests/fixtures/hyprvolt-export.json has only the columns the importer
reads."""

import io
import json
import sqlite3
import tarfile
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet

KEY = Fernet(b"h" * 43 + b"=")
KEY_TEXT = "h" * 43 + "="
PNG = b"\x89PNG\r\n\x1a\nplan"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "hyprvolt-export.json"


def tables() -> dict[str, list[dict]]:
    found = json.loads(FIXTURE.read_text(encoding="utf-8"))["tables"]
    for name, rows in found.items():
        # Hyprvolt writes every column of a row, null where it is empty.
        blank = dict.fromkeys(column for row in rows for column in row)
        found[name] = [{**blank, **row} for row in rows]
    return found


def export(**changes) -> bytes:
    return json.dumps({"format": "hyprvolt-export", "version": 1, "tables": {**tables(), **changes}}).encode()


def another() -> bytes:
    """Another Hyprvolt's export: the same ids, given at other times."""
    return export(entities=[{**row, "created_at": "2021-05-06T07:08:09"} for row in tables()["entities"]])


def backup(tmp_path) -> bytes:
    path = tmp_path / "hyprvolt.db"
    found = tables()
    found["vault_secrets"][0]["ciphertext"] = KEY.encrypt(b"calvin").decode()
    with closing(sqlite3.connect(path)) as conn:
        for name, rows in found.items():
            columns = sorted({column for row in rows for column in row})
            conn.execute(f"CREATE TABLE {name} ({', '.join(columns)})")
            marks = ", ".join("?" for _ in columns)
            conn.executemany(
                f"INSERT INTO {name} VALUES ({marks})", [[r.get(c) for c in columns] for r in rows]
            )
        conn.commit()
    files = {"backup.json": b"{}", "hyprvolt.db": path.read_bytes()}
    files |= {"attachments/aa/aa11": PNG, "attachments/bb/bb22": b"%PDF-1.7"}
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()
