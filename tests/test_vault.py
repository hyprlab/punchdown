"""The passwords' key: where it is kept, and what happens without it."""

import stat

import pytest
from cryptography.fernet import Fernet

from punchdown import vault
from punchdown.library import Credential

from .conftest import add


@pytest.fixture()
def context(app):
    with app.app_context():
        yield app


def test_the_key_is_a_file_only_the_app_reads(context):
    assert vault.source() == "none" and vault.encrypt("") == "" and vault.source() == "none"
    token = vault.encrypt("hunter2")
    assert vault.decrypt(token) == "hunter2" and vault.source() == "file"
    assert stat.S_IMODE(vault.key_path().stat().st_mode) == 0o600
    kept = vault.key_path().read_bytes()
    vault.encrypt("again")
    assert vault.key_path().read_bytes() == kept


def test_a_key_from_the_environment(context):
    context.config["SECRETS_KEY"] = Fernet.generate_key().decode()
    assert vault.decrypt(vault.encrypt("x")) == "x"
    assert vault.source() == "environment" and not vault.key_path().exists()


def test_without_the_key_the_page_opens_and_the_password_does_not(app, client, post, admin):
    asset = add(post, credentials=[{"label": "SSH", "username": "root", "password": "x"}])
    with app.app_context():
        login = Credential.query.one().id
    app.config["SECRETS_KEY"] = Fernet.generate_key().decode()
    assert "SSH" in client.get(f"/assets/{asset}").get_data(as_text=True)
    refused = post(f"/assets/{asset}/logins/{login}")
    assert refused.status_code == 409 and "secrets.key" in refused.get_json()["error"]


def test_a_key_that_is_not_one(app, post, admin):
    app.config["SECRETS_KEY"] = "nonsense"
    refused = post("/assets", {"name": "a", "kind": "server", "credentials": [{"password": "x"}]})
    assert refused.status_code == 500 and "SECRETS_KEY is not a valid key" in refused.get_json()["error"]
