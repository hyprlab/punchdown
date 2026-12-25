"""What each column can be, and which of it is likeliest, by its name and by
what is in it. The person looks the guesses over and changes what is wrong."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from ..catalog import FAMILIES, KINDS, Field, Kind, of_family
from ..validation import refuse
from . import values
from .names import by_name, plain
from .reading import Sheet

DOCUMENT = "document"
OWN, SKIP = "extra", "skip"
SAME = ("skip", "fill", "over", "add")
SAMPLES = 3

# What a column can be beside the fields of the kinds in the file.
RECORD = [("name", "Name"), ("kind", "Kind"), ("host", "Runs on"), ("tags", "Tags"), ("notes", "Notes")]
ADDRESSES = [("ip", "IP address"), ("mac", "MAC address"), ("port", "Interface")]
LOGINS = [("username", "Username"), ("password", "Password"), ("login", "What the sign-in is for")]
PAGE = [("name", "Title"), ("notes", "Text"), ("tags", "Tags"), ("about", "Connected to")]
# Any number of columns can be one of these. Of the others, a guess is only made once.
MANY = {"ip", "mac", "port", "username", "password", "login", "tags", "notes", "about", OWN, SKIP}


@dataclass
class Plan:
    """What the person chose: what the rows are, what each column is, and
    what the values mean that no field knew."""

    kind: str = ""  # of every row, or of those that don't say
    columns: list[str] = field(default_factory=list)
    answers: dict[int, dict[str, str]] = field(default_factory=dict)  # by column
    dates: str = "mdy"
    same: str = "skip"  # what to do with a record that is here already

    @classmethod
    def of(cls, sent) -> "Plan":
        """The plan the browser sent, whatever it really sent."""
        sent = sent if isinstance(sent, dict) else {}
        columns, answers = sent.get("columns"), sent.get("answers")
        kind = str(sent.get("kind") or "")
        return cls(
            kind=kind if kind in KINDS or kind == DOCUMENT else "",
            columns=[str(each or "") for each in columns] if isinstance(columns, list) else [],
            answers={
                int(at): {str(said): str(means) for said, means in given.items()}
                for at, given in (answers if isinstance(answers, dict) else {}).items()
                if str(at).isdigit() and isinstance(given, dict)
            },
            dates="dmy" if sent.get("dates") == "dmy" else "mdy",
            same=sent["same"] if sent.get("same") in SAME else "skip",
        )

    def at(self, target: str) -> list[int]:
        """The columns that are this, in the file's order."""
        return [at for at, found in enumerate(self.columns) if found == target]


def kinds_in(sheet: Sheet, plan: Plan) -> list[Kind]:
    """The kinds the rows are, as far as is known: any, when nothing is."""
    found = {plan.kind: KINDS[plan.kind]} if plan.kind in KINDS else {}
    for at in plan.at("kind"):
        answers = plan.answers.get(at, {})
        for text in set(sheet.column(at)):
            kind = KINDS.get(answers.get(text, "")) or values.kind_of(text)
            if kind:
                found[kind.key] = kind
    return [kind for kind in KINDS.values() if kind.key in found] or list(KINDS.values())


def fields_of(kinds: list[Kind]) -> dict[str, Field]:
    """Every field these kinds have between them."""
    found: dict[str, Field] = {}
    for kind in kinds:
        for each in kind.fields:
            found.setdefault(each.key, each)
    return found


def groups(plan: Plan, kinds: list[Kind]) -> list[tuple[str, list[tuple[str, str]]]]:
    """What a column can be, under headings."""
    if plan.kind == DOCUMENT:
        return [("Document", PAGE)]
    found = [
        ("Record", [row for row in RECORD if row[0] != "host" or any(kind.hosted for kind in kinds)]),
        ("Addresses", ADDRESSES if any(kind.network for kind in kinds) else []),
        ("Sign-in", LOGINS if any(kind.logins for kind in kinds) else []),
    ]
    headed: dict[str, list[tuple[str, str]]] = {}
    for key, each in fields_of(kinds).items():
        label = f"{each.label} ({each.unit})" if each.unit else each.label
        headed.setdefault(each.group, []).append((f"f:{key}", label))
    return [(name, rows) for name, rows in found + list(headed.items()) if rows]


# ———— Guessing ————


def settle(sheet: Sheet, plan: Plan) -> list[Kind]:
    """Fill in what the plan leaves open. Returns the kinds it is about."""
    if len(plan.columns) != len(sheet.names):
        plan.columns = [""] * len(sheet.names)
    if plan.kind != DOCUMENT and "kind" not in plan.columns:
        kind_column(sheet, plan)
    kinds = kinds_in(sheet, plan)
    known = {key for _name, rows in groups(plan, kinds) for key, _label in rows} | {OWN, SKIP}
    plan.columns = [found if found in known else "" for found in plan.columns]
    _guess(sheet, plan, kinds, known)
    return kinds


