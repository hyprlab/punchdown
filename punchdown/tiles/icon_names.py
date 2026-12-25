"""Icons by the names Tiles writes (Homepage's: plex.svg, mdi-server-#4488cc)
and those kept here (plex.svg, mdi:server#4488cc). An icon only one side can
draw, such as an upload, has no name on the other."""

import re

SETS = {"mdi": "mdi", "si": "simple-icons"}
GLYPH = re.compile(r"(mdi|si)-([a-z0-9]+(?:-[a-z0-9]+)*?)(?:-(#[0-9a-f]{6}))?")
LOGO = re.compile(r"([a-z0-9][a-z0-9._-]{0,110}?)(?:\.(?:svg|png|webp))?")
KEPT = re.compile(r"(mdi|simple-icons):([a-z0-9-]+)(#[0-9a-f]{6})?")


def from_tiles(name: str) -> str | None:
    """What it is called here, "" for none and None for one there is not here."""
    said = name.strip().lower()
    if not said:
        return ""
    glyph = GLYPH.fullmatch(said)
    if glyph:
        return f"{SETS[glyph[1]]}:{glyph[2]}{glyph[3] or ''}"
    logo = LOGO.fullmatch(said.removeprefix("sh-"))
    return f"{logo[1]}.svg" if logo else None


def to_tiles(source: str) -> str | None:
    if not source or source.endswith(".svg"):
        return source
    kept = KEPT.fullmatch(source)
    if not kept:
        return None
    prefix = next(short for short, full in SETS.items() if full == kept[1])
    return "-".join(filter(None, (prefix, kept[2], kept[3])))
