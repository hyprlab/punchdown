"""Files put in documents: images shown in the page, anything else as a link
to download. Stored in DATA_DIR/uploads under a random name, and only served
to someone signed in."""

import io
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, request, send_file, url_for
from flask_login import login_required
from sqlalchemy import or_

from . import pictures
from .library import Asset, Document, DocumentPhoto, Upload
from .models import User, db, utcnow
from .security import editor_required
from .validation import refuse

bp = Blueprint("files", __name__, url_prefix="/files")

# What the browser shows, known by its first bytes rather than its name. Not
# SVG: it can carry a script.
SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"GIF8": "image/gif",
}


def folder(make: bool = True) -> Path:
    path = Path(current_app.config["DATA_DIR"]) / "uploads"
    if make:
        path.mkdir(exist_ok=True)
    return path


def image_type(start: bytes) -> str:
    """The type of an image that is safe to show, or ""."""
    if start[:4] == b"RIFF" and start[8:12] == b"WEBP":
        return "image/webp"
    if start[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return next((mime for mark, mime in SIGNATURES.items() if start.startswith(mark)), "")


@bp.post("")
@editor_required
def upload():
    """Keep a file and say what to write in the document for it."""
    sent = request.files.get("file")
    if sent is None or not sent.filename:
        refuse("Choose a file.")
    most = current_app.config["MAX_UPLOAD_MB"]
    data = sent.read(most * 1024 * 1024 + 1)
    if len(data) > most * 1024 * 1024:
        refuse(f"Files can be at most {most} MB.", 413)
    row = describe(sent.filename, data)
    store(row.token, data)
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, url=url_of(row), markdown=markdown_for(row))


PHOTO_FIT = (2000, 2000)
SMALL_FIT = (640, 640)  # in a card, a form and a gallery
MOST_PHOTOS = 200


@bp.post("/photo")
@editor_required
def photo():
    """A photo of hardware or software, or for a document, made small enough to
    load quickly and large enough to read a label in."""
    sent = request.files.get("file")
    return jsonify(
        ok=True, url=url_of(kept_photo(sent, PHOTO_FIT, Path(sent.filename or "").stem if sent else ""))
    )


def kept_photo(sent, fit: tuple[int, int], name: str) -> Upload:
    data = pictures.read(sent, current_app.config["MAX_UPLOAD_MB"], "a photo")
    data = pictures.raster(data, fit, "WEBP", "A photo must be a JPEG, PNG or WebP image.")
    row = describe(f"{name or 'photo'}.webp", data)
    store(row.token, data)
    db.session.add(row)
    db.session.commit()
    return row


def photo_id(raw) -> int | None:
    """The photo a form names by its address."""
    token = str(raw or "").removeprefix("/files/").partition("/")[0]
    row = Upload.query.filter_by(token=token).first() if token else None
    return row.id if row and row.mime.startswith("image/") else None


def photo_ids(rows) -> list[int]:
    """The photos of a gallery field, each once."""
    urls = [row.get("url") for row in rows or [] if isinstance(row, dict)]
    return list(dict.fromkeys(filter(None, map(photo_id, urls[:MOST_PHOTOS]))))


def describe(filename: str, data: bytes) -> Upload:
    """The row for a file: a name of its own to be stored under, and its type
    by what it holds."""
    name = Path(filename.replace("\\", "/")).name[:200] or "file"
    mime = image_type(data[:16]) or "application/octet-stream"
    return Upload(token=secrets.token_hex(16), name=name, mime=mime, size=len(data))


def store(token: str, data: bytes) -> None:
    (folder() / token).write_bytes(data)


def url_of(row: Upload, small: bool = False) -> str:
    return url_for("files.show", token=row.token, name=row.name, small=1 if small else None)


def face_url(user: User) -> str:
    """An account's photo. It goes into a style, so a file's own name is not in it."""
    return url_for("files.show", token=user.photo.token, name="photo.webp") if user.photo else ""


def markdown_for(row: Upload) -> str:
    """What a document says to show the file, or to link it."""
    label = row.name.replace("[", "(").replace("]", ")")
    if row.mime.startswith("image/"):
        return f"![{Path(label).stem}]({url_of(row)})"
    return f"[{label}]({url_of(row)})"


@bp.get("/<token>/<path:name>")
@login_required
def show(token, name):
    row = Upload.query.filter_by(token=token).first()
    path = folder() / row.token if row else None
    if path is None or not path.is_file():
        abort(404)
    image = row.mime.startswith("image/")
    # Only a photo, which is always a WebP (photo() above), is known to be one that can be made smaller.
    small = "small" in request.args and row.mime == "image/webp"
    shown = io.BytesIO(pictures.raster(path.read_bytes(), SMALL_FIT, "WEBP", "")) if small else path
    response = send_file(shown, mimetype=row.mime, as_attachment=not image, download_name=row.name)
    # The bytes under a token never change.
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response


def sweep() -> int:
    """Remove files no record has or mentions any more, a week after they came: one
    may be in a draft that isn't saved yet. The trash counts as mentioning."""
    count = 0
    for row in Upload.query.filter(Upload.created_at < utcnow() - timedelta(days=7)):
        in_gallery = Document.gallery.any(DocumentPhoto.upload_id == row.id)
        in_document = or_(Document.body.contains(row.token), Document.cover_id == row.id, in_gallery)
        used = Document.query.filter(in_document).first()
        mentions = or_(Asset.notes.contains(row.token), Asset.photo_id == row.id)
        used = used or Asset.query.filter(mentions).first() or User.query.filter_by(photo_id=row.id).first()
        if used is None:
            (folder() / row.token).unlink(missing_ok=True)
            db.session.delete(row)
            count += 1
    return count
