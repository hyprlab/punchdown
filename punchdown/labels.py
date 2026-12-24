"""Asset tags: 4 x 1 inch labels for a label printer, one for each piece of
hardware. Each has the owner and logo (brand.py), the asset tag in large type,
the name, the serial number, the first IP and MAC address, and a QR code that
opens the asset's page, with every document about it.

The page prints from the browser, or downloads as a PDF whose pages are the
label's own size. Both are the one template, in the real units of labels.css.
"""

import io

import segno
from flask import Blueprint, abort, jsonify, render_template, request, send_file, url_for
from flask_login import login_required
from markupsafe import Markup
from sqlalchemy import func

from . import brand, numbering, pdf, shell
from .catalog import KINDS, of_family
from .library import Asset
from .security import admin_required
from .validation import json_body, refuse

bp = Blueprint("labels", __name__)

LIMIT = 300


def qr(url: str) -> Markup:
    """A small quiet zone: the label's own white makes up the rest."""
    code = segno.make(url, error="m", micro=False)
    return Markup(code.svg_inline(border=2, omitsize=True, dark="#000", svgclass="label-qr"))


def _chosen() -> list[Asset]:
    """The one asset ?id= names, or the hardware list as it was filtered."""
    hardware = Asset.live().filter(Asset.kind.in_([kind.key for kind in of_family("hardware")]))
    if "id" in request.args:
        return hardware.filter_by(id=request.args.get("id", type=int)).all()
    if request.args.get("kind") in KINDS:
        hardware = hardware.filter_by(kind=request.args["kind"])
    return hardware.order_by(func.lower(Asset.name)).limit(LIMIT).all()


def _label(asset: Asset) -> dict:
    row = next((r for r in asset.interfaces if r.get("ip")), {})
    mac = row.get("mac") or next((r["mac"] for r in asset.interfaces if r.get("mac")), "")
    return {
        "name": asset.name,
        "tag": asset.details.get("asset_tag", ""),
        "lines": [
            (label, value)
            for label, value in (
                ("S/N", asset.details.get("serial")),
                ("IP", row.get("ip")),
                ("MAC", mac.upper()),
            )
            if value
        ],
        "qr": qr(url_for("assets.page", record_id=asset.id, _external=True)),
    }


def _context() -> dict:
    assets = _chosen()
    single = assets[0] if "id" in request.args and assets else None
    return {
        "labels": [_label(asset) for asset in assets],
        "single": single,
        "kind": KINDS.get(request.args.get("kind", "")),
        "owner": brand.owner(),
        "logo": brand.logo_url(),
    }


@bp.get("/labels")
@login_required
def page():
    return shell.page("labels.html", **_context())


@bp.get("/labels.pdf")
@login_required
def download():
    context = _context()
    if not context["labels"]:
        abort(404)
    found = brand.logo()
    files = {url_for("labels.logo"): (found.data, found.mime)} if found else {}
    document = pdf.render(render_template("labels_pdf.html", **context), files)
    subject = context["single"].name if context["single"] else "hardware"
    return send_file(
        io.BytesIO(document),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=pdf.file_name(f"Labels {subject}"),
        max_age=0,
    )


# ———— Settings > Asset tags ————


@bp.post("/labels/numbering")
@admin_required
def save_numbering():
    numbering.save(json_body())
    return jsonify(ok=True, next=numbering.upcoming())


@bp.get("/labels/logo")
@login_required
def logo():
    found = brand.logo() or abort(404)
    response = send_file(io.BytesIO(found.data), mimetype=found.mime, max_age=0)
    # An SVG opened on its own runs no script.
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'; style-src 'unsafe-inline'"
    return response


@bp.post("/labels/owner")
@admin_required
def save_owner():
    brand.set_owner(json_body().get("owner"))
    return jsonify(ok=True)


@bp.post("/labels/logo")
@admin_required
def save_logo():
    sent = request.files.get("file")
    if sent is None:
        refuse("Choose a logo.")
    brand.save_logo(sent)
    return jsonify(ok=True, url=brand.logo_url())


@bp.post("/labels/logo/remove")
@admin_required
def remove_logo():
    brand.remove_logo()
    return jsonify(ok=True)
