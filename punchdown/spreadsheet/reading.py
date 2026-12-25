"""A file, or pasted cells, as named columns and rows: any of the usual
separators and encodings, with or without a row of names at the top."""

import codecs
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass

from ..validation import refuse

MAX_MB = 10
MAX_ROWS = 2000
MAX_COLUMNS = 200
SEPARATORS = ",;\t|"
# Not a name for a column: an address, a number or a date.
DATA = re.compile(r"[\d.,:/\-\s]*\d[\d.,:/\-\s]*|https?://.*|([0-9a-f]{2}[:-]){5}[0-9a-f]{2}", re.I)
csv.field_size_limit(1_000_000)  # a document can be a cell


@dataclass
class Sheet:
    names: list[str]
    rows: list[tuple[int, list[str]]]  # the row's number in the file, its cells
    headed: bool  # the first row has the names

    def column(self, index: int) -> list[str]:
        """What a column says, without the empty cells."""
        return [cells[index] for _number, cells in self.rows if cells[index]]


def read(stream, headed: bool | None = None) -> Sheet:
    data = stream.read(MAX_MB * 1024**2 + 1)
    if len(data) > MAX_MB * 1024**2:
        refuse(f"A spreadsheet can be at most {MAX_MB} MB.", 413)
    text = _text(data)
    lines = [(number, row) for number, row in enumerate(_split(text), 1) if any(row)]
    if not lines:
        refuse("There is nothing in this file.")
    width = max(len(row) for _number, row in lines)
    if width > MAX_COLUMNS:
        refuse(f"A spreadsheet can have at most {MAX_COLUMNS} columns.")
    # A title above the table is a row of one cell over rows of several.
    while width > 1 and len(lines) > 2 and sum(map(bool, lines[0][1])) == 1 < _filled(lines[1][1]):
        lines.pop(0)
    lines = [(number, row + [""] * (width - len(row))) for number, row in lines]
    if headed is None:
        headed = not any(DATA.fullmatch(cell) for cell in lines[0][1] if cell)
    names = lines.pop(0)[1] if headed else [""] * width
    if not lines:
        refuse("This file has the names of its columns and no rows.")
    if len(lines) > MAX_ROWS:
        refuse(f"A spreadsheet can have at most {MAX_ROWS} rows. Split this one into several.")
    names = [" ".join(name.split()) or f"Column {at}" for at, name in enumerate(names, 1)]
    return Sheet(names, lines, headed)


def _filled(row: list[str]) -> int:
    return sum(map(bool, row))


def _text(data: bytes) -> str:
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        refuse("This is a workbook. Save it as CSV first, or copy its cells and paste them here.")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", "replace")
    if b"\x00" in data:
        refuse("This isn't a CSV file.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")  # what Excel writes on Windows


def _split(text: str) -> list[list[str]]:
    said = re.match(r"sep=(.)\r?\n", text)  # Excel's own way to say it
    if said:
        return [[], *_parse(text[said.end() :], said[1])]
    return max((_parse(text, separator) for separator in SEPARATORS), key=_evenness)


def _parse(text: str, separator: str) -> list[list[str]]:
    try:
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=separator)
        return [[_cell(cell) for cell in row] for row in rows]
    except csv.Error:
        refuse("This file can't be read as CSV.")


def _cell(raw: str) -> str:
    text = raw.replace("\xa0", " ").strip()
    kept = re.fullmatch(r'="(.*)"', text, re.S)  # how a leading zero is kept
    return kept[1] if kept else text


def _evenness(rows: list[list[str]]) -> tuple[int, int]:
    """The right separator gives the most rows of one width, over one cell."""
    widths = Counter(len(row) for row in rows if len(row) > 1)
    width, count = max(widths.items(), key=lambda item: (item[1], item[0]), default=(1, 0))
    return count, width
