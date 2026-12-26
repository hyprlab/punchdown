"""Who may do what: an account that only reads, one that edits, an admin."""

import pytest
from werkzeug.exceptions import Forbidden

from punchdown.admin import PERMISSIONS
from punchdown.models import ROLES, User, db

ADMIN_POSTS = [
    "/admin/instance",
    "/admin/registration",
    "/admin/turnstile",
    "/admin/turnstile/disable",
    "/admin/users",
    "/admin/users/1/password",
    "/admin/users/1/role",
    "/admin/users/1/delete",
    "/admin/new-role",
    "/admin/key",
    "/admin/key/copy",
    "/admin/backups",
    "/admin/backups/schedule",
    "/admin/backups/upload",
    "/admin/backups/x/restore",
    "/admin/backups/x/delete",
    "/labels/owner",
    "/labels/logo",
    "/labels/logo/remove",
    "/import/hyprvolt",
    "/import/csv",
    "/import/csv/columns",
    "/import/csv/undo",
    "/admin/tiles/connect",
    "/admin/tiles/disconnect",
    "/admin/tiles/bring",
    "/admin/tiles/undo",
    "/admin/tiles/ways",
    "/admin/tiles/sync",
    "/admin/tiles/links/1/unlink",
]
EDITOR_POSTS = [
    "/docs",
    "/docs/1",
    "/docs/1/task",
    "/assets",
    "/assets/1",
    "/assets/1/logins/1",
    "/assets/1/documents",
    "/records/document/1/pin",
    "/records/document/1/delete",
    "/records/document/1/restore",
    "/records/document/1/purge",
    "/trash/empty",
    "/tags",
    "/tags/rename",
    "/tags/delete",
    "/files",
    "/tiles/1",
    "/tiles/apply",
    "/tiles/records/1",
    "/tiles/records/1/join",
]

# ———— admin required ————


@pytest.mark.parametrize("url", ADMIN_POSTS)
def test_admin_routes_refuse_a_plain_account(second_user, url):
    other, token = second_user
    resp = other.post(url, json={"username": "bad"}, headers={"X-CSRF": token})
    assert resp.status_code == 403
    assert resp.get_json() == {"error": Forbidden.description}


@pytest.mark.parametrize(
    "url", ["/admin/users/99/delete", "/admin/users/99/password", "/admin/users/99/role"]
)
def test_the_admin_check_comes_before_looking_up_the_user(second_user, url):
    other, token = second_user
    assert other.post(url, json={}, headers={"X-CSRF": token}).status_code == 403


# ———— accounts that only read ————


@pytest.mark.parametrize("url", EDITOR_POSTS + ADMIN_POSTS)
def test_an_account_that_only_reads_changes_nothing(second_user, url):
    other, token = second_user
    assert other.post(url, json={}, headers={"X-CSRF": token}).status_code == 403


@pytest.mark.parametrize(
    "url",
    [
        "/docs/form",
        "/assets/new",
        "/assets/form?kind=server",
        "/admin/backups/x",
        "/admin/tiles/review",
        "/tiles/new",
        "/tiles/records/1",
    ],
)
def test_an_account_that_only_reads_gets_no_forms_or_files(second_user, url):
    assert second_user[0].get(url).status_code == 403


# ———— the table in Settings > Users ————

PROBES = {
    "Read and search the library": ("GET", "/search?q=x"),
    "Print labels": ("GET", "/labels"),
    "Make API tokens with their own role": ("POST", "/account/tokens"),
    "Add, change and delete records": ("POST", "/docs"),
    "See saved usernames and passwords": ("POST", "/assets/1/logins/1"),
    "Manage tags": ("POST", "/tags"),
    "Approve changes between Tiles and Punchdown": ("POST", "/tiles/apply"),
    "Connect to Tiles and match its services": ("POST", "/admin/tiles/connect"),
    "Import from Hyprvolt or a spreadsheet": ("POST", "/import/csv"),
    "Set up asset tags and labels": ("POST", "/labels/numbering"),
    "Manage users and their roles": ("POST", "/admin/users"),
    "Back up and restore": ("POST", "/admin/backups/x/restore"),
    "Download and import the encryption key": ("POST", "/admin/key"),
    "Change instance and security settings": ("POST", "/admin/instance"),
}


@pytest.mark.parametrize("role", ROLES)
def test_the_table_of_roles_says_what_the_routes_do(app, second_user, role):
    other, token = second_user
    with app.app_context():
        User.query.filter_by(username="other@example.com").one().role = role
        db.session.commit()
    refused = {
        what
        for what, (method, url) in PROBES.items()
        if other.open(url, method=method, json={}, headers={"X-CSRF": token}).status_code == 403
    }
    assert refused == {what for what, least in PERMISSIONS if ROLES.index(role) < ROLES.index(least)}
    assert PROBES.keys() == {what for what, _least in PERMISSIONS}
