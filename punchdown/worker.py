"""Periodic background work.

``run_once`` is called by the thread ``start`` starts, every
``worker_minutes`` (an admin setting whose default is the WORKER_MINUTES
environment variable). It runs in the web process, so keep it short and let it
fail loudly: the caller logs the traceback and tries again next cycle.

It makes the automatic backup when one is due, empties the trash of what has
been there a month and removes uploaded files and icons nothing uses any more.
"""

import logging
import time

from flask import Flask

from . import artwork, background, backups, encryption, files, records, saving
from .models import db, int_setting

log = logging.getLogger(__name__)


def start(app: Flask) -> None:
    background.start(app, "punchdown-worker", _loop)


def _loop(app: Flask) -> None:
    time.sleep(20)  # let the app finish booting first
    while True:
        # An admin can change the cadence at runtime; re-read it each cycle.
        with app.app_context():
            minutes = int_setting("worker_minutes", app.config["WORKER_MINUTES"])
        if minutes > 0:
            try:
                run_once(app)
            except Exception:
                logging.getLogger(__package__).exception("background work failed")
        time.sleep(max(minutes, 1) * 60)


def run_once(app: Flask) -> None:
    with app.app_context():
        started = time.monotonic()
        try:
            touched = _work()
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        finally:
            db.session.remove()
        log.info("background pass: %d rows in %.2fs", touched, time.monotonic() - started)


def _work() -> int:
    """The actual work. Returns the number of rows it changed, for the log."""
    # Before anything is emptied, so the backup still has it.
    made = backups.scheduled()
    swept = made + files.sweep() + artwork.sweep() + encryption.forget()
    return saving.purge_older(records.KEEP_DAYS) + swept
