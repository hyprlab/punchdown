"""Configuration.

Everything an operator can change is an environment variable with a working
default, so the app starts with no configuration at all. Values an admin
changes while the app runs live in the ``settings`` table instead (see
``models.get_setting``); the variables here are only the fresh-install
defaults for those.
"""

import hashlib
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _secret_key(data_dir: Path) -> str:
    """SECRET_KEY from the environment, otherwise a generated one kept in the
    data directory, so sessions survive a restart."""
    env = os.environ.get("SECRET_KEY")
    if env:
        return env
    keyfile = data_dir / ".secret_key"
    if keyfile.exists():
        return keyfile.read_text().strip()
    key = secrets.token_hex(32)
    keyfile.write_text(key)
    keyfile.chmod(0o600)
    return key


def _cookie_name(kind: str, key: str) -> str:
    """Named after the secret key, so each install has its own. Browsers share
    cookies between the ports of one host: under Flask's default names, any
    other app at the same address signed this one out when it set its own."""
    return f"punchdown_{kind}_{hashlib.blake2b(key.encode(), digest_size=4).hexdigest()}"


def _flag(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() not in ("0", "false", "no", "")


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _data_dir() -> Path:
    """Where runtime state lives: the SQLite file, the keys, the uploads. In
    Docker it is the /data volume; locally it is ./var, which git ignores. The
    repository's own data/ directory holds tracked assets and is a different thing."""
    folder = Path(os.environ.get("DATA_DIR", BASE_DIR / "var"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def from_environment() -> type:
    """The configuration as the environment has it now. Config, below, is
    this read once at import; a test builds its own after setting variables."""
    data_dir = _data_dir()

    class Config:
        APP_NAME = os.environ.get("APP_NAME", "Punchdown")
        APP_TAGLINE = os.environ.get("APP_TAGLINE", "Document your stuff!")
        # The repository About links to, for the source and, on GitHub, the
        # release notes, the issues and the update check. Empty hides them.
        SOURCE_URL = os.environ.get("SOURCE_URL", "https://github.com/hyprlab/punchdown")

        SECRET_KEY = _secret_key(data_dir)
        # The uploads, and the passwords' key unless SECRETS_KEY gives one (vault.py).
        DATA_DIR = str(data_dir)
        SECRETS_KEY = os.environ.get("SECRETS_KEY", "").strip()
        # The largest file a document takes, in megabytes.
        MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 25)
        SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", f"sqlite:///{data_dir / 'punchdown.db'}")
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

        # The session cookie. SESSION_COOKIE_SECURE stays off by default because
        # the app is often reached over plain HTTP on a LAN; turn it on behind TLS.
        SESSION_COOKIE_NAME = _cookie_name("session", SECRET_KEY)
        REMEMBER_COOKIE_NAME = _cookie_name("remember", SECRET_KEY)
        SESSION_COOKIE_HTTPONLY = True
        SESSION_COOKIE_SAMESITE = "Lax"
        SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE", "0")
        REMEMBER_COOKIE_HTTPONLY = True
        REMEMBER_COOKIE_SAMESITE = "Lax"
        REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

        # How many reverse proxies sit in front of the app (Cloudflare Tunnel,
        # Caddy, Traefik...). 0 trusts no X-Forwarded-* header at all. Setting it
        # higher than the real number lets a client spoof its own IP address.
        TRUST_PROXY = _int("TRUST_PROXY", 0)

        # Cloudflare Turnstile. Leave both unset to run without the challenge.
        TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "")
        TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "")

        # ——— Fresh-install defaults; an admin overrides these at runtime ———
        # Closed: an instance describes its owner's network.
        ALLOW_REGISTRATION = _flag("ALLOW_REGISTRATION", "0")
        # Background worker cadence, in minutes. 0 keeps the thread from starting.
        WORKER_MINUTES = _int("WORKER_MINUTES", 15)
        ITEMS_PER_PAGE = _int("ITEMS_PER_PAGE", 40)

    return Config


Config = from_environment()
