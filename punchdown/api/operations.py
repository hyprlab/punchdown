"""Everything the API can do, each thing once: its name for an assistant
(mcp.py), its address for a script (rest.py), what it takes and what does it.
A new one is an entry in OPERATIONS and nothing else."""

from collections.abc import Callable
from dataclasses import dataclass

from ..catalog import FAMILIES
from ..validation import refuse
from . import answers, library
from .arguments import list_of, number, row_of, schema, text, yes_no
from .tokens import ApiToken

VERSION = "/api/v1"


@dataclass(frozen=True)
class Operation:
    name: str
    title: str
    address: str  # "PATCH /assets/{id}": the REST way to it
    does: Callable[[dict], dict]
    description: str
    takes: dict
    required: tuple[str, ...] = ()
    writes: bool = False
    # It takes something away, though all of it can be brought back but a tag.
    destructive: bool = False

    @property
    def method(self) -> str:
        return self.address.partition(" ")[0]

    @property
    def path(self) -> str:
        return VERSION + self.address.partition(" ")[2]

    @property
    def schema(self) -> dict:
        return schema(self.takes, self.required)

    def refuse_unless(self, token: ApiToken) -> None:
        if self.writes and not token.may_write:
            reason = "This token only reads" if token.user.may_edit else "This account only reads the library"
            refuse(f"{reason}, so it can't do this.", 403)


# ———— What each takes ————

ID = {"id": number("Its id")}
PAGES = {
    "page": number("Which page, from 1", minimum=1, maximum=100_000),
    "limit": number(f"How many on a page, {answers.PAGE} unless given", minimum=1, maximum=200),
}
KIND = text("What kind of thing it is, from list_kinds, such as server or vm")
VERSION_SEEN = {"version": number("The version you read. If it has changed since, nothing is saved")}
PINNED = {"pinned": yes_no("Kept at the top of lists")}
TAGS = "Lower case, words joined with dashes; a slash nests one: network/vlan."
ASSET = {
    "name": text("What it is called"),
    "kind": KIND,
    "details": {
        "type": "object",
        "description": 'Its fields, from describe_kind, such as {"cpu": "Intel N100", "ram": "16"}',
    },
    "interfaces": row_of("Its network interfaces, in place of those it has", "name", "ip", "mac"),
    "extras": row_of("Fields of your own, in place of those it has", "label", "value"),
    "runs_on": number("The id of the hardware or software it runs on. 0 for none"),
    "notes": text("Notes in Markdown"),
    **PINNED,
}
DOCUMENT = {
    "title": text("Its title"),
    "body": text("The whole text, in Markdown. [[Name]] links to a record, #word tags the document"),
    "asset_ids": list_of("integer", "Ids of the hardware and software it is about"),
    **PINNED,
}
SEARCH = (
    "Search everything: documents, hardware and software. Words match anywhere; quote a phrase; - leaves out. "
    "Narrow with tag:backup, kind:server, type:document (or hardware, software), on:pve1 (what is about it or "
    "runs on it), title:restore, edited:7d, is:pinned, is:untagged and is:loose."
)
CHANGES = "Only what you send changes, but a text or a list is replaced whole: read it first."


def _tags(what: str) -> dict:
    return {"tags": list_of("string", f"{what} {TAGS}")}


