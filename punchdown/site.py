"""Two files every page links that the app writes itself: the web manifest,
and the icons as one SVG for the scripts to draw from (suggest.js)."""

import hashlib

from flask import Blueprint, Response, current_app, jsonify

from .icons import PATHS
from .templating import static_url

bp = Blueprint("site", __name__)

ICON_SHEET = (
    '<svg xmlns="http://www.w3.org/2000/svg">'
    + "".join(f'<symbol id="i-{name}" viewBox="0 0 24 24">{shape}</symbol>' for name, shape in PATHS.items())
    + "</svg>"
)
ICONS_VERSION = hashlib.sha256(ICON_SHEET.encode()).hexdigest()[:10]


@bp.get("/icons.svg")
def icons():
    response = Response(ICON_SHEET, mimetype="image/svg+xml")
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@bp.get("/site.webmanifest")
def manifest():
    icons = [
        {
            "src": static_url(f"img/icon-{kind}{size}.png"),
            "sizes": f"{size}x{size}",
            "type": "image/png",
            "purpose": purpose,
        }
        for kind, purpose in (("", "any"), ("maskable-", "maskable"))
        for size in (192, 512)
    ]
    name = current_app.config["APP_NAME"]
    response = jsonify(
        name=name,
        short_name=name,
        start_url="/",
        icons=icons,
        theme_color="#151a23",
        background_color="#151a23",
        display="standalone",
    )
    response.mimetype = "application/manifest+json"
    return response
