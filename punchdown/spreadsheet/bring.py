"""Adding a sheet's records, or bringing those here up to date.

It runs inside one transaction the caller commits or rolls back, which is how
an import is tried before it is made: the same code, undone.
"""

import secrets
from collections import Counter
from dataclasses import dataclass, field

from .. import asset_form, documents, numbering, saving, tagging
from ..catalog import KINDS, SOFTWARE
from ..library import MODELS, Asset, Document
from ..models import db
from ..validation import refuse
from .matching import DOCUMENT, Plan, ready, settle
from .reading import Sheet
from .rows import LEFT_OUT, Draft, Reader, with_defaults
from .update import fill, state

ASKED = 100  # words of one column to ask about


@dataclass
class Report:
    """What an import did, or would do."""

    batch: str = ""
    made: Counter = field(default_factory=Counter)
    changed: int = 0
    already: int = 0
    matches: int = 0  # rows of something here already, whatever is done with them
    rows: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    asks: list[dict] = field(default_factory=list)

    @property
    def added(self) -> int:
        """Records: the sign-ins on them are counted apart."""
        return sum(self.made.values()) - self.made["Sign-ins"]


def bring(sheet: Sheet, plan: Plan) -> Report:
    settle(sheet, plan)
    ready(plan)
    return _Import(sheet, plan).run()


def undo(batch: str) -> int:
    """Move what an import added to the trash."""
    origin = f"csv:{batch}"
    records = [record for model in MODELS.values() for record in model.live().filter_by(origin=origin)]
    if not records:
        refuse("There is nothing left of this import to undo.", 404)
    saving.trash(*records)
    return len(records)


