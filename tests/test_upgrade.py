"""An existing install's database survives an upgrade.

Nothing has been released yet, so there is no older database to start from.
The first release adds one to tests/fixtures/, written by that version with a
row in every table, and a test that boots the app against a copy of it.
tests/snapshots/schema.sql is the schema a fresh install gets; a change to it
is a change to every install's database.
"""

import re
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


def test_assets_from_before_icons_and_photos_get_the_columns(tmp_path, app):
    old = tmp_path / "old"
    old.mkdir()
    table = re.search(r"CREATE TABLE assets \(.*?\n\);", SCHEMA.read_text(), re.S)[0]
    before = "\n".join(line for line in table.splitlines() if not re.search("artwork_id|photo_id", line))
    with closing(sqlite3.connect(old / "punchdown.db")) as conn:
        conn.execute(before)
    boot(old)
    boot(old)
    columns = {row[1] for row in rows(old / "punchdown.db", "PRAGMA table_info(assets)")}
    assert {"artwork_id", "photo_id"} <= columns
    references = {row[2:4] for row in rows(old / "punchdown.db", "PRAGMA foreign_key_list(assets)")}
    assert {("artwork", "artwork_id"), ("uploads", "photo_id")} <= references


def test_documents_from_before_a_featured_image_get_the_column(tmp_path, app):
    old = tmp_path / "old"
    old.mkdir()
    table = re.search(r"CREATE TABLE documents \(.*?\n\);", SCHEMA.read_text(), re.S)[0]
    before = "\n".join(line for line in table.splitlines() if "cover_id" not in line)
    before = before.replace("ON DELETE SET NULL,\n)", "ON DELETE SET NULL\n)")
    with closing(sqlite3.connect(old / "punchdown.db")) as conn:
        conn.execute(before)
    boot(old)
    boot(old)
    references = {row[2:4] for row in rows(old / "punchdown.db", "PRAGMA foreign_key_list(documents)")}
    assert ("uploads", "cover_id") in references


def test_tags_from_before_they_could_be_kept_get_the_column(tmp_path, app):
    old = tmp_path / "old"
    old.mkdir()
    table = re.search(r"CREATE TABLE tags \(.*?\n\);", SCHEMA.read_text(), re.S)[0]
    before = "\n".join(line for line in table.splitlines() if "kept" not in line)
    with closing(sqlite3.connect(old / "punchdown.db")) as conn:
        conn.execute(before)
        conn.execute("INSERT INTO tags (name) VALUES ('vlan')")
        conn.commit()
    boot(old)
    boot(old)
    assert rows(old / "punchdown.db", "SELECT name, kept FROM tags") == [("vlan", 0)]
