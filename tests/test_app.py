"""What the template guarantees.

These cover what is easy to break while reshaping the app and expensive to
notice later: the setup gate, CSRF, record ownership, the admin guard, and the
error shapes the client depends on. Add to them rather than replacing them.
"""

from .conftest import write


def test_fresh_install_steers_to_setup(client):
    resp = client.get("/")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/setup")


def test_health_answers_before_setup(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True


def test_setup_runs_once(client, csrf, admin):
    assert client.get("/").status_code == 200
    again = client.post(
        "/setup", json={"username": "x@example.com", "password": "password1"}, headers={"X-CSRF": csrf}
    )
    assert again.status_code == 409


def test_post_without_csrf_is_refused(client, csrf, admin):
    resp = client.post("/docs", json={"title": "x"})
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_record_round_trip(client, post, admin):
    document = write(post, "Write it down", "Later.")
    assert "Write it down" in client.get(f"/docs/{document}").get_data(as_text=True)
    assert post(f"/records/document/{document}/delete").status_code == 200
    assert client.get(f"/docs/{document}").status_code == 404
    assert post(f"/records/document/{document}/restore").get_json()["url"] == f"/docs/{document}"
    assert client.get(f"/docs/{document}").status_code == 200


def test_the_library_is_read_by_every_account(post, second_user):
    document = write(post, "Shared")
    assert "Shared" in second_user[0].get(f"/docs/{document}").get_data(as_text=True)


def test_admin_routes_refuse_a_plain_account(second_user):
    other, token = second_user
    assert (
        other.post("/admin/registration", json={"open": False}, headers={"X-CSRF": token}).status_code == 403
    )


def test_admin_cannot_delete_or_demote_itself(client, csrf, admin):
    h = {"X-CSRF": csrf}
    assert (
        client.post(
            "/admin/users",
            json={"username": "b@example.com", "password": "password1", "role": "viewer"},
            headers=h,
        ).status_code
        == 200
    )
    assert client.post("/admin/users/1/delete", headers=h).status_code == 400
    assert client.post("/admin/users/1/role", json={"role": "viewer"}, headers=h).status_code == 400


def test_instance_settings_are_range_checked(client, csrf, admin):
    h = {"X-CSRF": csrf}
    assert client.post("/admin/instance", json={"worker_minutes": 99999}, headers=h).status_code == 400
    assert client.post("/admin/instance", json={"worker_minutes": "x"}, headers=h).status_code == 400
    assert client.post("/admin/instance", json={"worker_minutes": 30}, headers=h).status_code == 200


def test_registration_can_be_closed(client, csrf, admin, app):
    client.post("/admin/registration", json={"open": False}, headers={"X-CSRF": csrf})
    stranger = app.test_client()
    resp = stranger.get("/register")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/login")


def test_login_next_cannot_leave_the_site(client, csrf, admin):
    client.post("/logout", headers={"X-CSRF": csrf})
    for bad in ("https://example.net/", "//example.net/", "/\\example.net"):
        resp = client.post(
            f"/login?next={bad}",
            data={
                "_csrf": csrf,
                "username": admin["username"],
                "password": admin["password"],
            },
        )
        assert resp.headers["Location"] in ("/", "http://localhost/"), bad
        client.post("/logout", headers={"X-CSRF": csrf})


def test_failed_sign_ins_are_throttled(client, csrf, admin):
    client.post("/logout", headers={"X-CSRF": csrf})
    data = {"_csrf": csrf, "username": admin["username"], "password": "wrong-password"}
    codes = [client.post("/login", data=data).status_code for _ in range(9)]
    assert codes[:8] == [401] * 8 and codes[8] == 429


def test_errors_are_json_for_the_api_and_a_page_for_people(client, csrf, admin):
    api = client.get("/assets/999", headers={"X-CSRF": csrf})
    assert api.status_code == 404 and "error" in api.get_json()
    page = client.get("/no-such-page")
    assert page.status_code == 404 and b"error-code" in page.data


def test_signed_out_api_calls_get_json_401(app, admin):
    stranger = app.test_client()
    resp = stranger.get("/docs/1", headers={"Accept": "application/json"})
    assert resp.status_code == 401 and "error" in resp.get_json()


def test_security_headers(client):
    resp = client.get("/login", follow_redirects=True)
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["Cache-Control"] == "no-store"


def test_admin_tab_shows_instance_counts(client, post, admin):
    write(post, "One")
    body = client.get("/").data.decode()
    assert "1 document · 0 hardware and software · 1 user" in body


def test_a_client_that_accepts_anything_is_sent_to_sign_in(app, admin):
    resp = app.test_client().get("/", headers={"Accept": "*/*"})
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
