"""Instance settings, registration and user management, for admins only."""

from flask import Blueprint, current_app, jsonify
from flask_login import current_user

from . import backups, brand, encryption, numbering, turnstile
from .api import tokens
from .library import Asset, Document
from .models import ROLES, User, db, get_setting, int_setting, set_setting
from .security import admin_required
from .tiles import settings as tiles
from .validation import (
    bounded_int,
    check,
    clean_email,
    clean_name,
    email_problem,
    json_body,
    password_problem,
    refuse,
)

bp = Blueprint("admin", __name__, url_prefix="/admin")

INSTANCE_SETTINGS = {
    # key: (lowest, highest, how the error names it)
    "worker_minutes": (0, 1440, "The background interval"),
    "items_per_page": (10, 500, "The page size"),
}

# What Settings > Users says each role may do, and the least role that may.
# The routes' own guards (security.py) decide; test_access.py compares them.
PERMISSIONS = (
    ("Read and search the library", "viewer"),
    ("Print labels", "viewer"),
    ("Make API tokens with their own role", "viewer"),
    ("Add, change and delete records", "editor"),
    ("See saved usernames and passwords", "editor"),
    ("Manage tags", "editor"),
    ("Approve changes between Tiles and Punchdown", "editor"),
    ("Import from Hyprvolt or a spreadsheet", "admin"),
    ("Connect to Tiles and match its services", "admin"),
    ("Set up asset tags and labels", "admin"),
    ("Manage users and their roles", "admin"),
    ("Back up and restore", "admin"),
    ("Download and import the encryption key", "admin"),
    ("Change instance and security settings", "admin"),
)


def new_role() -> str:
    """What someone who signs up starts as."""
    return "editor" if get_setting("new_role") == "editor" else "viewer"


def pane_context() -> dict:
    """What the settings sections need. Those only an admin has cost an
    ordinary account no query."""
    found = {"api_tokens": tokens.own()}
    if not current_user.is_admin:
        return found
    return found | {
        "roles": ROLES,
        "permissions": [(what, ROLES[ROLES.index(least) :]) for what, least in PERMISSIONS],
        "new_role": new_role(),
        "admin_users": User.query.order_by(User.created_at).all(),
        "admin_stats": {
            "users": User.query.count(),
            "documents": Document.live().count(),
            "assets": Asset.live().count(),
        },
        "inst_worker": int_setting("worker_minutes", current_app.config["WORKER_MINUTES"]),
        "inst_per_page": int_setting("items_per_page", 40),
        "turnstile": turnstile.status(),
        "encryption": encryption.status(),
        "backups": backups.status(),
        "tiles": tiles.pane(),
        "tag_scheme": numbering.scheme(),
        "tag_next": numbering.upcoming(),
        "label_owner": brand.owner(),
        "label_logo": brand.logo_url(),
    }


@bp.post("/instance")
@admin_required
def instance():
    data = json_body()
    for key, (low, high, label) in INSTANCE_SETTINGS.items():
        if key in data:
            # Saved as each passes: a later bad value leaves earlier ones saved.
            set_setting(key, str(bounded_int(data[key], low, high, label)))
    return jsonify(ok=True)


def _role(data: dict, allowed=ROLES) -> str:
    if data.get("role") not in allowed:
        refuse("Choose a role from the list.")
    return data["role"]


@bp.post("/new-role")
@admin_required
def set_new_role():
    """Never admin: that is given to someone by name."""
    role = _role(json_body(), ROLES[:2])
    set_setting("new_role", role)
    return jsonify(ok=True, role=role)


@bp.post("/registration")
@admin_required
def registration():
    open_ = bool(json_body().get("open"))
    set_setting("registration_open", "1" if open_ else "0")
    return jsonify(ok=True, open=open_)


@bp.post("/users")
@admin_required
def create_user():
    data = json_body()
    username = clean_email(data.get("username"))
    password = data.get("password") or ""
    check(email_problem(username))
    check(password_problem(password))
    if User.find(username):
        refuse("An account with that email already exists.", 409)
    user = User.create(username, password, name=clean_name(data.get("name")), role=_role(data))
    return jsonify(ok=True, id=user.id)


@bp.post("/users/<int:user_id>/password")
@admin_required
def reset_password(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        # It would be a way around being asked for it (throttle.py).
        refuse("Change your own password under Account, which asks for the one you have.")
    new = json_body().get("new", "")
    check(password_problem(new))
    user.set_password(new)
    db.session.commit()
    return jsonify(ok=True)


@bp.post("/users/<int:user_id>/role")
@admin_required
def set_role(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        refuse("You can't change your own role. Another admin can.")
    user.role = _role(json_body())
    db.session.commit()
    return jsonify(ok=True, role=user.role)


@bp.post("/users/<int:user_id>/delete")
@admin_required
def delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        refuse("You can't delete your own account from here.")
    db.session.delete(user)  # what they wrote stays: the library is the instance's
    db.session.commit()
    return jsonify(ok=True)
