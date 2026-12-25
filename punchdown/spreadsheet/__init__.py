"""Making records of a spreadsheet: a CSV file, or cells pasted from one.

    reading.py   the bytes, whatever wrote them, as named columns and rows
    matching.py  what each column can be, and the likeliest guess
    values.py    one cell as its field takes it: 65536 MB is 64 GB
    rows.py      one row as a record's values, and what didn't fit
    update.py    bringing a record that is here up to date
    bring.py     adding the records, what joins them, and what to say

Nothing in a file is dropped without a word: what doesn't fit its field is
kept as a field of the record's own, and said.
"""

from .bring import bring, undo
from .matching import Plan, describe
from .reading import Sheet, read

__all__ = ["Plan", "Sheet", "bring", "describe", "read", "undo"]
