"""Files in documents: what is kept, how it is served, and when it goes."""

import io
from datetime import timedelta

import pytest

from punchdown import files
from punchdown.library import Upload
from punchdown.models import db, utcnow

from .conftest import add, write

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


@pytest.fixture()
def upload(client, csrf, admin):
    def send(data=PNG, name="rack.png"):
        return client.post("/files", data={"file": (io.BytesIO(data), name)}, headers={"X-CSRF": csrf})

    return send


def test_an_image_is_shown(client, upload):
    sent = upload(name="photos/my [rack].png").get_json()
    assert sent["markdown"] == f"![my (rack)]({sent['url']})"
    shown = client.get(sent["url"])
    assert shown.data == PNG and shown.mimetype == "image/png"
    assert "attachment" not in shown.headers.get("Content-Disposition", "")
    assert (
        "immutable" in shown.headers["Cache-Control"]
        and "sandbox" in shown.headers["Content-Security-Policy"]
    )


@pytest.mark.parametrize(
    "name, data", [("x.svg", b"<svg onload='x'/>"), ("page.png", b"<html>"), ("a.conf", b"a")]
)
def test_anything_else_is_a_download_whatever_its_name(client, upload, name, data):
    sent = upload(data, name).get_json()
    assert sent["markdown"] == f"[{name}]({sent['url']})"
    shown = client.get(sent["url"])
    assert shown.mimetype == "application/octet-stream"
    assert shown.headers["Content-Disposition"].startswith("attachment")


@pytest.mark.parametrize(
    "start, mime",
    [
        (PNG, "image/png"),
        (b"\xff\xd8\xff\xe0", "image/jpeg"),
        (b"GIF89a", "image/gif"),
        (b"RIFF0000WEBPVP8 ", "image/webp"),
        (b"0000ftypavif0000", "image/avif"),
        (b"RIFF0000WAVE", ""),
    ],
)
def test_images_are_known_by_their_first_bytes(start, mime):
    assert files.image_type(start) == mime


def test_what_is_refused(app, client, csrf, upload):
    assert client.post("/files", headers={"X-CSRF": csrf}).get_json() == {"error": "Choose a file."}
    app.config["MAX_UPLOAD_MB"] = 0
    assert upload().get_json() == {"error": "Files can be at most 0 MB."}


def test_a_file_needs_a_sign_in(app, client, upload):
    url = upload().get_json()["url"]
    assert "/login" in app.test_client().get(url).headers["Location"]
    assert client.get("/files/none/x.png").status_code == 404


def test_the_worker_removes_what_nothing_mentions(app, post, upload):
    in_document, in_notes, unused, fresh = (upload(name=f"{n}.png").get_json() for n in range(4))
    trashed = write(post, "Shows it", in_document["markdown"])
    post(f"/records/document/{trashed}/delete")
    add(post, notes=in_notes["markdown"])
    with app.app_context():
        for row in Upload.query.filter(Upload.name != "3.png"):
            row.created_at = utcnow() - timedelta(days=8)
        db.session.commit()
        assert files.sweep() == 1
        db.session.commit()
        assert {row.name for row in Upload.query} == {"0.png", "1.png", "3.png"}
        assert len(list(files.folder().iterdir())) == 3
    assert unused and fresh
