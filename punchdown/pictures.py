"""Pictures people send: a photo, an icon, the logo on the labels. Each is
read by what it holds, never by its name, and made no larger than it is shown."""

import io
import xml.etree.ElementTree as ET

from PIL import Image, ImageOps, UnidentifiedImageError

from .validation import refuse

SVG_ROOTS = ("svg", "{http://www.w3.org/2000/svg}svg")
RASTER = ("PNG", "JPEG", "WEBP")


def read(upload, most_mb: int, what: str) -> bytes:
    data = upload.read(most_mb * 1024 * 1024 + 1) if upload else b""
    if not data:
        refuse(f"Choose {what}.")
    if len(data) > most_mb * 1024 * 1024:
        refuse(f"{what.capitalize()} can be at most {most_mb} MB.")
    return data


def is_svg(data: bytes) -> bool:
    return data.lstrip()[:5] in (b"<?xml", b"<svg ")


def svg(data: bytes) -> bytes:
    """An SVG as it is, once it is known to be one."""
    # No DOCTYPE, so no entities: nothing to expand and nothing to fetch.
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        refuse("The SVG can't have a DOCTYPE. Save it again as plain SVG.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        refuse("That SVG can't be read.")
    if root.tag not in SVG_ROOTS:
        refuse("That file is not an SVG image.")
    return data


def raster(data: bytes, fit: tuple[int, int], kind: str, refusal: str) -> bytes:
    """A picture turned the right way up, made to fit, and without what a
    phone writes in it, such as where it was taken."""
    try:
        with Image.open(io.BytesIO(data), formats=RASTER) as image:
            picture = ImageOps.exif_transpose(image).convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        refuse(refusal)
    picture.thumbnail(fit)
    out = io.BytesIO()
    picture.save(out, kind, **({"optimize": True} if kind == "PNG" else {"quality": 85}))
    return out.getvalue()
