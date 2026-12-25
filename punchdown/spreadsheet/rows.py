"""One row as a record's values. What doesn't fit its field becomes a field of
the record's own, named as the column is, so nothing in the file is lost."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .. import asset_form, hostname, tagging
from ..catalog import KINDS, Field, Kind
from . import values
from .matching import DOCUMENT, OWN, Plan
from .names import unit_of
from .reading import Sheet

LEFT_OUT = "-"  # the answer for rows of a kind that isn't wanted
LONGEST = 500  # a field of one's own; what is longer goes into the notes
JOINED = {"choices": ", ", "text": " ", "lines": "\n", "drives": "\n", "map": "\n"}


@dataclass
class Draft:
    """A record to be, and what to say about it."""

    number: int
    name: str
    kind: Kind | None = None  # a document has none
    details: dict[str, str] = field(default_factory=dict)
    extras: list[dict] = field(default_factory=list)
    interfaces: list[dict] = field(default_factory=list)
    logins: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)  # names: what it runs on, or is about
    problems: list[str] = field(default_factory=list)

    def own(self, label: str, value: str) -> None:
        """Keep something no field takes."""
        if self.kind and len(value) <= LONGEST and len(self.extras) < asset_form.MAX_ROWS:
            self.extras.append({"label": label[:60], "value": value})
        else:
            self.notes.append(f"**{label}:** {value}")

    @property
    def text(self) -> str:
        return "\n\n".join(self.notes)


class Reader:
    """Reads rows by a plan, and collects what it has to ask about them."""

    def __init__(self, sheet: Sheet, plan: Plan):
        self.sheet, self.plan = sheet, plan
        self.dates = values.date_order([text for at in range(len(sheet.names)) for text in sheet.column(at)])
        self.dates = self.dates or plan.dates
        # The words no list knows, by column, with how often each comes up.
        self.unknown: dict[int, Counter] = defaultdict(Counter)
        self.lists: dict[int, Field] = {}

    def draft(self, number: int, cells: list[str]) -> Draft | str:
        """The row as a record, or why it isn't one."""
        kind = None if self.plan.kind == DOCUMENT else self._kind(cells)
        if kind == LEFT_OUT:
            return "left out, as you chose"
        draft = Draft(number, "", kind)
        named = self._read(draft, cells)
        draft.name = " ".join(named.split())[:200]
        if not draft.name:
            return "it has no name"
        return draft

    def _of(self, cells: list[str], target: str) -> list[tuple[str, str]]:
        """The cells of the columns that are this: column name and text."""
        return [(self.sheet.names[at], cells[at]) for at in self.plan.at(target) if cells[at]]

    def _kind(self, cells: list[str]) -> Kind | str:
        fallback = KINDS.get(self.plan.kind) or KINDS["other_hardware"]
        for at in self.plan.at("kind"):
            answer = self.plan.answers.get(at, {}).get(cells[at], "")
            found = KINDS.get(answer) or (cells[at] and values.kind_of(cells[at]))
            # One that was answered is asked again, for whoever goes back to it.
            if answer or not found and (cells[at] or not self.plan.kind):
                self.unknown[at][cells[at]] += 1
            if answer == LEFT_OUT or found:
                return found or LEFT_OUT
        return fallback

    # ———— A record's parts ————

    def _read(self, draft: Draft, cells: list[str]) -> str:
        """Fill in the draft. Returns its name."""
        name = " ".join(text for _column, text in self._of(cells, "name"))
        for _column, text in self._of(cells, "tags"):
            draft.tags += filter(
                None, (tagging.clean(part)[: tagging.MAX_TAG] for part in values.several(text))
            )
        notes = self._of(cells, "notes")
        draft.notes = [
            text if len(self.plan.at("notes")) == 1 else f"**{column}:** {text}" for column, text in notes
        ]
        related = "about" if draft.kind is None else "host"
        draft.related = [part for _column, text in self._of(cells, related) for part in values.several(text)]
        for column, text in self._of(cells, OWN):
            draft.own(column, text)
        if draft.kind is None:
            return name
        self._addresses(draft, cells)
        self._logins(draft, cells)
        self._details(draft, cells)
        found = draft.details
        return (
            name or found.get("hostname") or " ".join(filter(None, (found.get("maker"), found.get("model"))))
        )

    def _addresses(self, draft: Draft, cells: list[str]) -> None:
        """The first IP address belongs with the first MAC address, and so on.
        With several columns of them, a column's name is the interface's."""
        if not draft.kind.network:
            for column, text in [
                found for target in ("ip", "mac", "port") for found in self._of(cells, target)
            ]:
                draft.own(column, text)
            return
        several = len(self.plan.at("ip")) > 1
        ips = [
            (column if several else "", ip)
            for column, text in self._of(cells, "ip")
            for ip in values.addresses(text)
        ]
        macs = []
        for column, text in self._of(cells, "mac"):
            for part in values.several(text):
                if values.is_mac(part):
                    macs.append(part)
                else:
                    self._misfit(draft, column, part, "is not a MAC address")
        names = [part for _column, text in self._of(cells, "port") for part in values.several(text)]
        for at in range(min(max(len(ips), len(macs), len(names)), asset_form.MAX_ROWS)):
            label, ip = ips[at] if at < len(ips) else ("", "")
            row = {"name": (names[at] if at < len(names) else label)[:200], "ip": ip[:80]}
            draft.interfaces.append(row | {"mac": asset_form.mac(macs[at]) if at < len(macs) else ""})

    def _logins(self, draft: Draft, cells: list[str]) -> None:
        """A password is never kept as anything else, nor said."""
        targets = [self.plan.at(target) for target in ("username", "password", "login")]
        for turn in range(min(max(map(len, targets)), asset_form.MAX_ROWS)):
            username, password, label = (cells[ats[turn]] if turn < len(ats) else "" for ats in targets)
            if not (username or password):
                continue
            if not draft.kind.logins:
                draft.problems.append(f"{draft.kind.label} has no sign-ins, so its sign-in is left out")
            elif len(username) > 200 or len(password) > 4000:
                draft.problems.append("its sign-in is too long, so it is left out")
            else:
                if not label and len(targets[1]) > 1 and turn < len(targets[1]):
                    label = self.sheet.names[targets[1][turn]]
                draft.logins.append({"label": label[:80], "username": username, "password": password})

    def _details(self, draft: Draft, cells: list[str]) -> None:
        fields = {f"f:{each.key}": each for each in draft.kind.fields}
        for at, target in enumerate(self.plan.columns):
            if not target.startswith("f:") or not cells[at]:
                continue
            column, each = self.sheet.names[at], fields.get(target)
            if each is None:
                draft.own(column, cells[at])
                continue
            made, whole = self._fitted(at, each, cells[at])
            if made and each.key not in draft.details:
                draft.details[each.key] = made
            elif made and each.type in JOINED:
                joined = JOINED[each.type].join((draft.details[each.key], made))
                draft.details[each.key] = values.fit(each, joined)[0] or draft.details[each.key]
            elif not made:
                self._misfit(draft, column, cells[at], f"doesn't fit {each.label}")
                continue
            if not whole:
                draft.own(column, cells[at])

    def _fitted(self, at: int, each: Field, text: str) -> tuple[str, bool]:
        if each.type != "select":
            return values.fit(each, text, unit_of(self.sheet.names[at]), self.dates)
        found = values.option_of(each, text)
        if not found:
            self.unknown[at][text] += 1
            self.lists[at] = each
            found = self.plan.answers.get(at, {}).get(text, "")
        return (found if found in each.options else ""), True

    def _misfit(self, draft: Draft, column: str, text: str, why: str) -> None:
        draft.own(column, text)
        draft.problems.append(f"“{text[:60]}” {why}, so it is kept in a field called {column}")

    def name_of(self, target: str) -> str:
        """What the file calls the column that is this."""
        return next((self.sheet.names[at] for at in self.plan.at(target)), "")


def with_defaults(draft: Draft) -> dict:
    """The form of a new asset, with what the panel fills in by itself."""
    details = dict(draft.details)
    if any(each.type == "hostname" for each in draft.kind.fields):
        details.setdefault("hostname", hostname.of(draft.name))
    tags = [*draft.tags, *([draft.kind.tag] if draft.kind.tag else [])]
    return {
        "kind": draft.kind.key,
        "name": draft.name,
        "details": details,
        "extras": draft.extras,
        "interfaces": draft.interfaces,
        "credentials": draft.logins,
        "notes": draft.text,
        "tags": tags,
    }
