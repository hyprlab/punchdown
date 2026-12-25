"""API tokens: Settings > API tokens, and who a request's token belongs to.

A token acts as its account, with that account's role of the moment, or only
reads. It is shown once: what is stored is its hash, enough to recognize it.
"""

import hashlib
import secrets
from datetime import timedelta

from flask import Blueprint, g, jsonify, request
from flask_login import current_user, login_required

from ..models import User, db, utcnow
from ..validation import clean_text, json_body, refuse

bp = Blueprint("tokens", __name__, url_prefix="/account/tokens")

PREFIX = "pd_"
SHOWN = 8  # characters kept to tell one from another
MOST = 20


class ApiToken(db.Model):
    __tablename__ = "api_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    start = db.Column(db.String(SHOWN), nullable=False)
    read_only = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    last_used_at = db.Column(db.DateTime)

    user = db.relationship(User)

    @property
    def may_write(self) -> bool:
        return self.user.may_edit and not self.read_only


def _hash(token: str) -> str:
    # Plain SHA-256 is enough: a token is 256 random bits, not a password.
    return hashlib.sha256(token.encode()).hexdigest()


def bearer() -> ApiToken | None:
    """The token in the Authorization header, and its account signed in for
    this request alone."""
    kind, _space, sent = request.headers.get("Authorization", "").partition(" ")
    if kind.lower() != "bearer":
        return None
    token = ApiToken.query.filter_by(token_hash=_hash(sent.strip())).first()
    if token is None:
        return None
    if token.last_used_at is None or utcnow() - token.last_used_at > timedelta(minutes=1):
        token.last_used_at = utcnow()
        db.session.commit()
    g._login_user = token.user  # where flask-login keeps current_user; the session stays out of it
    return token


# ———— From Settings ————


def own() -> list[ApiToken]:
    return ApiToken.query.filter_by(user_id=current_user.id).order_by(ApiToken.id.desc()).all()


@bp.post("")
@login_required
def create():
    data, count = json_body(), len(own())
    if count >= MOST:
        refuse(f"An account can have {MOST} tokens. Revoke one you no longer use.")
    name = clean_text(data.get("name"), 80, "The name") or f"Token {count + 1}"
    secret = PREFIX + secrets.token_urlsafe(32)
    read_only = not (data.get("write") and current_user.may_edit)
    token = ApiToken(name=name, token_hash=_hash(secret), start=secret[:SHOWN], read_only=read_only)
    token.user_id = current_user.id
    db.session.add(token)
    db.session.commit()
    return jsonify(ok=True, id=token.id, name=name, token=secret)


@bp.post("/<int:token_id>/revoke")
@login_required
def revoke(token_id):
    token = ApiToken.query.filter_by(id=token_id, user_id=current_user.id).first_or_404()
    db.session.delete(token)
    db.session.commit()
    return jsonify(ok=True)
