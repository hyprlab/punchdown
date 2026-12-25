"""Settings > Encryption: a copy of the key, putting one back, and who looked
at which password."""

from datetime import timedelta

import pytest
from cryptography.fernet import Fernet

from punchdown import encryption, vault
from punchdown.encryption import Reveal
from punchdown.library import Credential
from punchdown.models import db, utcnow

from .conftest import add, token_for

MINE = {"password": "password1"}


@pytest.fixture()
def login(app, post, admin):
    """The address of a saved sign-in's password."""
    asset = add(post, credentials=[{"label": "SSH", "username": "root", "password": "hunter2"}])
    with app.app_context():
        return f"/assets/{asset}/logins/{Credential.query.one().id}"


def key_file(app):
    with app.app_context():
        return vault.key_path()


def page(client) -> str:
    return client.get("/").get_data(as_text=True)


def test_a_copy_of_the_key(app, client, post, admin):
    assert post("/admin/key/copy", MINE).status_code == 404 and not key_file(app).exists()
    add(post, credentials=[{"username": "root", "password": "x"}])
    assert "Keep a copy of the key somewhere safe" in page(client)
    copy = post("/admin/key/copy", MINE)
    assert copy.get_json() == {"ok": True, "name": "secrets.key", "key": key_file(app).read_text()}
    assert copy.headers["Cache-Control"] == "no-store"
    assert "Keep a copy of the key somewhere safe" not in page(client)
    assert "Key last downloaded" in page(client)


@pytest.mark.parametrize(
    "body", [{}, {"password": ""}, {"password": "wrong-one"}, {"password": ["password1"]}]
)
def test_the_key_asks_who_it_is_again(app, client, post, login, body):
    refused = post("/admin/key/copy", body)
    assert refused.status_code == 403 and refused.get_json() == {"error": "That isn't your password."}
    assert "Key last downloaded" not in page(client)
    assert client.get("/admin/key").status_code == 405


def test_nobody_keeps_guessing_for_the_key(app, post, login):
    """The count is that of the sign-in, and of changing the password."""
    for n in range(8):
        url, name = ("/admin/key/copy", "password") if n % 2 else ("/account/password", "current")
        assert post(url, {name: "wrong-one"}).status_code == 403
    assert post("/admin/key/copy", MINE).status_code == 429
    assert post("/account/password", {"current": "password1", "new": "password2"}).status_code == 429
    stranger = app.test_client()
    form = {"_csrf": token_for(stranger), "username": "admin@example.com", "password": "password1"}
    assert stranger.post("/login", data=form).status_code == 429


def test_the_page_never_has_the_key(app, client, login):
    assert key_file(app).read_text() not in page(client)


def test_a_key_from_the_environment(app, client, post, admin):
    app.config["SECRETS_KEY"] = Fernet.generate_key().decode()
    assert "In the SECRETS_KEY environment variable" in page(client) and 'id="key-form"' not in page(client)
    assert post("/admin/key/copy", MINE).get_json()["key"] == app.config["SECRETS_KEY"]
    refused = post("/admin/key", {"key": Fernet.generate_key().decode()})
    assert refused.status_code == 400 and "Change it there" in refused.get_json()["error"]


def test_putting_the_key_back(app, client, post, login):
    """As after a restore on another server, where something was saved since."""
    old = key_file(app).read_text()
    key_file(app).unlink()
    assert "can&#39;t be read with the key in use" in page(client) or "can't be read" in page(client)
    assert not key_file(app).exists()  # looking doesn't make one
    add(post, "nas", credentials=[{"username": "admin", "password": "new"}])
    assert post(login).status_code == 409
    assert post("/admin/key", {"key": f" {old}\n"}).get_json() == {"ok": True, "unread": 0}
    assert post(login).get_json()["password"] == "hunter2"
    with app.app_context():
        assert sorted(vault.decrypt(c.password) for c in Credential.query) == ["hunter2", "new"]
        assert sorted(vault.decrypt(c.username) for c in Credential.query) == ["admin", "root"]
    assert len(list(key_file(app).parent.glob("secrets.key.replaced-*"))) == 1


def test_a_key_that_does_not_fit(app, post, login):
    before = key_file(app).read_bytes()
    for key, words in (
        ("nonsense", "isn't an encryption key"),
        (Fernet.generate_key().decode(), "opens none"),
    ):
        refused = post("/admin/key", {"key": key})
        assert refused.status_code == 400 and words in refused.get_json()["error"]
    assert key_file(app).read_bytes() == before
    assert post(login).get_json()["password"] == "hunter2"


def test_a_key_before_anything_is_saved(app, post, admin):
    key = Fernet.generate_key().decode()
    assert post("/admin/key", {"key": key}).get_json() == {"ok": True, "unread": 0}
    assert key_file(app).read_text() == key


def test_a_key_variable_that_is_not_one(app, client, login):
    app.config["SECRETS_KEY"] = "nonsense"
    assert "SECRETS_KEY is not a valid key" in page(client)


def test_who_looked_at_what(app, client, post, login):
    assert "Nobody has shown or copied a password yet" in page(client)
    post(login)
    assert "pve1</a> · SSH" in page(client) and "hunter2" not in page(client)
    post("/records/asset/1/delete")
    post("/records/asset/1/purge")
    with app.app_context():
        kept = Reveal.query.one()
        assert (kept.who, kept.asset_name, kept.label, kept.asset_id) == ("Ada", "pve1", "SSH", None)
        assert encryption.forget() == 0
        kept.at = utcnow() - timedelta(days=366)
        db.session.commit()
        assert encryption.forget() == 1
