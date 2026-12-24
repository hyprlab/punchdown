"""Labels: which are printed and what is on one, the PDF and what it may
fetch, and the owner and logo an admin sets."""

import io
import re
import zlib

import pytest
from PIL import Image

from punchdown import pdf
from punchdown.brand import LabelLogo

from .conftest import add

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M0 0h9v9z"/></svg>'


def page_sizes(document: bytes) -> list[str]:
    """Each page's size in points, read from the PDF's compressed objects."""
    objects = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", document, re.S):
        try:
            objects.append(zlib.decompress(match.group(1)))
        except zlib.error:
            continue
    return [size.decode() for size in re.findall(rb"/MediaBox \[([^\]]*)\]", b"".join([document, *objects]))]


def picture(size=(3000, 300), kind="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "black").save(out, kind)
    return out.getvalue()


@pytest.fixture()
def logo(client, csrf, admin):
    def send(data, name="logo.png"):
        files = {"file": (io.BytesIO(data), name)} if data is not None else {}
        return client.post("/labels/logo", data=files, headers={"X-CSRF": csrf})

    return send


@pytest.fixture()
def rack(post, admin):
    row = {"ip": "10.0.1.5", "mac": "d0:94:66:4a:1b:20"}
    server = add(
        post, "pve1", details={"asset_tag": "HL-0001", "serial": "7XK2"}, interfaces=[{"name": "x"}, row]
    )
    add(post, "tank", "nas", interfaces=[{"ip": "10.0.1.6"}, {"mac": "d0:94:66:4a:1b:21"}])
    add(post, "Jellyfin", "service")
    return server


def test_a_label(client, rack):
    page = client.get(f"/labels?id={rack}").get_data(as_text=True)
    assert page.count('class="label"') == 1
    for text in ("HL-0001", "pve1", "7XK2", "10.0.1.5", "D0:94:66:4A:1B:20", 'class="label-qr"'):
        assert text in page


def test_labels_for_the_list_as_it_was_filtered(client, rack):
    everything = client.get("/labels").get_data(as_text=True)
    assert everything.count('class="label"') == 2 and "D0:94:66:4A:1B:21" in everything
    assert client.get("/labels?kind=nas").get_data(as_text=True).count('class="label"') == 1
    assert 'class="label"' not in client.get("/labels?id=99").get_data(as_text=True)


def test_the_pdf(client, logo, post, rack):
    post("/labels/owner", {"owner": "Homelab"})
    logo(SVG, "logo.svg")
    one = client.get(f"/labels.pdf?id={rack}")
    assert one.data.startswith(b"%PDF") and page_sizes(one.data) == ["0 0 288 72"]
    assert 'filename="Labels pve1.pdf"' in one.headers["Content-Disposition"]
    assert 'filename="Labels hardware.pdf"' in client.get("/labels.pdf").headers["Content-Disposition"]
    assert client.get("/labels.pdf?id=99").status_code == 404


def test_a_pdf_only_reads_this_app_s_files(app):
    with app.test_request_context(base_url="http://localhost"):
        assert pdf._local("http://localhost/labels/logo", {"/labels/logo": (b"x", "image/png")})[0] == b"x"
        assert pdf._local("http://localhost/static/css/labels.css", {})[1] == "text/css"
        for url in (
            "http://192.168.1.1/",
            "file:///etc/passwd",
            "http://localhost/static/../../config.py",
            "http://localhost/static/none.css",
            "http://localhost/hardware",
        ):
            with pytest.raises(ValueError):
                pdf._local(url, {})
        assert pdf.file_name(' a/b:c?"') == "a b c.pdf" and pdf.file_name("//") == "Download.pdf"


# ———— The owner and logo ————


def test_the_owner_is_on_every_label(client, post, rack):
    post("/labels/owner", {"owner": "Sam's homelab"})
    assert "Property of Sam&#39;s homelab" in client.get("/labels").get_data(as_text=True)
    assert post("/labels/owner", {"owner": "x" * 81}).status_code == 400
    post("/labels/owner", {"owner": ""})
    assert "Property of" not in client.get("/labels?partial=1").get_data(as_text=True)


@pytest.mark.parametrize("kind", ["PNG", "JPEG", "WEBP"])
def test_a_picture_becomes_a_png_that_prints_sharp(app, client, logo, kind):
    url = logo(picture(kind=kind)).get_json()["url"]
    shown = client.get(url)
    assert shown.mimetype == "image/png"
    with Image.open(io.BytesIO(shown.data)) as image:
        assert image.size == (1200, 120)
    logo(SVG)
    with app.app_context():
        assert LabelLogo.query.one().mime == "image/svg+xml"
    shown = client.get("/labels/logo")
    assert shown.data == SVG and "sandbox" in shown.headers["Content-Security-Policy"]


@pytest.mark.parametrize(
    "data, error",
    [
        (None, "Choose a logo."),
        (b"", "Choose a logo."),
        (b"x" * (2 * 1024 * 1024 + 1), "The logo can be at most 2 MB."),
        (b"GIF89a", "The logo must be a PNG, JPEG, WebP or SVG image."),
        (b"<svg <", "That SVG can't be read."),
        (b"<?xml version='1.0'?><html/>", "That file is not an SVG image."),
        (
            b"<?xml version='1.0'?><!DOCTYPE svg><svg/>",
            "The SVG can't have a DOCTYPE. Save it again as plain SVG.",
        ),
    ],
)
def test_what_a_logo_may_not_be(logo, data, error):
    assert logo(data).get_json() == {"error": error}


def test_removing_the_logo(client, post, logo):
    logo(SVG)
    assert "/labels/logo?v=" in client.get("/").get_data(as_text=True)
    post("/labels/logo/remove")
    assert client.get("/labels/logo").status_code == 404
