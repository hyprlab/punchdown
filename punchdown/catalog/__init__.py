"""What can be documented, and what to ask about each.

A Kind is one sort of hardware or software (a server, a VLAN) with the fields
worth filling in for it. The form, the page, the search text and the setup
guide all follow this catalog, so a new kind or field is one entry in
hardware.py or software.py and nothing else. Values are stored as JSON under
the field's key: a field dropped from the catalog keeps its data, and one that
changes kind is carried over (asset_form.py).
"""

from .base import HARDWARE, SOFTWARE, Field, Kind
from .hardware import KINDS as HARDWARE_KINDS
from .software import KINDS as SOFTWARE_KINDS

KINDS: dict[str, Kind] = {kind.key: kind for kind in HARDWARE_KINDS + SOFTWARE_KINDS}
FAMILIES = {HARDWARE: "Hardware", SOFTWARE: "Software"}

__all__ = ["FAMILIES", "HARDWARE", "KINDS", "SOFTWARE", "Field", "Kind", "find_kind", "of_family"]


def of_family(family: str) -> list[Kind]:
    return [kind for kind in KINDS.values() if kind.family == family]


def find_kind(word: str) -> Kind | None:
    """The kind a person means by a word: its key, its name or its plural,
    with dashes, underscores or nothing for the spaces."""
    wanted = _plain(word)
    for kind in KINDS.values():
        if wanted in (_plain(kind.key), _plain(kind.label), _plain(kind.plural)):
            return kind
    return None


def _plain(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())
