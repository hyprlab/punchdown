"""Making this library's records out of Hyprvolt's.

It runs inside one transaction the caller commits or rolls back, which is how
an import is tried before it is made: the same code, undone. Each record keeps
its origin, so importing again adds what is new and leaves the rest alone.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from flask_login import current_user

from .. import files, index, links, numbering, tagging
from ..library import MODELS, Asset, Document
from ..models import db, utcnow
from .reader import Reader
from .sections import Sections, fence
from .shapes import AS_DOCUMENTS, LOCATIONS, SHAPES

WIKI = re.compile(r"\[\[([a-z0-9][a-z0-9-]*)(?:\|([^\]\n]+))?\]\]")
RECORD_URL = re.compile(r"\]\((?:https?://[^)/\s]+)?/e/(\d+)[^)\s]*\)")
FILE_URL = re.compile(r"/attachments/(\d+)(?:/[^)\s\"]*)?")
HOSTS = ("runs_on", "hosted_by")


@dataclass
class Report:
    """What an import made, or would make."""

    made: Counter = field(default_factory=Counter)
    already: int = 0
    # What was left behind, in words.
    left: list[str] = field(default_factory=list)
    uploads: list[tuple[str, bytes]] = field(default_factory=list)


def bring(archive, include_restricted: bool = False) -> Report:
    return _Import(archive, include_restricted).run()


def when(raw) -> datetime:
    """A time from either file: ISO in the export, SQLite's text in a backup."""
    try:
        return datetime.fromisoformat(str(raw))
    except ValueError:
        return utcnow()