class _Import:
    def __init__(self, sheet: Sheet, plan: Plan):
        self.sheet, self.plan = sheet, plan
        self.read, self.report = Reader(sheet, plan), Report(batch=secrets.token_hex(8))
        self.here = {_key(record): record for record in self._library()}
        self.taken: list[tuple[Draft, Asset | Document, dict | None]] = []

    def _library(self) -> list:
        model = Document if self.plan.kind == DOCUMENT else Asset
        # The oldest last, so it is the one a name finds.
        return model.live().order_by(model.id.desc()).all()

    def run(self) -> Report:
        with db.session.no_autoflush:
            for number, cells in self.sheet.rows:
                draft = self.read.draft(number, cells)
                if isinstance(draft, str):
                    self._note(number, "", f"Left out: {draft}")
                else:
                    self._take(draft)
            db.session.flush()
            self.named = self._names()
            for draft, record, _before in self.taken:
                self._relate(draft, record)
        new = [record for _draft, record, before in self.taken if before is None and record.type == "asset"]
        numbering.assign(*new)
        self._tag()
        self._finish()
        return self.report

    # ———— One row ————

    def _take(self, draft: Draft) -> None:
        known = self.here.get((draft.kind.key if draft.kind else DOCUMENT, draft.name.lower()))
        self.report.matches += known is not None
        if known is None or self.plan.same == "add":
            record, before = self._made(draft), None
        elif self.plan.same == "skip":
            self.report.already += 1
            return self._row(draft, known, "same")
        else:
            record, before = known, state(known)
            fill(draft, record, over=self.plan.same == "over")
        self.taken.append((draft, record, before))

    def _made(self, draft: Draft) -> Asset | Document:
        if draft.kind is None:
            record = Document(title="", body="", version=1)
            documents.apply(record, {"title": draft.name, "body": draft.text})
        else:
            record = Asset(kind="", name="", version=1)
            asset_form.apply(record, with_defaults(draft))
        record.origin = f"csv:{self.report.batch}"
        db.session.add(record)
        self.report.made[draft.kind.plural if draft.kind else "Documents"] += 1
        self.report.made["Sign-ins"] += len(draft.logins)
        return record

    # ———— What joins them ————

    def _names(self) -> dict[str, Asset]:
        """Hardware and software by name and by hostname. Of two with one
        name, what others run on: hardware, before a program."""
        found: dict[str, Asset] = {}
        assets = Asset.live().order_by(Asset.id).all()
        for asset in sorted(assets, key=lambda a: a.spec.family == SOFTWARE):
            for name in (asset.name, asset.details.get("hostname", "")):
                found.setdefault(name.lower(), asset)
        return found

    def _relate(self, draft: Draft, record) -> None:
        for name in draft.related:
            other = self.named.get(name.lower())
            if other is None:
                self._unrelated(draft, record, name, f"Nothing here is called {name}")
            elif record.type == "document":
                if other not in record.assets:
                    record.assets.append(other)
            elif not draft.kind.hosted or _runs_on(other, record):
                self._unrelated(draft, record, name, f"It can't run on {name}")
            elif record.host is None or self.plan.same == "over":
                record.host = other

    def _unrelated(self, draft: Draft, record, name: str, why: str) -> None:
        if record.type == "document":
            draft.problems.append(f"{why}, so it isn't connected")
            return
        column = self.read.name_of("host")
        if all(row["label"] != column for row in record.extras):
            record.extras = [*record.extras, {"label": column[:60], "value": name[:500]}]
        draft.problems.append(f"{why}, so that is kept in a field called {column}")

    def _tag(self) -> None:
        names = {}
        for draft, record, before in self.taken:
            given = draft.tags
            if draft.kind and before is None:
                given = with_defaults(draft)["tags"]
            elif before is not None:  # of a document, those that aren't in its text
                kept = tagging.given_tags(record) if draft.kind is None else before["tags"]
                given = [*given, *kept]
            names[record] = sorted(set(given))[: tagging.MAX_TAGS]
        db.session.flush()
        tags = tagging.ensure({name for wanted in names.values() for name in wanted})
        for record, wanted in names.items():
            if record.type == "document":
                tagging.tag_document(record, wanted)
            else:
                record.tags = [tags[name] for name in wanted]

    # ———— What to say ————

    def _finish(self) -> None:
        touched = []
        for draft, record, before in self.taken:
            if before is not None and before == state(record):
                self.report.already += 1
                self._row(draft, record, "same")
                continue
            if before is not None:
                record.version += 1
                self.report.changed += 1
            touched.append(record)
            self._row(draft, record, "new" if before is None else "changed")
            for problem in draft.problems:
                self._note(draft.number, draft.name, problem)
        saving.settle(*touched)
        self._repeated()
        self.report.rows.sort(key=lambda row: row["row"])
        self.report.asks = [self._ask(at, counts) for at, counts in sorted(self.read.unknown.items())]

    def _row(self, draft: Draft, record, outcome: str) -> None:
        said = [record.address, record.make] if record.type == "asset" else []
        self.report.rows.append(
            {
                "row": draft.number,
                "name": draft.name,
                "kind": draft.kind.label if draft.kind else "Document",
                "says": " · ".join(filter(None, said)),
                "state": outcome,
            }
        )

    def _note(self, number: int, name: str, text: str) -> None:
        self.report.notes.append({"row": number, "name": name, "text": text})

    def _repeated(self) -> None:
        counts = Counter(_key(record) for _draft, record, before in self.taken if before is None)
        for (_kind, name), count in counts.items():
            if count > 1:
                first = next(draft for draft, record, _ in self.taken if record.title.lower() == name)
                self._note(
                    first.number, first.name, f"Is in the file {count} times, so it is added {count} times"
                )

    def _ask(self, at: int, counts: Counter) -> dict:
        """A column's words that no list knows, for the person to say what
        they mean. They come with what is done when nobody does."""
        each, answers = self.read.lists.get(at), self.plan.answers.get(at, {})
        if each:
            options = [{"value": "", "label": "Keep as it is written"}]
            options += [{"value": option, "label": option} for option in each.options]
            usual = ""
        else:
            options = [{"value": kind.key, "label": kind.label} for kind in KINDS.values()]
            options.append({"value": LEFT_OUT, "label": "Leave these rows out"})
            usual = self.plan.kind or "other_hardware"
        return {
            "column": at,
            "name": self.sheet.names[at],
            "field": each.label if each else "Kind",
            "options": options,
            "values": [
                {"text": text, "count": count, "answer": answers.get(text, usual)}
                for text, count in counts.most_common(ASKED)
            ],
        }


def _key(record) -> tuple[str, str]:
    return (record.kind if record.type == "asset" else DOCUMENT, record.title.lower())


def _runs_on(asset: Asset | None, wanted: Asset) -> bool:
    """Whether an asset is the wanted one or runs on it, however far down."""
    seen = set()
    while asset is not None and id(asset) not in seen:
        if asset is wanted:
            return True
        seen.add(id(asset))
        asset = asset.host
    return False
