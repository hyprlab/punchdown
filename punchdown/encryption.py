"""Settings > Encryption, for admins: the key the passwords are encrypted
with (vault.py), keeping a copy of it and putting one back, and who looked at
which password."""

from datetime import timedelta

from flask import Blueprint, jsonify
from flask_login import current_user

from . import vault
from .library import Asset, Credential
from .models import User, db, get_setting, set_setting, utcnow
from .security import admin_required
from .throttle import confirm_password
from .tiles.client import TOKEN
from .validation import Refused, json_body, refuse

bp = Blueprint("encryption", __name__, url_prefix="/admin/key")

LATEST = 10
KEEP_DAYS = 365


class Reveal(db.Model):
    """A password shown or copied. The names stay when what they name goes."""

    __tablename__ = "reveals"

    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    who = db.Column(db.String(120), nullable=False)
    asset_id = db.Column(db.ForeignKey("assets.id", ondelete="SET NULL"))
    asset_name = db.Column(db.String(200), nullable=False)
    label = db.Column(db.String(80), default="", nullable=False)

    asset = db.relationship(Asset)


def record(asset: Asset, login: Credential) -> None:
    who = current_user.display_name[:120]
    db.session.add(Reveal(who=who, asset_id=asset.id, asset_name=asset.name, label=login.label))
    db.session.commit()


def forget() -> int:
    """The worker's: drop what is over a year old."""
    return Reveal.query.filter(Reveal.at < utcnow() - timedelta(days=KEEP_DAYS)).delete()


def _tokens() -> list[str]:
    """Everything encrypted: usernames, passwords and the way into Tiles."""
    rows = db.session.query(Credential.username, Credential.password).all()
    return [token for row in [*rows, (get_setting(TOKEN),)] for token in row if token]


def status() -> dict:
    tokens, problem = _tokens(), ""
    try:
        unread = sum(not vault.readable(token) for token in tokens) if tokens else 0
    except Refused as refused:  # SECRETS_KEY isn't a key
        unread, problem = len(tokens), refused.message
    return {
        "source": vault.source(),
        "saved": get_setting("key_saved") or "",
        "total": Credential.query.count(),
        "unread": unread,
        "problem": problem,
        "people": [user.display_name for user in User.query.order_by(User.name) if user.may_edit],
        "reveals": Reveal.query.order_by(Reveal.id.desc()).limit(LATEST).all(),
    }


@bp.post("/copy")
@admin_required
def copy():
    """The key, for the browser to make a file of, to keep away from the
    server and its backups. It opens every password at once, so the admin's own
    is asked for again: being signed in on this screen isn't enough."""
    confirm_password(json_body().get("password"), "That isn't your password.")
    key = vault.current()
    if not key:
        refuse("There is no key yet. It is made when the first password is saved.", 404)
    set_setting("key_saved", utcnow().date().isoformat())
    answer = jsonify(ok=True, name=vault.KEY_FILE, key=key)
    answer.headers["Cache-Control"] = "no-store"
    return answer


@bp.post("")
@admin_required
def put_back():
    again = vault.put_back(str(json_body().get("key") or ""), _tokens())
    for login in Credential.query:
        login.username = again.get(login.username, login.username)
        login.password = again.get(login.password, login.password)
    if (tiles := get_setting(TOKEN)) in again:
        set_setting(TOKEN, again[tiles])
    db.session.commit()
    return jsonify(ok=True, unread=sum(not vault.readable(token) for token in _tokens()))
