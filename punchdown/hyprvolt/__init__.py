"""Bringing a library over from Hyprvolt, from its JSON export (Settings >
Admin there) or one of its backups, which also has the attached files and the
passwords.

    archive.py   either file, read into the same tables
    shapes.py    which kind each Hyprvolt type becomes, and its fields
    reader.py    one record of theirs as one of ours
    sections.py  what has no field here, written into a record's notes
    bring.py     joining the records, their files and tags, and what to say

Hyprvolt keeps more kinds of record than this app does. An IP address goes on
what it is assigned to; a location becomes a line on what is in it; vendors,
people, contracts and maintenance become documents. What is left out is said.
"""

from .archive import read
from .bring import Report, bring

__all__ = ["Report", "bring", "read"]