def kind_column(sheet: Sheet, plan: Plan) -> None:
    """The column that says what each row is, if one does."""
    for at, name in enumerate(sheet.names):
        said = set(sheet.column(at))
        if plan.columns[at] or not said or "kind" not in by_name(name):
            continue
        if sum(values.kind_of(text) is not None for text in said) * 2 >= len(said):
            plan.columns[at] = "kind"
            return


def _guess(sheet: Sheet, plan: Plan, kinds: list[Kind], known: set[str]) -> None:
    fields, taken = fields_of(kinds), set(plan.columns)
    labels = {plain(each.label): f"f:{key}" for key, each in fields.items()}
    open_ = [at for at, found in enumerate(plan.columns) if not found]
    # First the columns named as the field is, then those that sound like it.
    for guesses in (
        lambda at: [labels.get(plain(sheet.names[at]), "")] if plain(sheet.names[at]) != "name" else ["name"],
        lambda at: [*by_name(sheet.names[at]), *_by_look(sheet.column(at))],
    ):
        for at in open_:
            if plan.columns[at]:
                continue
            for target in guesses(at):
                free = target in MANY or target not in taken
                if target in known and free and target != "kind" and _suits(target, sheet.column(at), fields):
                    plan.columns[at] = target
                    taken.add(target)
                    break
    for at in open_:
        plan.columns[at] = plan.columns[at] or (OWN if plan.kind != DOCUMENT and sheet.column(at) else SKIP)
    # Without a name, what it is called on the network is one.
    if "name" not in plan.columns and "f:hostname" in plan.columns:
        plan.columns[plan.columns.index("f:hostname")] = "name"


def _by_look(said: list[str]) -> list[str]:
    for target in ("mac", "ip"):
        if said and all(LOOKS[target](text) for text in said):
            return [target]
    return []


LOOKS: dict[str, Callable[[str], bool]] = {
    "ip": lambda text: all(map(values.is_ip, values.addresses(text))),
    "mac": lambda text: all(map(values.is_mac, values.several(text))),
}


def _suits(target: str, said: list[str], fields: dict[str, Field]) -> bool:
    """Whether at least half of a column could be this: "Type" is only the
    type when it holds types. One word of a list is enough, as the person is
    asked about the rest."""
    said = said[:200]
    if not said:
        return True
    if target in LOOKS:
        fits = sum(map(LOOKS[target], said))
    elif target.startswith("f:"):
        each = fields[target[2:]]
        fits = sum(bool(values.fit(each, text)[0]) for text in said)
        if each.type == "select":
            return fits > 0
    else:
        return True
    return fits * 2 >= len(said)


# ———— For the browser ————


def describe(sheet: Sheet, plan: Plan, file_name: str = "") -> dict:
    """The file's columns, each with its first values and what it likely is."""
    chosen = list(plan.columns)
    kinds = settle(sheet, plan)
    # A column that says it knows better than the name of the file.
    if not plan.kind and "kind" not in plan.columns and (said := _said_by(file_name)):
        plan.kind, plan.columns = said, chosen
        kinds = settle(sheet, plan)
    return {
        "headed": sheet.headed,
        "rows": len(sheet.rows),
        "kind": plan.kind,
        "kinds": _kinds(),
        "groups": [
            {"label": name, "options": [{"value": key, "label": label} for key, label in rows]}
            for name, rows in groups(plan, kinds)
        ],
        "columns": [
            {
                "name": name,
                "target": plan.columns[at],
                "empty": not sheet.column(at),
                # A password never goes into a page, not even this one.
                "secret": _secret(sheet, plan, at),
                "samples": [] if _secret(sheet, plan, at) else _samples(sheet.column(at)),
            }
            for at, name in enumerate(sheet.names)
        ],
        "dates": _dates(sheet),
    }


def _kinds() -> list[dict]:
    found = [
        {"label": label, "options": [{"value": kind.key, "label": kind.label} for kind in of_family(family)]}
        for family, label in FAMILIES.items()
    ]
    return [*found, {"label": "Documents", "options": [{"value": DOCUMENT, "label": "Document"}]}]


def _said_by(file_name: str) -> str:
    """servers.csv is a list of servers."""
    words = plain(file_name.rpartition(".")[0])
    if re.fullmatch(r"(.* )?(documents?|docs|pages|articles)", words):
        return DOCUMENT
    kind = values.kind_of(words) if words else None
    return kind.key if kind else ""


def _secret(sheet: Sheet, plan: Plan, at: int) -> bool:
    return plan.columns[at] == "password" or "password" in by_name(sheet.names[at])


def _samples(said: list[str]) -> list[str]:
    return [text[:80] for text in list(dict.fromkeys(said))[:SAMPLES]]


def _dates(sheet: Sheet) -> bool:
    """Whether to ask which of day and month comes first."""
    return values.date_order([text for at in range(len(sheet.names)) for text in sheet.column(at)]) == ""


def ready(plan: Plan) -> None:
    """Refuse a plan that names nothing, or doesn't say what the rows are."""
    if not any(target in plan.columns for target in ("name", "f:hostname", "f:model")):
        refuse("Choose which column has the name.")
    if not plan.kind and "kind" not in plan.columns:
        refuse("Choose what each row is.")
