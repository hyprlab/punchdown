"""Drawings from an icon library, made safe to put in a page: only drawing
elements and their attributes are kept, and nothing that reaches outside the
drawing or runs."""

import re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)

TAG_NAMES = """
    a animate animateMotion animateTransform circle clipPath defs desc ellipse feBlend feColorMatrix
    feComposite feDropShadow feFlood feGaussianBlur feMerge feMergeNode feMorphology feOffset filter g
    line linearGradient marker mask mpath path pattern polygon polyline radialGradient rect set stop svg
    symbol text textPath title tspan use
"""
ATTRIBUTE_NAMES = """
    accumulate additive attributeName begin calcMode class clip-path clip-rule clipPathUnits color cx cy
    d dur dx dy fill fill-opacity fill-rule filter filterUnits flood-color flood-opacity font-family
    font-size font-style font-weight from gradientTransform gradientUnits height id in in2 k1 k2 k3 k4
    keyPoints keySplines keyTimes letter-spacing markerHeight markerWidth mask maskContentUnits
    maskUnits mode offset opacity operator orient paint-order path patternContentUnits patternTransform
    patternUnits points preserveAspectRatio primitiveUnits r radius refX refY repeatCount repeatDur
    restart result rotate rx ry spreadMethod startOffset stdDeviation stop-color stop-opacity stroke
    stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit stroke-opacity
    stroke-width style text-anchor to transform type values vector-effect viewBox width x x1 x2
    xChannelSelector y y1 y2 yChannelSelector
"""
TAGS, ATTRIBUTES = frozenset(TAG_NAMES.split()), frozenset(ATTRIBUTE_NAMES.split())
# Plain paint is fine in a style; anything that can fetch or run is not.
STYLE_DENY = re.compile(r"(url\s*\(|expression\s*\(|@import|behavior\s*:)", re.I)


def _local(name: str) -> str:
    return name.rpartition("}")[2]


def _allowed(name: str, value: str) -> bool:
    if name == "href":
        return value.startswith("#")  # a gradient of its own, not something elsewhere
    if name not in ATTRIBUTES or "javascript:" in value.replace(" ", "").lower():
        return False
    return name != "style" or not STYLE_DENY.search(value)


def _clean(element: ET.Element) -> None:
    for name, value in list(element.attrib.items()):
        if not _allowed(_local(name), value):
            del element.attrib[name]
    for child in list(element):
        if _local(child.tag) in TAGS:
            _clean(child)
        else:
            element.remove(child)


def clean_body(body: str) -> str:
    """The inside of an icon with only what is allowed left, or "" for one
    that can't be read."""
    try:
        root = ET.fromstring(f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}">{body}</svg>')
    except ET.ParseError:
        return ""
    _clean(root)
    inside = "".join(ET.tostring(child, encoding="unicode") for child in root)
    return inside.replace(f' xmlns="{SVG_NS}"', "")


def _turned(entry: dict) -> str:
    """How Iconify turns or mirrors an icon that is another one's alias."""
    left, top, width, height = (entry[key] for key in ("left", "top", "width", "height"))
    turns = []
    if entry["rotate"]:
        turns.append(f"rotate({entry['rotate'] % 4 * 90} {left + width / 2} {top + height / 2})")
    if entry["hFlip"]:
        turns.append(f"translate({left * 2 + width} 0) scale(-1 1)")
    if entry["vFlip"]:
        turns.append(f"translate(0 {top * 2 + height}) scale(1 -1)")
    return " ".join(turns)


def document(entry: dict, color: str = "") -> str:
    """An icon of the library (icon_library.py) as a file. Its symbol is what
    a page draws from, in the text's color; the rest is for seeing it on its
    own, in the color it was given."""
    box = " ".join(str(entry[key]) for key in ("left", "top", "width", "height"))
    # What the page around it sets for its own icons is set back.
    plain = 'fill="#000" stroke="none" stroke-width="1" stroke-linecap="butt" stroke-linejoin="miter"'
    style = f' style="color:{color}"' if color else ""
    return (
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" viewBox="{box}"{style}>'
        f'<symbol id="i" viewBox="{box}"><g {plain}>'
        f'<g transform="{_turned(entry)}">{entry["body"]}</g></g></symbol>'
        f'<use href="#i"/></svg>'
    )
