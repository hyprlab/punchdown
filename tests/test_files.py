"""Files in documents: what is kept, how it is served, and when it goes."""

import io
import re
from datetime import timedelta

import pytest
from PIL import Image

from punchdown import files
from punchdown.library import Asset, Document, Upload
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


@pytest.fixture()
def photo(client, csrf, admin):
    def send(data, name="IMG 1.jpg"):
        return client.post("/files/photo", data={"file": (io.BytesIO(data), name)}, headers={"X-CSRF": csrf})

    return send


def phone_photo() -> bytes:
    """One taken sideways, that says where."""
    exif = Image.Exif()
    exif[0x0112] = 6  # turn it a quarter to see it upright
    exif[0x010F] = "Phone in the basement"
    out = io.BytesIO()
    Image.new("RGB", (3000, 1500), "green").save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_a_photo_is_turned_upright_and_says_nothing_more(app, client, post, photo):
    url = photo(phone_photo()).get_json()["url"]
    kept = client.get(url)
    assert kept.mimetype == "image/webp" and b"basement" not in kept.data
    with Image.open(io.BytesIO(kept.data)) as image:
        assert image.size == (1000, 2000) and not image.getexif()
    server = add(post, photo=url)
    assert f'src="{url}"' in client.get(f"/assets/{server}").text
    with app.app_context():
        Upload.query.update({"created_at": utcnow() - timedelta(days=8)})
        db.session.commit()
        assert files.sweep() == 0
        post(f"/assets/{server}", {"name": "pve1", "kind": "server", "photo": ""})
        assert db.session.get(Asset, server).photo_id is None
        assert files.sweep() == 1


def test_a_photo_that_is_none(app, upload, photo):
    assert photo(b"text").get_json()["error"] == "A photo must be a JPEG, PNG or WebP image."
    assert photo(b"").get_json()["error"] == "Choose a photo."
    conf = upload(b"a", "a.conf").get_json()["url"]
    with app.app_context():
        assert [files.photo_id(raw) for raw in (conf, "/files/none/x.png", None)] == [None] * 3


def test_the_pictures_of_a_document(app, client, post, photo):
    cover, *urls = [photo(phone_photo(), f"IMG {n}.jpg").get_json()["url"] for n in range(4)]
    rows = [{"url": url} for url in [urls[2], urls[0], urls[2], "/files/none/x.png", urls[1]]] + ["odd"]
    ident = write(post, "Rack", cover=cover, photos=rows)
    page = client.get(f"/docs/{ident}").text
    assert f'data-photo href="{cover}"' in page and f'<img src="{cover}"' in page
    shown = re.findall(r'class="gallery-thumb" data-photo href="([^"]+)"', page)
    assert shown == [urls[2], urls[0], urls[1]]
    assert "a title and nothing else" not in page
    assert f'class="card-cover" src="{cover}?small=1"' in client.get("/docs?view=cards").text
    form = client.get(f"/docs/{ident}/form").text
    assert f'name="cover" value="{cover}"' in form and form.index(urls[2]) < form.index(urls[0])
    with Image.open(io.BytesIO(client.get(f"{cover}?small=1").data)) as image:
        assert image.size == (320, 640)
    with app.app_context():
        Upload.query.update({"created_at": utcnow() - timedelta(days=8)})
        db.session.commit()
        assert files.sweep() == 0
    post(f"/docs/{ident}", {"title": "Rack", "body": "Text", "version": 1})  # as the API saves one
    assert len(re.findall("gallery-thumb", client.get(f"/docs/{ident}").text)) == 3
    post(f"/docs/{ident}", {"title": "Rack", "version": 2, "cover": "", "photos": [{"url": urls[1]}]})
    with app.app_context():
        assert files.sweep() == 3
        assert [row.position for row in db.session.get(Document, ident).gallery] == [0]


def test_a_file_that_is_no_photo_is_never_made_smaller(client, upload):
    url = upload().get_json()["url"]
    assert client.get(f"{url}?small=1").data == client.get(url).data
