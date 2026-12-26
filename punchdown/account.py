"""The signed-in person's own preferences, photo and password."""

from flask import Blueprint, current_app, jsonify, request, session
from flask_login import current_user, login_required, login_user

from . import files
from .models import VIEWS, db
from .throttle import confirm_password
from .validation import check, clean_name, json_body, password_problem

bp = Blueprint("account", __name__)

THEMES = ("system", "light", "dark")
PHOTO_FIT = (512, 512)


@bp.post("/settings")
@login_required
def settings():
    data = json_body()
    if "name" in data:
        current_user.name = clean_name(data.get("name"))
    if data.get("theme") in THEMES:
        current_user.theme = data["theme"]
    if data.get("view_mode") in VIEWS:
        current_user.view_mode = data["view_mode"]
    if "infinite_scroll" in data:
        current_user.infinite_scroll = bool(data["infinite_scroll"])
    if "photo" in data:
        current_user.photo_id = files.photo_id(data["photo"])
    db.session.commit()
    return jsonify(ok=True)


@bp.post("/account/photo")
@login_required
def photo():
    """Keep a photo for an account, whatever its role. It is theirs once saved
    with the other settings, like a record's photo is with its form."""
    row = files.kept_photo(request.files.get("file"), PHOTO_FIT, "photo")
    return jsonify(ok=True, url=files.url_of(row))


@bp.post("/account/password")
@login_required
def change_password():
    data = json_body()
    confirm_password(data.get("current"), "Current password is wrong.")
    new = data.get("new", "")
    check(password_problem(new, "New passwords"))
    user = current_user._get_current_object()
    user.set_password(new)
    db.session.commit()
    # Every other session of this account ends with the old password; this
    # one carries on under the new one.
    csrf = session.get("_csrf")
    login_user(user, remember=bool(request.cookies.get(current_app.config["REMEMBER_COOKIE_NAME"])))
    if csrf:
        session["_csrf"] = csrf
    return jsonify(ok=True)
