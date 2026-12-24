"""An existing install's database survives an upgrade.

Nothing has been released yet, so there is no older database to start from.
The first release adds one to tests/fixtures/, written by that version with a
row in every table, and a test that boots the app against a copy of it.
tests/snapshots/schema.sql is the schema a fresh install gets; a change to it
is a change to every install's database.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import punchdown

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "snapshots" / "schema.sql"


def boot(data_dir: Path):
    class Upgraded(punchdown.config.Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{data_dir / 'punchdown.db'}"

    return punchdown.create_app(Upgraded)


def rows(db_file: Path, query: str) -> list[tuple]:
    with closing(sqlite3.connect(db_file)) as conn:
        return conn.execute(query).fetchall()


def schema(db_file: Path) -> str:
    entries = rows(
        db_file, "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name"
    )
    text = "\n\n".join(f"-- {kind} {name}\n{sql};" for kind, name, sql in entries) + "\n"
    return "\n".join(line.rstrip() for line in text.splitlines()) + "\n"


def test_a_second_boot_keeps_everything(app, post, admin, tmp_path):
    """migrate() and the index run at every boot."""
    from .conftest import write

    write(post, "Kept", "With its text", tags=["kept"])
    again = boot(tmp_path)
    before = schema(tmp_path / "punchdown.db")
    boot(tmp_path)
    assert schema(tmp_path / "punchdown.db") == before
    assert rows(tmp_path / "punchdown.db", "SELECT title, body FROM documents") == [("Kept", "With its text")]
    assert rows(tmp_path / "punchdown.db", "SELECT title FROM search_index") == [("Kept",)]
    assert again.test_client().get("/healthz").status_code == 200


def test_a_fresh_install_gets_the_recorded_schema(tmp_path, app):
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    boot(fresh)
    assert schema(fresh / "punchdown.db") == SCHEMA.read_text()
