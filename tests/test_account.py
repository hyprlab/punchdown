"""Per-user preferences (POST /settings) and changing one's own password."""

import io
import re
from datetime import timedelta

import pytest
from PIL import Image

from punchdown import files
from punchdown.library import Upload
from punchdown.models import User, db, utcnow


def me(app) -> User:
    with app.app_context():
        return User.query.filter_by(username="admin@example.com").one()


def test_settings_answers_ok_and_an_empty_body_changes_nothing(app, post, admin):
    before = me(app)
    assert post("/settings").get_json() == {"ok": True}
    after = me(app)
    assert (after.name, after.theme, after.view_mode, after.infinite_scroll) == (
        before.name,
        before.theme,
        before.view_mode,
        before.infinite_scroll,
    )


@pytest.mark.parametrize(
    "sent, stored",
    [
        ("  Ada Lovelace  ", "Ada Lovelace"),
        ("x" * 130, "x" * 120),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_name(app, post, admin, sent, stored):
    post("/settings", {"name": sent})
    assert me(app).name == stored


def test_a_cleared_name_shows_the_email(client, post, admin):
    post("/settings", {"name": ""})
    html = client.get("/").data.decode()
    assert '<span class="user-name" id="user-name">admin@example.com</span>' in html
    assert '<span class="avatar" id="user-avatar">A</span>' in html
    assert 'id="user-email" hidden>' in html


@pytest.mark.parametrize(
    "theme, stored",
    [
        ("dark", "dark"),
        ("light", "light"),
        ("system", "system"),
        ("blue", "system"),
        (None, "system"),
    ],
)
def test_theme(app, client, post, admin, theme, stored):
    post("/settings", {"theme": theme})
    assert me(app).theme == stored
    assert f'data-theme-pref="{stored}"' in client.get("/").data.decode()


@pytest.mark.parametrize("view, stored", [("list", "list"), ("cards", "cards"), ("grid", "list")])
def test_view_mode(app, post, admin, view, stored):
    post("/settings", {"view_mode": view})
    assert me(app).view_mode == stored


@pytest.mark.parametrize(
    "sent, stored", [(False, False), (0, False), ("", False), (True, True), ("no", True)]
)
def test_infinite_scroll(app, post, admin, sent, stored):
    post("/settings", {"infinite_scroll": sent})
    assert me(app).infinite_scroll is stored


def test_preferences_render_in_the_appearance_section(client, post, admin):
    post("/settings", {"theme": "dark", "view_mode": "list", "infinite_scroll": False})
    html = client.get("/").data.decode()
    assert '<input type="radio" name="theme" value="dark" checked>' in html
    assert '<input type="radio" name="view_mode" value="list" checked>' in html
    assert '<input type="checkbox" id="infinite-scroll" >' in html


# ———— password ————


def sign_in(app, username, password) -> int:
    from .conftest import token_for

    other = app.test_client()
    token = token_for(other)
    return other.post("/login", data={"_csrf": token, "username": username, "password": password}).status_code


@pytest.mark.parametrize("body", [{"current": "wrong", "new": "password2"}, {"new": "password2"}])
def test_the_current_password_must_be_right(post, admin, body):
    resp = post("/account/password", body)
    assert resp.status_code == 403
    assert resp.get_json() == {"error": "Current password is wrong."}


@pytest.mark.parametrize("new", ["", "short", "1234567"])
def test_a_new_password_needs_eight_characters(post, admin, new):
    resp = post("/account/password", {"current": "password1", "new": new})
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "New passwords need at least 8 characters."}


def test_a_missing_new_password_is_too_short(post, admin):
    resp = post("/account/password", {"current": "password1"})
    assert resp.status_code == 400


def test_changing_the_password(app, post, admin):
    assert post("/account/password", {"current": "password1", "new": "password2"}).get_json() == {"ok": True}
    assert sign_in(app, "admin@example.com", "password1") == 401
    assert sign_in(app, "admin@example.com", "password2") == 302


def test_a_remembered_session_stays_remembered(app, csrf):
    from .conftest import token_for

    client = app.test_client()
    token = token_for(client)
    client.post(
        "/setup", json={"username": "admin@example.com", "password": "password1"}, headers={"X-CSRF": token}
    )
    assert client.get_cookie(client.application.config["REMEMBER_COOKIE_NAME"]) is not None
    resp = client.post(
        "/account/password", json={"current": "password1", "new": "password2"}, headers={"X-CSRF": token}
    )
    assert resp.status_code == 200
    client.delete_cookie(client.application.config["SESSION_COOKIE_NAME"])
    # The new remember-me cookie alone signs the browser back in.
    assert client.get("/", headers={"Accept": "text/html"}).status_code == 200


def test_a_session_without_remember_me_gets_no_cookie(app, client, csrf, admin):
    client.post("/logout", headers={"X-CSRF": csrf})
    token = csrf
    client.post("/login", data={"_csrf": token, "username": "admin@example.com", "password": "password1"})
    client.delete_cookie(client.application.config["REMEMBER_COOKIE_NAME"])
    resp = client.post(
        "/account/password", json={"current": "password1", "new": "password2"}, headers={"X-CSRF": token}
    )
    assert resp.status_code == 200
    assert client.get_cookie(client.application.config["REMEMBER_COOKIE_NAME"]) is None


def face(client) -> str:
    """The photo on the account card in the sidebar."""
    return "".join(
        re.findall(r'<aside class="sidebar has-face"[^>]*url\(\'([^\']+)\'\)', client.get("/docs").text)
    )


@pytest.mark.parametrize("role", ["viewer", "editor"])
def test_a_photo_of_oneself(app, client, second_user, role):
    other, token = second_user
    with app.app_context():
        User.query.filter_by(username="other@example.com").one().role = role
        db.session.commit()
    picture = io.BytesIO()
    Image.new("RGB", (1200, 900), "green").save(picture, "JPEG")

    def send(data):
        sent = {"file": (io.BytesIO(data), "me ') red.jpg")}
        return other.post("/account/photo", data=sent, headers={"X-CSRF": token}).get_json()

    assert send(b"text") == {"error": "A photo must be a JPEG, PNG or WebP image."}
    url = send(picture.getvalue())["url"]
    assert not face(other)  # not until it is saved
    other.post("/settings", json={"photo": url}, headers={"X-CSRF": token})
    assert face(other) == url and not face(client)
    with Image.open(io.BytesIO(other.get(url).data)) as image:
        assert image.size == (512, 384)
    # The admin sees it in the list of users.
    assert re.search(rf'manage-item has-face" data-user="2"[^>]*{url}', client.get("/docs").text)
    with app.app_context():
        Upload.query.update({"created_at": utcnow() - timedelta(days=8)})
        db.session.commit()
        assert files.sweep() == 0
    other.post("/settings", json={"name": "Bo"}, headers={"X-CSRF": token})
    assert face(other) == url
    other.post("/settings", json={"photo": ""}, headers={"X-CSRF": token})
    assert not face(other)
    with app.app_context():
        assert files.sweep() == 1


def test_the_photo_of_an_account_that_is_gone(app, client, csrf, post, second_user):
    other, token = second_user
    picture = io.BytesIO()
    Image.new("RGB", (9, 9)).save(picture, "PNG")
    picture.seek(0)
    sent = other.post("/account/photo", data={"file": (picture, "a.png")}, headers={"X-CSRF": token})
    other.post("/settings", json={"photo": sent.get_json()["url"]}, headers={"X-CSRF": token})
    assert post("/admin/users/2/delete").status_code == 200
    with app.app_context():
        Upload.query.update({"created_at": utcnow() - timedelta(days=8)})
        db.session.commit()
        assert files.sweep() == 1
