"""The passwords' key, and encrypting with it.

Fernet (AES-128 in CBC mode with an HMAC). The key is never in the database:
it is SECRETS_KEY from the environment, or secrets.key in the data directory,
made the first time something is encrypted. A copy of the database alone
can't be read without it, and neither can the app: losing it loses the
passwords, which Settings > Encryption says.
"""

import os
import time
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


def current() -> str:
    """The key in use, for an admin to keep a copy of; "" before there is one."""
    if source() == "file":
        return key_path().read_text().strip()
    return current_app.config["SECRETS_KEY"]


def _write(key: bytes) -> None:
    """Readable by the app's user only, and O_EXCL: never written over."""
    fd = os.open(key_path(), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(key)


def _fernet() -> Fernet:
    given = current_app.config["SECRETS_KEY"]
    if given:
        try:
            return Fernet(given)
        except ValueError:
            refuse("SECRETS_KEY is not a valid key, so passwords can't be saved or shown.", 500)
    path = key_path()
    if not path.exists():
        _write(Fernet.generate_key())
    return Fernet(path.read_bytes().strip())


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode() if text else ""


def _open(token: str, key: Fernet | None = None) -> str | None:
    """The text, or None when it was encrypted with another key."""
    if not token:
        return ""
    if key is None and source() == "none":
        return None  # reading never makes a key: only saving does
    try:
        return (key or _fernet()).decrypt(token.encode()).decode()
    except InvalidToken:
        return None


def readable(token: str) -> bool:
    return _open(token) is not None


# ———— Putting a key back ————


def put_back(raw: str, tokens: list[str]) -> dict[str, str]:
    """Use the key an admin has a copy of, as after restoring a backup on
    another server. Returns what has to be saved under it instead: whatever
    was encrypted with the key it replaces, which is kept beside it."""
    if source() == "environment":
        refuse("The key comes from the SECRETS_KEY environment variable. Change it there.")
    try:
        key = Fernet(raw.strip())
    except ValueError:
        refuse("That isn't an encryption key. It is one line of 44 characters that ends in =.")
    unread = [token for token in tokens if _open(token, key) is None]
    if tokens and len(unread) == len(tokens):
        refuse("That key opens none of the passwords here. It belongs to another instance or backup.")
    again = {token: key.encrypt(text.encode()).decode() for token in unread if (text := _open(token))}
    if key_path().exists():
        key_path().rename(key_path().with_name(f"{KEY_FILE}.replaced-{int(time.time())}"))
    _write(raw.strip().encode())
    return again


def decrypt(token: str) -> str:
    text = _open(token)
    if text is None:
        refuse("This can't be read with the key in use. Put back the secrets.key it was saved with.", 409)
    return text


def peek(token: str) -> str:
    """For a page, which shows the rest of the record whatever the key."""
    return _open(token) or ""
