"""First-run setup wizard.

Shown exactly once: while the instance has zero users, every request is steered
to /setup. The wizard creates the admin account and the initial instance
settings in one POST, signs the admin in, and hands over to the guide that
fills the library (guide.py). There is no seeded account and no default
password.
"""

import threading

from flask import Blueprint, Flask, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import login_user

from . import guide
from .errors import for_programs, json_error
from .models import User, db, set_setting
from .validation import (
    check,
    clean_email,
    clean_name,
    email_problem,
    json_body,
    password_problem,
    refuse,
)

bp = Blueprint("setup", __name__)

# Held while the admin is created, so only one request can finish the setup.
_creating = threading.Lock()

# What a fresh install may still reach: the wizard, its files, the health check.
OPEN_BEFORE_SETUP = (
    "setup.wizard",
    "setup.submit",
    "static",
    "site.icons",
    "site.manifest",
    "health.healthz",
)


def init_app(app: Flask) -> None:
    # Once a user exists the answer can never go back to True, so it is kept
    # for the life of the app and the query skipped on every request.
    app.extensions["setup_done"] = False
    app.before_request(steer_to_setup)


def needs_setup() -> bool:
    if current_app.extensions["setup_done"]:
        return False
    if db.session.query(User.id).first() is not None:
        current_app.extensions["setup_done"] = True
        return False
    return True


def steer_to_setup():
    """A fresh install (zero users) goes to the wizard, nowhere else."""
    if request.endpoint in OPEN_BEFORE_SETUP:
        return None
    if needs_setup():
        if for_programs():
            return json_error("This instance isn't set up yet. Open it in a browser first.", 503)
        return redirect(url_for("setup.wizard"))
    return None


@bp.route("/setup")
def wizard():
    if not needs_setup():
        return redirect(url_for("auth.login"))
    return render_template("setup.html")


def refuse_if_done() -> None:
    if not needs_setup():
        refuse("This instance is already set up.", 409)


@bp.route("/setup", methods=["POST"])
def submit():
    refuse_if_done()
    data = json_body()
    username = clean_email(data.get("username"))
    password = data.get("password") or ""
    check(email_problem(username))
    check(password_problem(password))

    # The check at the top is stale by now: other requests ran while this one
    # sent its body, which a client can delay for as long as it likes.
    with _creating:
        db.session.rollback()  # look again, not at what that check saw
        refuse_if_done()
        admin = User.create(username, password, name=clean_name(data.get("name")), role="admin")
        current_app.extensions["setup_done"] = True
    guide.begin()
    set_setting("registration_open", "1" if data.get("registration_open") else "0")

    login_user(admin, remember=True)
    return jsonify(ok=True)
