"""Backups: what is in one, when they are made, and going back to one."""

import io
import json
import sqlite3
import tarfile
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pytest

from punchdown import __version__, backup_files, backups, worker
from punchdown.library import Document
from punchdown.models import db, set_setting, utcnow

from .conftest import add, token_for, write

FILE = {"file": (io.BytesIO(b"port 22"), "sshd.conf")}


def made(app) -> list[Path]:
    with app.app_context():
        return [backups.folder() / row["name"] for row in backups.listing()]


def back_up(app, post) -> Path:
    assert post("/admin/backups").status_code == 200
    return made(app)[0]


def send(client, csrf, data: bytes):
    form = {"file": (io.BytesIO(data), "backup.tar.gz")}
    return client.post("/admin/backups/upload", data=form, headers={"X-CSRF": csrf})


def archive(manifest=None, **entries) -> bytes:
    """An archive of anything: name=bytes, or name=TarInfo."""
    out = io.BytesIO()
    said = {"app": "punchdown", "version": "0.1.0", "made": "2026-01-01T00:00:00"} | (manifest or {})
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in ({"backup.json": json.dumps(said).encode()} | entries).items():
            entry = data if isinstance(data, tarfile.TarInfo) else tarfile.TarInfo(name)
            entry.size = 0 if entry is data else len(data)
            tar.addfile(entry, None if entry is data else io.BytesIO(data))
    return out.getvalue()


def test_what_is_in_one(app, client, csrf, post, admin):
    write(post, "Kept")
    add(post, credentials=[{"username": "root", "password": "hunter2"}])
    client.post("/files", data={"file": (io.BytesIO(b"port 22"), "a.conf")}, headers={"X-CSRF": csrf})
    path = back_up(app, post)
    with tarfile.open(path) as tar:
        names = tar.getnames()
        said = json.load(tar.extractfile("backup.json"))
    assert names[:3] == ["backup.json", "punchdown.db", "uploads"] and len(names) == 4
    assert (said["documents"], said["assets"], said["users"], said["files"]) == (1, 1, 1, 1)
    assert not [name for name in names if "key" in name]
    html = client.get("/").get_data(as_text=True)
    assert path.name in html and "1 document, 1 hardware and software, 1 file<" in html
    copy = client.get(f"/admin/backups/{path.name}")
    assert copy.data == path.read_bytes() and "attachment" in copy.headers["Content-Disposition"]


def test_two_in_one_second(app, post, admin):
    for _ in range(3):
        back_up(app, post)
    assert len(made(app)) == 3


def test_going_back(app, client, csrf, post, admin):
    document = write(post, "Before")
    upload = client.post("/files", data=dict(FILE), headers={"X-CSRF": csrf}).get_json()["url"]
    token = post("/account/tokens", {"write": True}).get_json()["token"]
    path = back_up(app, post)
    post(f"/docs/{document}", {"title": "Changed since"})
    write(post, "New")
    with app.app_context():
        for file in (Path(app.config["DATA_DIR"]) / "uploads").iterdir():
            file.unlink()
    assert post(f"/admin/backups/{path.name}/restore").get_json() == {"ok": True}
    # Signed in still, with the token the page has.
    html = client.get("/docs").get_data(as_text=True)
    assert "Before" in html and "Changed since" not in html
    assert write(post, "Later")
    assert client.get(upload).data == b"port 22"
    assert "Before" in client.get("/search?q=before").get_data(as_text=True)
    assert (
        app.test_client().get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    )
    # What was here is a backup too.
    before = next(p for p in made(app) if "-before-" in p.name)
    post(f"/admin/backups/{before.name}/restore")
    assert "Changed since" in client.get("/docs").get_data(as_text=True)
    left = [p.name for p in Path(app.config["DATA_DIR"]).iterdir() if p.name.startswith(".")]
    assert left == []


def test_going_back_to_before_there_was_this_admin(app, client, post, second_user):
    path = back_up(app, post)
    other, token = second_user
    post("/admin/users/2/role", {"role": "admin"})
    sent = other.post(f"/admin/backups/{path.name}/restore", json={}, headers={"X-CSRF": token})
    assert sent.status_code == 200
    assert other.get("/").status_code == 302  # an ordinary account again, and signed out
    assert client.get("/").status_code == 200


def test_bringing_one_from_elsewhere(app, client, csrf, post, admin):
    write(post, "Moved")
    data = back_up(app, post).read_bytes()
    resp = send(client, csrf, data)
    assert resp.status_code == 200 and "-uploaded-" in resp.get_json()["name"]
    assert resp.get_json()["when"].endswith(" UTC")
    assert {p.name.split("-")[1] for p in made(app)} == {"manual", "uploaded"}


LINK = tarfile.TarInfo("uploads/abc")
LINK.type, LINK.linkname = tarfile.SYMTYPE, "/etc/passwd"
OTHER = "There is something in this archive that no backup has, so it isn't restored."
NOT_ONE = "This isn't a Punchdown backup."


