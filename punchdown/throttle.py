"""Counting wrong passwords, so nobody can keep guessing: at sign-in, and
where someone signed in is asked for theirs again."""

import threading
import time

from flask import current_app, request
from flask_login import current_user

from .validation import refuse

MAX_FAILURES = 8
FAILURE_WINDOW = 15 * 60
THROTTLED = "Too many attempts. Wait a few minutes and try again."


class Throttle:
    """Failed sign-ins per (address, account) in a sliding window. In memory is
    enough: there is one process (see the Dockerfile), and a restart forgetting
    the count costs an attacker a restart they cannot trigger."""

    def __init__(self):
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def too_many(self, key: tuple[str, str]) -> bool:
        now = time.monotonic()
        with self._lock:
            stamps = [t for t in self._failures.get(key, []) if now - t < FAILURE_WINDOW]
            self._failures[key] = stamps
            return len(stamps) >= MAX_FAILURES

    def record(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.monotonic())

    def clear(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)


def of_app() -> Throttle:
    return current_app.extensions["sign_in_throttle"]


def key_for(username: str) -> tuple[str, str]:
    return request.remote_addr or "?", username.lower()


def confirm_password(password, wrong: str) -> None:
    """Refuse unless this is the password of whoever is signed in. Wrong ones
    count with those at sign-in, so this is no way around the lock."""
    throttle, key = of_app(), key_for(current_user.username)
    if throttle.too_many(key):
        refuse(THROTTLED, 429)
    if not current_user.check_password(str(password or "")):
        throttle.record(key)
        refuse(wrong, 403)
    throttle.clear(key)
