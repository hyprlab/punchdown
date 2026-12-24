"""Port maps, outlet maps and reserved addresses as rows in the form and as
text in the record: "1: router" is a port and what is on it. A line that isn't
in this shape is all in the second part."""

import re

from .validation import clean_text

LINE = re.compile(r"(?P<at>\S+):\s+(?P<to>.+)")


def parse(text: str) -> list[dict]:
    return [_row(line.strip()) for line in (text or "").splitlines() if line.strip()]


def _row(line: str) -> dict:
    found = LINE.fullmatch(line)
    return found.groupdict() if found else {"at": "", "to": line}


def compose(rows: list[dict]) -> str:
    """The rows as text. A port with nothing on it is left out: the form
    numbers the ports itself."""
    lines = []
    for row in rows:
        at = re.sub(r"\s+", "", clean_text(row.get("at"), 80, "A row's number")).rstrip(":")
        to = clean_text(row.get("to"), 200, "What is on a port")
        if to:
            lines.append(f"{at}: {to}" if at else to)
    return "\n".join(lines)
