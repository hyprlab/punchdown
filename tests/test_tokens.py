"""API tokens: making and revoking them, and what they do and don't open."""

from datetime import timedelta

import pytest

from punchdown.api.tokens import ApiToken
from punchdown.models import db, utcnow

from .conftest import write


def make(post, **body) -> str:
    resp = post("/account/tokens", body)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["token"]


def call(app, token, path="/api/v1/me", method="GET", **more):
    """A program: it has no cookies, only its token."""
    headers = {"Authorization": f"Bearer {token}"} | more.pop("headers", {})
    return app.test_client().open(path, method=method, headers=headers, **more)


def test_a_token_is_shown_once(app, client, post, admin):
    token = make(post, name="Script")
    assert token.startswith("pd_") and len(token) == 46
    html = client.get("/").get_data(as_text=True)
    assert "Script" in html and token[:8] in html and token not in html
    with app.app_context():
        kept = ApiToken.query.one()
        assert token not in (kept.token_hash, kept.start) and kept.read_only and kept.last_used_at is None


def test_a_name_is_made_up_when_none_is_given(client, post, admin):
    make(post)
    make(post, name="  ")
    html = client.get("/").get_data(as_text=True)
    assert 'data-name="Token 1"' in html and 'data-name="Token 2"' in html


def test_when_it_was_last_used(app, client, post, admin):
    token = make(post)
    assert call(app, token).get_json()["user"] == "Ada"
    with app.app_context():
        kept = ApiToken.query.one()
        first = kept.last_used_at
        assert first is not None
        call(app, token)
        db.session.refresh(kept)
        assert kept.last_used_at == first  # once a minute is enough
        kept.last_used_at = utcnow() - timedelta(hours=1)
        db.session.commit()
    call(app, token)
    assert "used now" in client.get("/").get_data(as_text=True)


@pytest.mark.parametrize(
    "header, words",
    [
        (None, "Send an API token"),
        ("Bearer pd_wrong", "isn't one of this instance's"),
        ("Basic abc", "isn't one of"),
        ("Bearer", "isn't one of"),
    ],
)
@pytest.mark.parametrize("path, method", [("/api/v1/me", "GET"), ("/api/v1", "GET"), ("/mcp", "POST")])
def test_without_one_nothing_opens(app, client, admin, header, words, path, method):
    """Not even for someone signed in: the session doesn't count here."""
    resp = client.open(path, method=method, headers={"Authorization": header} if header else {})
    assert resp.status_code == 401 and words in resp.get_json()["error"]
    assert resp.headers["WWW-Authenticate"].startswith("Bearer")


def test_a_token_opens_no_page(app, post, admin):
    token = make(post, write=True)
    assert call(app, token, "/").status_code == 302
    assert call(app, token, "/docs", "POST", json={"title": "x"}).status_code == 400
    assert "Set-Cookie" not in call(app, token).headers


def test_a_token_that_only_reads(app, post, admin):
    token = make(post)
    refused = call(app, token, "/api/v1/documents", "POST", json={"title": "x"})
    assert refused.status_code == 403
    assert refused.get_json() == {"error": "This token only reads, so it can't do this."}


def test_a_viewer_s_token_never_writes(app, second_user, post):
    other, csrf = second_user
    resp = other.post("/account/tokens", json={"write": True}, headers={"X-CSRF": csrf})
    token = resp.get_json()["token"]
    refused = call(app, token, "/api/v1/documents", "POST", json={"title": "x"})
    assert refused.status_code == 403 and "This account only reads the library" in refused.get_json()["error"]
    # Nor does one made as an editor, once its account is one no more.
    post("/admin/users/2/role", {"role": "editor"})
    token = other.post("/account/tokens", json={"write": True}, headers={"X-CSRF": csrf}).get_json()["token"]
    assert call(app, token, "/api/v1/documents", "POST", json={"title": "x"}).status_code == 200
    post("/admin/users/2/role", {"role": "viewer"})
    assert call(app, token, "/api/v1/documents", "POST", json={"title": "x"}).status_code == 403


def test_revoking(app, post, second_user):
    token = make(post)
    other, csrf = second_user
    assert other.post("/account/tokens/1/revoke", json={}, headers={"X-CSRF": csrf}).status_code == 404
    assert call(app, token).status_code == 200
    assert post("/account/tokens/1/revoke").get_json() == {"ok": True}
    assert call(app, token).status_code == 401


def test_it_goes_with_its_account(app, second_user, post):
    other, csrf = second_user
    token = other.post("/account/tokens", json={}, headers={"X-CSRF": csrf}).get_json()["token"]
    post("/admin/users/2/delete")
    assert call(app, token).status_code == 401


def test_there_is_an_end_to_them(post, admin):
    for _ in range(20):
        make(post)
    refused = post("/account/tokens")
    assert refused.status_code == 400 and "20 tokens" in refused.get_json()["error"]


def test_before_the_setup(client):
    for method, path in (("GET", "/api/v1/me"), ("POST", "/mcp")):
        resp = client.open(path, method=method)
        assert resp.status_code == 503 and "isn't set up yet" in resp.get_json()["error"]


def test_a_saved_record_says_who(app, client, post, admin):
    """What a token writes, its account wrote."""
    token = make(post, write=True)
    done = call(app, token, "/api/v1/documents", "POST", json={"title": "By a script"}).get_json()
    assert "Ada" in client.get(f"/docs/{done['id']}").get_data(as_text=True)
    assert write(post)
