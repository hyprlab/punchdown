"""The passwords' key, and encrypting with it.

Fernet (AES-128 in CBC mode with an HMAC). The key is never in the database:
it is SECRETS_KEY from the environment, or secrets.key in the data directory,
made the first time something is encrypted. A copy of the database alone
can't be read without it, and neither can the app: losing it loses the
passwords, which Settings > Security says.
"""

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from .validation import refuse

KEY_FILE = "secrets.key"


def key_path() -> Path:
    return Path(current_app.config["DATA_DIR"]) / KEY_FILE


def source() -> str:
    """Where the key is: "environment", "file", or "none" until one is needed."""
    if current_app.config["SECRETS_KEY"]:
        return "environment"
    return "file" if key_path().exists() else "none"


def _fernet() -> Fernet:
    given = current_app.config["SECRETS_KEY"]
    if given:
        try:
            return Fernet(given)
        except ValueError:
            refuse("SECRETS_KEY is not a valid key, so passwords can't be saved or shown.", 500)
    path = key_path()
    if not path.exists():
        # Readable by the app's user only, and O_EXCL: never written over.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(Fernet.generate_key())
    return Fernet(path.read_bytes().strip())


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode() if text else ""


def _open(token: str) -> str | None:
    """The text, or None when it was encrypted with another key."""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return None


def decrypt(token: str) -> str:
    text = _open(token)
    if text is None:
        refuse("This can't be read with the key in use. Put back the secrets.key it was saved with.", 409)
    return text


def peek(token: str) -> str:
    """For a page, which shows the rest of the record whatever the key."""
    return _open(token) or ""
