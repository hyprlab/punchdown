"""Drives as rows in the form and as text in the record: "2 × 1 TB NVMe,
Mirrored, VMs; bought used" is a count, a size, a type, what it is used for and
notes. Text is what is stored, so search and imports need nothing, and a line
that isn't in this shape is all notes."""

import re

from .catalog.choices import DRIVE_TYPES, DRIVES
from .validation import clean_text, refuse

SIZE = r"(?P<number>\d+(?:[.,]\d+)?)\s*(?P<unit>[KMGTP]i?B)\b"
LINE = re.compile(rf"(?:(?P<count>\d{{1,3}})\s*[x×*]\s*)?(?:{SIZE})?\s*(?P<rest>.*)", re.I)
KNOWN = {name.lower() for name in DRIVE_TYPES}
USES = {name.lower() for _heading, choices in DRIVES for name, _hint in choices}
MARKS = str.maketrans(",;", "  ")  # what a line is divided by


def parse(text: str) -> list[dict]:
    return [_row(line.strip()) for line in (text or "").splitlines() if line.strip()]


def _row(line: str) -> dict:
    found = LINE.fullmatch(line)
    count, size, rest = found["count"] or "", _size(found), found["rest"].strip()
    what, _semicolon, note = (part.strip() for part in rest.partition(";"))
    kind, _comma, use = (part.strip() for part in what.partition(","))
    if not (count or size) and kind.lower() not in KNOWN:
        kind, use = "", what
        if not all(part.strip().lower() in USES for part in use.split(",")):
            use, note = "", rest
    return {"count": count, "size": size, "type": kind, "use": use, "note": note}


def _size(found: re.Match) -> str:
    if not found["number"]:
        return ""
    return f"{found['number']} {found['unit'].upper().replace('I', 'i')}"


def compose(rows: list[dict]) -> str:
    return "\n".join(line for line in map(_line, rows) if line)


def _line(row: dict) -> str:
    count = clean_text(row.get("count"), 10, "The number of drives")
    size = clean_text(row.get("size"), 20, "The size of a drive")
    kind = clean_text(row.get("type"), 60, "The type of a drive").translate(MARKS)
    use = clean_text(row.get("use"), 200, "What a drive is used for").replace(";", " ")
    note = clean_text(row.get("note"), 200, "The notes on a drive")
    if count and not re.fullmatch(r"\d{1,3}", count):
        refuse(f"{count} is not a number of drives.")
    if size:
        found = re.fullmatch(SIZE, size, re.I)
        if found is None:
            refuse(f"Write the size of a drive with its unit, such as 1 TB. This one says {size}.")
        size = _size(found)
    if not (size or kind or use or note):
        return ""
    several = f"{int(count)} ×" if count and int(count) > 1 else ""
    what = " ".join(part for part in (several, size, kind) if part)
    listed = ", ".join(part for part in (what, use) if part)
    return "; ".join(part for part in (listed, note) if part)