OPERATIONS = {
    operation.name: operation
    for operation in (
        Operation(
            "whoami",
            "Who am I",
            "GET /me",
            answers.whoami,
            "Whose token this is and what the library holds.",
            {},
        ),
        Operation(
            "search",
            "Search",
            "GET /search",
            answers.find,
            SEARCH,
            {"query": text("What to find"), **PAGES},
            ("query",),
        ),
        Operation(
            "list_kinds",
            "List kinds",
            "GET /kinds",
            answers.list_kinds,
            "Every kind of hardware and software that can be documented.",
            {},
        ),
        Operation(
            "describe_kind",
            "Describe a kind",
            "GET /kinds/{kind}",
            answers.describe_kind,
            "The fields one kind has, for details in create_asset and update_asset.",
            {"kind": KIND},
            ("kind",),
        ),
        Operation(
            "list_assets",
            "List hardware and software",
            "GET /assets",
            answers.list_assets,
            "Hardware and software by name. get_asset has the rest of one.",
            {
                "family": text("Only one of the two", enum=list(FAMILIES)),
                "kind": KIND,
                "tag": text("Only with this tag, or one nested in it"),
                "runs_on": number("Only what runs on the one with this id"),
                **PAGES,
            },
        ),
        Operation(
            "get_asset",
            "Read hardware or software",
            "GET /assets/{id}",
            answers.read("asset"),
            "One piece of hardware or software with its details, addresses, notes, what runs on it and its "
            "documents. Usernames and passwords are never given, only what they are for.",
            ID,
            ("id",),
        ),
        Operation(
            "create_asset",
            "Add hardware or software",
            "POST /assets",
            library.create_asset,
            "Add hardware or software. It gets its kind's tag, a hostname from its name, and the next asset tag. "
            "Passwords can't be given here: a person adds them on its page.",
            {**ASSET, **_tags("Tags besides its kind's.")},
            ("name", "kind"),
            writes=True,
        ),
        Operation(
            "update_asset",
            "Change hardware or software",
            "PATCH /assets/{id}",
            library.update_asset,
            f'Change hardware or software. {CHANGES} In details, "" clears a field and the rest stay.',
            {**ID, **ASSET, **_tags("All its tags."), **VERSION_SEEN},
            ("id",),
            writes=True,
        ),
        Operation(
            "delete_asset",
            "Delete hardware or software",
            "DELETE /assets/{id}",
            answers.delete("asset"),
            "Put hardware or software in the trash, where it stays 30 days.",
            ID,
            ("id",),
            writes=True,
            destructive=True,
        ),
        Operation(
            "restore_asset",
            "Restore hardware or software",
            "POST /assets/{id}/restore",
            answers.bring_back("asset"),
            "Bring hardware or software back from the trash.",
            ID,
            ("id",),
            writes=True,
        ),
        Operation(
            "list_documents",
            "List documents",
            "GET /documents",
            answers.list_documents,
            "Documents by title. get_document has the text of one.",
            {
                "tag": text("Only with this tag, or one nested in it"),
                "asset_id": number("Only about the hardware or software with this id"),
                **PAGES,
            },
        ),
        Operation(
            "get_document",
            "Read a document",
            "GET /documents/{id}",
            answers.read("document"),
            "One document: its Markdown, tags, and the hardware and software it is about.",
            ID,
            ("id",),
        ),
        Operation(
            "create_document",
            "Write a document",
            "POST /documents",
            library.create_document,
            "Write a document in Markdown. Hardware and software its text links to is connected by itself.",
            {**DOCUMENT, **_tags("Tags besides those in the text.")},
            ("title",),
            writes=True,
        ),
        Operation(
            "update_document",
            "Change a document",
            "PATCH /documents/{id}",
            library.update_document,
            f"Change a document. {CHANGES} A new title is followed by the links to it.",
            {**ID, **DOCUMENT, **_tags("All its tags but those in the text."), **VERSION_SEEN},
            ("id",),
            writes=True,
        ),
        Operation(
            "delete_document",
            "Delete a document",
            "DELETE /documents/{id}",
            answers.delete("document"),
            "Put a document in the trash, where it stays 30 days.",
            ID,
            ("id",),
            writes=True,
            destructive=True,
        ),
        Operation(
            "restore_document",
            "Restore a document",
            "POST /documents/{id}/restore",
            answers.bring_back("document"),
            "Bring a document back from the trash.",
            ID,
            ("id",),
            writes=True,
        ),
        Operation(
            "list_tags",
            "List tags",
            "GET /tags",
            answers.list_tags,
            "Every tag, and how many records have it.",
            {},
        ),
        Operation(
            "rename_tag",
            "Rename a tag",
            "POST /tags/rename",
            lambda given: answers.change_tag(given["tag"], given["new"]),
            "Rename a tag and those nested in it, everywhere. The name of another tag joins the two for good.",
            {"tag": text("The tag"), "new": text(f"Its new name. {TAGS}")},
            ("tag", "new"),
            writes=True,
            destructive=True,
        ),
        Operation(
            "remove_tag",
            "Remove a tag",
            "POST /tags/remove",
            lambda given: answers.change_tag(given["tag"], ""),
            "Take a tag off everything. The records stay, but this can't be undone.",
            {"tag": text("The tag")},
            ("tag",),
            writes=True,
            destructive=True,
        ),
    )
}
