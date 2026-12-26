"""Database models.

Schema changes go through ``migrate()`` in ``migrations.py``: ``ALTER TABLE``
guarded by a column check, no migration framework. SQLite in one volume is the
whole storage story (see docs/ARCHITECTURE.md).
"""

import hashlib
from datetime import UTC, datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from . import database  # noqa: F401  (its SQLite connection listeners register on import)

db = SQLAlchemy()


# The views of a list of records a person can choose as their default.
VIEWS = ("cards", "list")
# What an account may do, each more than the one before: read the library but
# not its passwords, change it and see them, and run the instance.
ROLES = ("viewer", "editor", "admin")


def utcnow() -> datetime:
    """Naive UTC. SQLite has no timezone type, so everything stored is UTC and
    every comparison goes through this."""
    return datetime.now(UTC).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)  # an email address
    name = db.Column(db.String(120))
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    # The two columns behind role, below.
    can_edit = db.Column(db.Boolean, default=False, nullable=False)
    # Preferences live on the account, not in localStorage, so they follow the
    # user to another browser.
    theme = db.Column(db.String(10), default="system", nullable=False)  # system|light|dark
    view_mode = db.Column(db.String(10), default="list", nullable=False)  # cards|list
    infinite_scroll = db.Column(db.Boolean, default=True, nullable=False)
    photo_id = db.Column(db.ForeignKey("uploads.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    photo = db.relationship("Upload")

    @classmethod
    def find(cls, username: str) -> "User | None":
        """The account with this email, whatever its case."""
        return cls.query.filter(func.lower(cls.username) == username.strip().lower()).first()

    @classmethod
    def create(
        cls,
        username: str,
        password: str,
        name: str | None = None,
        role: str = "viewer",
    ) -> "User":
        user = cls(username=username, name=name, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    @property
    def display_name(self) -> str:
        return self.name or self.username

    @property
    def role(self) -> str:
        return "admin" if self.is_admin else "editor" if self.can_edit else "viewer"

    @role.setter
    def role(self, name: str) -> None:
        self.is_admin, self.can_edit = name == "admin", name != "viewer"

    @property
    def may_edit(self) -> bool:
        return self.is_admin or self.can_edit

    def get_id(self) -> str:
        """What the session and the remember-me cookie hold: the id and a
        stamp of the password. A new password changes the stamp, so every
        other session and remember-me cookie of the account ends."""
        return f"{self.id}.{self.password_stamp}"

    @property
    def password_stamp(self) -> str:
        return hashlib.sha256(self.password_hash.encode()).hexdigest()[:12]

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Setting(db.Model):
    """Instance-wide key/value settings an admin edits at runtime.

    A stored value always wins over the matching environment variable, which
    is only the fresh-install default.
    """

    __tablename__ = "settings"

    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(500), nullable=False)


def get_setting(key: str) -> str | None:
    row = db.session.get(Setting, key)
    return row.value if row else None


def int_setting(key: str, fallback: int) -> int:
    raw = get_setting(key)
    if raw is not None:
        try:
            return int(raw)
        except ValueError:
            pass
    return fallback


def set_setting(key: str, value: str) -> None:
    row = db.session.get(Setting, key)
    if row:
        row.value = value
    else:
        db.session.add(Setting(key=key, value=value))
    db.session.commit()
