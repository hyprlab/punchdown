"""Starting the threads that work beside the requests: the worker's
(worker.py) and the one that keeps in step with Tiles (tiles/loop.py)."""

import os
import threading
from collections.abc import Callable
from functools import partial

from flask import Flask

# One of each per process, however many apps the process makes.
_lock = threading.Lock()
_running: set[str] = set()


def start(app: Flask, name: str, loop: Callable[[Flask], None]) -> None:
    """Gunicorn runs one worker with threads on purpose (see the Dockerfile): a
    thread must start exactly once, and SQLite prefers a single writing process.
    WORKER_MINUTES=0 keeps them all from starting."""
    if app.config["WORKER_MINUTES"] <= 0 or app.config.get("TESTING"):
        return
    # Avoid a double start under the werkzeug reloader's parent process.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return
    with _lock:
        if name in _running:
            return
        _running.add(name)
    threading.Thread(target=partial(loop, app), daemon=True, name=name).start()
