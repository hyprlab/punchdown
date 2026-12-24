"""Hostnames, written the one way the network takes them: lower-case letters,
digits and hyphens. hostname.js does the same while one is typed."""

import re
import unicodedata

LONGEST = 63  # of each part between the dots


def of(name: str) -> str:
    """What something called this is likely called on the network:
    "Zoë's NAS #2" is zoes-nas-2."""
    letters = unicodedata.normalize("NFKD", name)
    kept = "".join(ch for ch in letters if not unicodedata.combining(ch) and ch not in "'\u2019")
    return re.sub(r"[^a-z0-9]+", "-", kept.lower())[:LONGEST].strip("-")


def clean(typed: str) -> str:
    """A hostname as typed, with its domain if it has one."""
    return ".".join(part for part in map(of, typed.split(".")) if part)