@pytest.mark.parametrize(
    "data, error",
    [
        (b"not an archive", NOT_ONE),
        (archive({"app": "hyprvolt"}), NOT_ONE),
        (archive(), NOT_ONE),
        (archive({"made": "last week"}), NOT_ONE),
        (archive({"made": None}), NOT_ONE),
        (archive({"made": "2026-01-01T00:00:00+02:00"}), NOT_ONE),
        (archive(**{"../evil": b"x"}), OTHER),
        (archive(**{"uploads/../../evil": b"x"}), OTHER),
        (archive(**{"/etc/evil": b"x"}), OTHER),
        (archive(**{"secrets.key": b"x"}), OTHER),
        (archive(**{"uploads/abc": LINK}), OTHER),
        (archive(**{"punchdown.db": b"x" * 5000}), "The database in this backup is damaged."),
        (
            archive({"version": "9.0.0"}),
            f"It was made by version 9.0.0, and this is {__version__}. Update this one first.",
        ),
    ],
)
def test_what_is_not_a_backup(app, client, csrf, admin, data, error):
    resp = send(client, csrf, data)
    assert resp.status_code == 400 and resp.get_json() == {"error": error}
    assert made(app) == [] and not [p for p in Path(app.config["BACKUP_DIR"]).iterdir()]


def test_one_cut_short(app, client, csrf, post, admin):
    data = back_up(app, post).read_bytes()
    refused = send(client, csrf, data[: len(data) // 2])
    assert refused.status_code == 400 and "damaged" in refused.get_json()["error"]


def test_one_without_an_admin(app, client, csrf, post, admin, tmp_path):
    with app.app_context():
        copy = tmp_path / "copy.db"
        backup_files.copy_database(backup_files.database(), copy)
    with closing(sqlite3.connect(copy)) as conn:
        conn.execute("UPDATE users SET is_admin = 0")
        conn.commit()
    refused = send(client, csrf, archive(**{"punchdown.db": copy.read_bytes()}))
    assert refused.status_code == 400 and "no admin account" in refused.get_json()["error"]


def test_no_file(client, csrf, admin):
    refused = client.post("/admin/backups/upload", data={}, headers={"X-CSRF": csrf})
    assert refused.get_json() == {"error": "Choose a backup file."}


def test_deleting_one_and_names_that_are_not_one(app, client, post, admin):
    path = back_up(app, post)
    (path.parent / "notes.txt").write_text("not ours")
    assert made(app) == [path]
    for name in ("notes.txt", "punchdown-manual-2020-01-01-000000.tar.gz", "..%2fpunchdown.db"):
        assert post(f"/admin/backups/{name}/delete").status_code == 404
        assert client.get(f"/admin/backups/{name}").status_code == 404
    assert post(f"/admin/backups/{path.name}/delete").get_json() == {"ok": True}
    assert made(app) == [] and (path.parent / "notes.txt").exists()


def test_one_that_cannot_be_read_is_still_listed(app, client, post, admin):
    path = back_up(app, post)
    path.write_bytes(b"x")
    assert "Can't be read" in client.get("/").get_data(as_text=True)
    assert post(f"/admin/backups/{path.name}/restore").get_json() == {"error": NOT_ONE}


def test_the_schedule(app, post, admin):
    back_up(app, post)
    assert post("/admin/backups/schedule", {"backup_hours": 12, "backup_keep": 2}).status_code == 200
    assert post("/admin/backups/schedule", {"backup_keep": 0}).status_code == 400
    with app.app_context():
        for hours in (40, 30, 20):  # made that long ago
            path = backups.make("auto")
            said = backup_files.manifest(path) | {
                "made": (utcnow() - timedelta(hours=hours)).isoformat(timespec="seconds")
            }
            path.write_bytes(archive(said))
        assert backups.scheduled() == 1
        kinds = [row["kind"] for row in backups.listing()]
        assert sorted(kinds) == ["auto", "auto", "manual"]  # only its own are cleared away
        assert backups.scheduled() == 0
        set_setting("backup_hours", "0")
        assert backups.scheduled() == 0


def test_never_means_never(app):
    with app.app_context():
        set_setting("backup_hours", "0")
        assert backups.scheduled() == 0 and backups.listing() == []


def test_the_worker_makes_one_before_it_empties_the_trash(app, post, admin):
    write(post, "Old")
    post("/records/document/1/delete")
    with app.app_context():
        Document.query.one().deleted_at = utcnow() - timedelta(days=31)
        db.session.commit()
    worker.run_once(app)
    with app.app_context():
        assert Document.query.count() == 0
    (path,) = made(app)
    post(f"/admin/backups/{path.name}/restore")
    with app.app_context():
        assert Document.query.one().title == "Old"


def test_another_folder(app, post, admin, tmp_path):
    app.config["BACKUP_DIR"] = str(tmp_path / "disk" / "punchdown")
    assert back_up(app, post).parent == tmp_path / "disk" / "punchdown"


def test_only_sqlite(app, post, admin):
    app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://x"
    assert post("/admin/backups").get_json() == {"error": "Only an SQLite database can be backed up here."}


def test_a_page_from_before_a_restore_gets_no_error(app, post, client, admin):
    """The CSRF token stays, so what is open can save."""
    path = back_up(app, post)
    before = token_for(client)
    post(f"/admin/backups/{path.name}/restore")
    with client.session_transaction() as session:
        assert session["_csrf"] == before
