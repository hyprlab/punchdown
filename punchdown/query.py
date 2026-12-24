"""What a person types into search, read into what to look for.

    proxmox backup            both words, anywhere, as whole words or the start of one
    "zfs send"                the words together
    -draft                    without this word
    tag:backup  #backup       with the tag, or one nested in it
    type:document             documents, hardware or software
    kind:server               one kind of hardware or software
    on:pve1                   documents about pve1, and what runs on it
    title:restore             in the title
    is:pinned  is:untagged  is:loose
    edited:7d                 changed in the last 7 days (also w, m, y)

The text of the query is the whole state of a search: the filters beside the
results only add to it and take from it, so every search is a URL, and using
the filters shows how to type them.
"""

import re
from dataclasses import dataclass, field

OPERATORS = ("tag", "type", "kind", "on", "title", "is", "edited")
TOKEN = re.compile(r"""(-?)(?:({}):)?("[^"]*"?|\S+)""".format("|".join(OPERATORS)), re.I)
AGE = re.compile(r"(\d{1,4})([dwmy])", re.I)
DAYS = {"d": 1, "w": 7, "m": 30, "y": 365}


@dataclass(frozen=True)
class Token:
    raw: str
    negated: bool
    operator: str  # "" for a word or a phrase
    value: str


@dataclass
class Query:
    raw: str = ""
    tokens: list[Token] = field(default_factory=list)

    @property
    def words(self) -> list[str]:
        return [t.value for t in self.tokens if not t.operator and not t.negated]

    @property
    def filters(self) -> list[Token]:
        """The tokens that narrow rather than search: shown as chips."""
        return [t for t in self.tokens if t.operator or t.negated]

    @property
    def empty(self) -> bool:
        return not self.tokens

    def __contains__(self, token: str) -> bool:
        return any(t.raw.lower() == token.lower() for t in self.tokens)

    def adding(self, token: str) -> str:
        """The query's text with a filter added; one of the same type: or
        kind: is replaced, since a record has only one."""
        name = token.partition(":")[0]
        kept = [t.raw for t in self.tokens if not (name in ("type", "kind") and t.operator == name)]
        return " ".join([*kept, token])

    def without(self, token: str) -> str:
        return " ".join(t.raw for t in self.tokens if t.raw.lower() != token.lower())


def quoted(operator: str, value: str) -> str:
    """A filter as it is typed: tag:backup, on:"Living room TV"."""
    return f'{operator}:"{value}"' if re.search(r"\s", value) else f"{operator}:{value}"


def parse(raw: str) -> Query:
    query = Query(raw=" ".join(raw.split()))
    for match in TOKEN.finditer(raw):
        minus, operator, value = match.group(1), (match.group(2) or "").lower(), match.group(3)
        value = value.strip('"').strip()
        if not operator and value.startswith("#") and len(value) > 1:
            operator, value = "tag", value[1:]
        # Punctuation on its own says nothing to look for.
        if re.search(r"\w", value):
            query.tokens.append(Token(match.group(0).strip(), bool(minus), operator, value))
    return query


def days(value: str) -> int | None:
    match = AGE.fullmatch(value)
    return int(match.group(1)) * DAYS[match.group(2).lower()] if match else None
