"""Schema changes for databases created by older versions."""

import sqlalchemy
from flask import Flask
from sqlalchemy import text

from .models import db


def migrate(app: Flask) -> None:
    """In-place migrations for databases created by older versions.

    Every step inspects the schema first, so it is safe to run on every boot
    and safe to run twice. Add new steps at the end and never edit an old one:
    an install that has already run it will not run it again. A step that makes
    the database unreadable to the previous version is a MAJOR release
    (docs/RELEASING.md).

    A step takes this shape, between the fences:

        inspector = sqlalchemy.inspect(db.engine)
        if "color" not in {c["name"] for c in inspector.get_columns("tags")}:
            db.session.execute(text("ALTER TABLE tags ADD COLUMN color VARCHAR(20)"))
            db.session.commit()
            app.logger.info("migrated: added tags.color")
    """
    # The steps stay byte for byte as they shipped, so the formatter is told
    # to leave them alone. New steps go at the end, before "fmt: on".
    # fmt: off
    inspector = sqlalchemy.inspect(db.engine)
    if "artwork_id" not in {c["name"] for c in inspector.get_columns("assets")}:
        for column, table in (("artwork_id", "artwork"), ("photo_id", "uploads")):
            step = f"ALTER TABLE assets ADD COLUMN {column} INTEGER REFERENCES {table} (id) ON DELETE SET NULL"
            db.session.execute(text(step))
        db.session.commit()
        app.logger.info("migrated: added assets.artwork_id and assets.photo_id")
    if "kept" not in {c["name"] for c in inspector.get_columns("tags")}:
        db.session.execute(text("ALTER TABLE tags ADD COLUMN kept BOOLEAN DEFAULT 0 NOT NULL"))
        db.session.commit()
        app.logger.info("migrated: added tags.kept")
    if "way" not in {c["name"] for c in inspector.get_columns("tiles_links")}:
        db.session.execute(text("ALTER TABLE tiles_links ADD COLUMN way VARCHAR(10) DEFAULT '' NOT NULL"))
        db.session.commit()
        app.logger.info("migrated: added tiles_links.way")
    if "cover_id" not in {c["name"] for c in inspector.get_columns("documents")}:
        step = "ALTER TABLE documents ADD COLUMN cover_id INTEGER REFERENCES uploads (id) ON DELETE SET NULL"
        db.session.execute(text(step))
        db.session.commit()
        app.logger.info("migrated: added documents.cover_id")
    if "photo_id" not in {c["name"] for c in inspector.get_columns("users")}:
        step = "ALTER TABLE users ADD COLUMN photo_id INTEGER REFERENCES uploads (id) ON DELETE SET NULL"
        db.session.execute(text(step))
        db.session.commit()
        app.logger.info("migrated: added users.photo_id")
    # fmt: on
