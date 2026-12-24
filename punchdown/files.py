"""Files put in documents: images shown in the page, anything else as a link
to download. Stored in DATA_DIR/uploads under a random name, and only served
to someone signed in."""

import secrets
from datetime import timedelta
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, request, send_file, url_for
from flask_login import login_required

from .library import Asset, Document, Upload
from .models import db, utcnow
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


def folder() -> Path:
    path = Path(current_app.config["DATA_DIR"]) / "uploads"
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


def describe(filename: str, data: bytes) -> Upload:
    """The row for a file: a name of its own to be stored under, and its type
    by what it holds."""
    name = Path(filename.replace("\\", "/")).name[:200] or "file"
    mime = image_type(data[:16]) or "application/octet-stream"
    return Upload(token=secrets.token_hex(16), name=name, mime=mime, size=len(data))


def store(token: str, data: bytes) -> None:
    (folder() / token).write_bytes(data)


def url_of(row: Upload) -> str:
    return url_for("files.show", token=row.token, name=row.name)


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
    response = send_file(path, mimetype=row.mime, as_attachment=not image, download_name=row.name)
    # The bytes under a token never change.
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response


def sweep() -> int:
    """Remove files no text mentions any more, a week after they came: one
    may be in a draft that isn't saved yet. The trash counts as mentioning."""
    count = 0
    for row in Upload.query.filter(Upload.created_at < utcnow() - timedelta(days=7)):
        used = Document.query.filter(Document.body.contains(row.token)).first()
        used = used or Asset.query.filter(Asset.notes.contains(row.token)).first()
        if used is None:
            (folder() / row.token).unlink(missing_ok=True)
            db.session.delete(row)
            count += 1
    return count