class _Import:
    def __init__(self, archive, include_restricted: bool):
        self.archive, self.report = archive, Report()
        live = [row for row in archive.rows("entities") if not row["deleted_at"]]
        self.restricted = [row for row in live if row.get("access")]
        self.entities = {row["id"]: row for row in live if include_restricted or not row.get("access")}
        self.by_slug = {row["slug"]: row for row in self.entities.values()}
        self.made: dict[int, Asset | Document] = {}  # by Hyprvolt's id
        self.new: list[Asset | Document] = []
        self.read = Reader(archive, self.entities, self.report.made)
        self.details = self.read.details
        self.sections = Sections(archive, self.link)

    def run(self) -> Report:
        for entity in self.entities.values():
            self._make(entity)
        db.session.add_all(self.new)
        db.session.flush()
        for record in self.new:
            if record.type == "asset":
                numbering.assign(record)
        self._files()
        fresh = {record.origin for record in self.new}
        for entity_id, record in self.made.items():
            if record.origin in fresh:
                self._connect(self.entities[entity_id], record)
        self._tags(fresh)
        for record in self.new:
            links.record_links(record)
        index.put(*self.new)
        self._left_out()
        return self.report

    # ———— Each record on its own ————

    def _make(self, entity: dict) -> None:
        # The id alone would be another record's in another Hyprvolt.
        origin = f"hyprvolt:{entity['id']}@{when(entity['created_at']):%Y%m%d%H%M%S}"
        for model in MODELS.values():
            known = model.query.filter_by(origin=origin).first()
            if known is not None:
                self.made[entity["id"]] = known
                self.report.already += 1
                return
        record = self.read.asset(entity) if entity["type"] in SHAPES else self.read.document(entity)
        if record is None:
            return
        record.origin, record.version = origin, 1
        record.created_at, record.updated_at = when(entity["created_at"]), when(entity["updated_at"])
        record.updated_by_id = current_user.id
        self.made[entity["id"]] = record
        self.new.append(record)
        self.report.made[record.spec.plural if record.type == "asset" else "Documents"] += 1

    # ———— What joins them ————

    def link(self, entity_id: int | None) -> str:
        """How another record's text names this one: a link when it is here,
        its name when it isn't, nothing when it is gone."""
        record, entity = self.made.get(entity_id), self.entities.get(entity_id)
        if record is not None and record.id is not None:
            return links.insertion(record)
        return entity["name"] if entity else ""

    def _connect(self, entity: dict, record) -> None:
        said = set()
        for relation in self.sections.relations[entity["id"]]:
            other = self.made.get(relation["target_id"])
            if other is not None and self._join(relation["kind"], record, other):
                said.add(relation["kind"])
        parent = self.details["document_bodies"].get(entity["id"], {}).get("parent")
        parts = [
            f"Part of {self.link(parent)}." if parent and self.link(parent) else "",
            self._rewritten(record.body),
            self._compose(entity["id"]),
            self.sections.of(entity, said),
            self._attached(entity["id"], record.body),
        ]
        text = "\n\n".join(part for part in parts if part)
        if record.type == "asset":
            record.notes = text
        else:
            record.body = text

    @staticmethod
    def _join(kind: str, record, other) -> bool:
        """Make a relation a real connection here, where there is one for it."""
        if record.type != other.type:
            document, asset = (record, other) if record.type == "document" else (other, record)
            if asset not in document.assets:
                document.assets.append(asset)
            return True
        if kind in HOSTS and record.type == "asset" and record.spec.hosted and record.host is None:
            record.host = other
            return True
        if kind == "part_of" and record.type == "asset" and record.kind == "hypervisor":
            record.details = {**record.details, "cluster": other.name}
            return True
        return False

    def _compose(self, entity_id: int) -> str:
        text = self.details["virtual_details"].get(entity_id, {}).get("compose")
        return f"## Compose file\n\n{fence(text, 'yaml')}" if text else ""

    def _rewritten(self, text: str) -> str:
        """The text with Hyprvolt's links made this app's."""

        def wiki(match):
            entity = self.by_slug.get(match.group(1))
            to = self.link(entity["id"]) if entity else match.group(1)
            if not match.group(2):
                return to
            return to[:-2] + f"|{match.group(2)}]]" if to.startswith("[[") else match.group(2)

        def address(match):
            record = self.made.get(int(match.group(1)))
            return f"]({links.url_of(record)})" if record else match.group(0)

        def attached(match):
            return self.urls.get(int(match.group(1)), match.group(0))

        text = links.outside_code(text, lambda part: RECORD_URL.sub(address, WIKI.sub(wiki, part)))
        return FILE_URL.sub(attached, text)

    # ———— Files ————

    def _files(self) -> None:
        self.urls, self.listed, missing = {}, defaultdict(list), 0
        for row in self.archive.rows("attachments"):
            if row["deleted_at"] or row["entity_id"] not in self.made:
                continue
            data = self.archive.files.get(row["stored_as"])
            if data is None:
                missing += 1
            elif self.made[row["entity_id"]] in self.new:
                upload = files.describe(row["filename"], data)
                db.session.add(upload)
                self.report.uploads.append((upload.token, data))
                self.report.made["Files"] += 1
                self.urls[row["id"]] = files.url_of(upload)
                self.listed[row["entity_id"]].append((row["id"], files.markdown_for(upload)))
        if missing:
            why = (
                "are missing from the backup"
                if self.archive.is_backup
                else "are not in a JSON export: use a backup"
            )
            self.report.left.append(f"Attached files: {missing}. They {why}.")

    def _attached(self, entity_id: int, text: str) -> str:
        """Files listed under the text, but for those it already shows."""
        shown = {int(found) for found in FILE_URL.findall(text)}
        lines = [f"- {markdown}" for file_id, markdown in self.listed[entity_id] if file_id not in shown]
        return "## Files\n\n" + "\n".join(lines) if lines else ""

    # ———— Tags, and what to say ————

    def _tags(self, fresh: set[str]) -> None:
        names = {row["id"]: tagging.clean(row["name"]) for row in self.archive.rows("tags")}
        given = defaultdict(set)
        for row in self.archive.rows("entity_tags"):
            given[row["entity_id"]].add(names.get(row["tag_id"], ""))
        db.session.flush()
        for entity_id, record in self.made.items():
            if record.origin not in fresh:
                continue
            kind = self.entities[entity_id]["type"]
            wanted = sorted(
                (given[entity_id] | ({kind} if kind in AS_DOCUMENTS and kind != "document" else set())) - {""}
            )
            if record.type == "asset":
                tagging.tag_asset(record, wanted)
            else:
                tagging.tag_document(record, wanted)

    def _left_out(self) -> None:
        kinds = Counter(entity["type"] for entity in self.entities.values())
        details = self.details["network_details"]
        loose = [
            e
            for e in self.entities.values()
            if e["type"] == "ip_address"
            and not details.get(e["id"], {}).get("assigned")
            and details.get(e["id"], {}).get("subnet") not in self.made
        ]
        places = sum(kinds[name] for name in LOCATIONS)
        notes = [
            (len(self.restricted) if not any(r["id"] in self.entities for r in self.restricted) else 0,
             "Restricted records: {}. Here, everyone who signs in can read everything."),
            (places, "Locations: {}. Each is written on what is in it instead."),
            (len(loose), "IP addresses on no device and in no subnet: {}."),
            (len(self.archive.rows("backup_runs")), "Past backup runs: {}."),
        ]  # fmt: skip
        self.report.left += [what.format(count) for count, what in notes if count]
        if self.report.made["Sign-ins without their password"]:
            why = "give its secrets key to bring them" if self.archive.is_backup else "a JSON export has none"
            self.report.left.append(f"Passwords: {why}.")
