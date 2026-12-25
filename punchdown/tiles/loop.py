"""The thread that keeps the two in step: every half minute, and at once when
hardware or software was saved here."""

import logging
import threading
import time

from flask import Flask
from sqlalchemy import event

from .. import background
from ..library import Asset
from ..models import db
from . import sync

log = logging.getLogger(__name__)

NAME = "punchdown-tiles"
EVERY = 30  # seconds
_saved = threading.Event()


@event.listens_for(db.session, "after_flush")
def _flushed(session, _context) -> None:
    if any(isinstance(each, Asset) for each in (*session.new, *session.dirty)):
        session.info["assets-saved"] = True


@event.listens_for(db.session, "after_commit")
def _committed(session) -> None:
    if session.info.pop("assets-saved", False) and threading.current_thread().name != NAME:
        _saved.set()


def nudge() -> None:
    """Go round now rather than in a while."""
    _saved.set()


def start(app: Flask) -> None:
    background.start(app, NAME, _loop)


def _loop(app: Flask) -> None:
    time.sleep(5)  # let the app finish booting first
    said = ""
    while True:
        said = go(app, said)
        if _saved.wait(EVERY):
            time.sleep(1)  # a few saves in a row are one round
        _saved.clear()


def go(app: Flask, said: str = "") -> str:
    """A round. What went wrong is logged once, not every half minute."""
    problem = ""
    with app.app_context():
        try:
            problem = sync.run().problem
        except Exception:
            db.session.rollback()
            log.exception("keeping in step with Tiles failed")
        finally:
            db.session.remove()
    if problem and problem != said:
        log.warning("Tiles: %s", problem)
    return problem
