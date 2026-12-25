"""Icons a person chose for a piece of hardware or software: searched for in
the icon libraries (icon_library.py) or uploaded. The one chosen is copied
here, so a page needs nothing from anywhere else to show it, and a backup of
the database has it."""

import contextlib
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import requests
from flask import Blueprint, Response, abort, current_app, jsonify, request
from flask_login import login_required

from . import pictures, svg
from .icon_library import NAME, IconLibrary, RateLimited
from .library import Artwork, Asset
from .models import db, utcnow
from .security import editor_required
from .validation import json_body, refuse

bp = Blueprint("artwork", __name__, url_prefix="/artwork")

GLYPH = re.compile(rf"(?P<icon>{NAME.pattern}:{NAME.pattern})(?P<color>#[0-9a-f]{{6}})?")
LOGO = re.compile(r"[a-z0-9][a-z0-9._-]{0,120}\.svg")
ADDRESS = re.compile(r"/artwork/(\d+)(?:[?#].*)?")
TONES = ("pale", "dark")
FIT = (256, 256)
MAX_MB = 2
TROUBLE = "The icon library can't be reached right now. Your uploads still work."
WAIT = "Iconify asked this network to wait a few minutes. App logos and your uploads still work."


def library() -> IconLibrary:
    """One for the app, so every request keeps to the wait Iconify asked for."""
    if "icon-library" not in current_app.extensions:
        folder = Path(current_app.config["DATA_DIR"]) / "icon-cache"
        current_app.extensions["icon-library"] = IconLibrary(folder)
    return current_app.extensions["icon-library"]


@bp.errorhandler(RateLimited)
def _limited(_problem):
    return jsonify(error=WAIT), 503


@bp.errorhandler(requests.RequestException)
def _unreachable(_problem):
    return jsonify(error=TROUBLE), 502


# ———— Looking ————


@bp.get("/search")
@editor_required
def search():
    text, prefix = request.args.get("q", "").strip()[:80], request.args.get("set", "")
    if not text or (prefix and not NAME.fullmatch(prefix)):
        return jsonify(ok=True, found=[])
    return jsonify(ok=True, found=library().search(text, prefix))


@bp.get("/logos")
@editor_required
def logos():
    return jsonify(ok=True, found=library().logos())


@bp.get("/logos/<name>")
@editor_required
def logo(name):
    if not LOGO.fullmatch(name):
        abort(404)
    return _picture(library().logo(name), "image/svg+xml")


@bp.get("/glyphs")
@editor_required
def glyphs():
    names = request.args.get("names", "").split(",")[:200]
    found, limited = library().glyphs(names)
    return jsonify(ok=True, found=found, limited=limited)


@bp.get("/uploads")
@editor_required
def uploads():
    rows = Artwork.query.filter_by(uploaded=True).order_by(Artwork.id.desc())
    return jsonify(ok=True, found=[{"id": row.id, "name": row.name, "icon": row.icon} for row in rows])


# ———— Keeping ————


@bp.post("/use")
@editor_required
def use():
    """Keep an icon of a library, and say what to draw for it."""
    data = json_body()
    row = kept(str(data.get("source") or ""), str(data.get("tone") or ""))
    db.session.commit()
    return jsonify(ok=True, icon=row.icon, name=row.name)


def kept(source: str, tone: str = "") -> Artwork:
    """An icon of a library as it is here, copied if it isn't yet. Not committed."""
    # In the same batch another may want it, before either is in the database.
    unsaved = (each for each in db.session.new if isinstance(each, Artwork) and each.source == source)
    row = next(unsaved, None) or Artwork.query.filter_by(source=source).first() or _made(source, tone)
    db.session.add(row)
    return row


def fetch(sources: list[str]) -> None:
    """Have these icons at hand, asked for side by side, so keeping each of
    them is quick. One that can't be had is found out about then."""
    here = {source for (source,) in db.session.query(Artwork.source)}
    wanted, shelf = [source for source in sources if source not in here], library()

    def one(name: str) -> None:
        with contextlib.suppress(requests.RequestException):
            shelf.logo(name)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(one, filter(LOGO.fullmatch, wanted)))
    shelf.glyphs([found["icon"] for found in map(GLYPH.fullmatch, wanted) if found])


def _made(source: str, tone: str) -> Artwork:
    if LOGO.fullmatch(source):
        drawing = library().logo(source)
        tone = tone if tone in TONES else ""
        return Artwork(source=source, name=source[:-4], mime="image/svg+xml", data=drawing, tone=tone)
    glyph = GLYPH.fullmatch(source) or refuse("Choose an icon from the list.")
    found, limited = library().glyphs([glyph["icon"]])
    if limited:
        raise RateLimited
    entry = found.get(glyph["icon"]) or refuse(TROUBLE, 502)
    color = glyph["color"] or ""
    return Artwork(
        source=source,
        name=glyph["icon"].partition(":")[2],
        mime="image/svg+xml",
        data=svg.document(entry, color).encode(),
        # Drawn in the text's color, light or dark, unless it has its own.
        themed=not color and "currentColor" in entry["body"],
    )


@bp.post("/upload")
@editor_required
def upload():
    sent = request.files.get("file")
    data = pictures.read(sent, MAX_MB, "an icon")
    vector = pictures.is_svg(data)
    row = Artwork(
        source=f"upload:{secrets.token_hex(8)}",
        name=Path(sent.filename or "icon").stem[:120],
        mime="image/svg+xml" if vector else "image/png",
        data=pictures.svg(data)
        if vector
        else pictures.raster(data, FIT, "PNG", "An icon must be a PNG, JPEG, WebP or SVG image."),
        uploaded=True,
    )
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, icon=row.icon, name=row.name)


@bp.post("/<int:artwork_id>/delete")
@editor_required
def delete(artwork_id):
    """Forget an upload. What used it goes back to the icon of its kind."""
    row = Artwork.query.filter_by(id=artwork_id, uploaded=True).first() or abort(404)
    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@bp.get("/<int:artwork_id>")
@login_required
def show(artwork_id):
    row = db.session.get(Artwork, artwork_id) or abort(404)
    return _picture(row.data, row.mime)


def _picture(data: bytes, mime: str) -> Response:
    response = Response(data, mimetype=mime)
    # What is under a number, or a logo's name, never changes.
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    # Opened on its own it is a picture and nothing more: no script in it runs.
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'; style-src 'unsafe-inline'"
    return response


def chosen(raw) -> int | None:
    """The id of the artwork a form names by its address."""
    match = ADDRESS.fullmatch(str(raw or ""))
    row = db.session.get(Artwork, int(match[1])) if match else None
    return row.id if row else None


def sweep() -> int:
    """Forget icons chosen in a form that was not saved within a week, as long
    as an upload is kept for one. A person's own icons stay until they are deleted."""
    used = db.select(Asset.artwork_id).where(Asset.artwork_id.is_not(None))
    old = Artwork.created_at < utcnow() - timedelta(days=7)
    return Artwork.query.filter(Artwork.uploaded.is_(False), old, Artwork.id.not_in(used)).delete(
        synchronize_session=False
    )
