"""Bringing a record that is here already up to date with a row."""

from .. import asset_form, vault
from ..library import Asset, Document
from .rows import Draft


def fill(draft: Draft, record: Asset | Document, over: bool) -> None:
    """Fill in what is empty, or write over what the file also has. What
    the file leaves empty is never emptied here."""
    text = draft.text if draft.text and (over or not record.body) else record.body
    if draft.kind is None:
        record.body = text
        return
    record.notes = text
    record.details = _merged(record.details, draft.details, over)
    record.extras = _with_own(record.extras, draft.extras, over)
    known = {row[part] for row in record.interfaces for part in ("ip", "mac") if row.get(part)}
    fresh = [
        row for row in draft.interfaces if (row["ip"] or row["mac"]) and not {row["ip"], row["mac"]} & known
    ]
    record.interfaces = [*record.interfaces, *fresh][: asset_form.MAX_ROWS]
    _sign_in(draft, record, over)


def _sign_in(draft: Draft, record: Asset, over: bool) -> None:
    kept = [{"id": c.id, "label": c.label, "username": vault.peek(c.username)} for c in record.credentials]
    saved = {credential.id: vault.peek(credential.password) for credential in record.credentials}
    for login in draft.logins:
        same = next((row for row in kept if row["username"] == login["username"]), None)
        if same is None:
            kept.append(login)
        elif login["password"] not in ("", saved.get(same.get("id"))) and (
            over or not saved.get(same.get("id"))
        ):
            same["password"] = login["password"]
    if draft.logins:
        record.credentials = asset_form.credentials(record, kept)


def _merged(kept: dict, given: dict, over: bool) -> dict:
    return kept | given if over else given | {name: value for name, value in kept.items() if value}


def _with_own(kept: list[dict], given: list[dict], over: bool) -> list[dict]:
    rows = [dict(row) for row in kept]
    for fresh in given:
        same = next((row for row in rows if row["label"].lower() == fresh["label"].lower()), None)
        if same is None:
            rows.append(fresh)
        elif over:
            same["value"] = fresh["value"]
    return rows[: asset_form.MAX_ROWS]


def state(record) -> dict:
    """What an import can change on a record, to tell whether it did."""
    found = {"tags": [tag.name for tag in record.tags], "body": record.body}
    if record.type == "document":
        return found | {"assets": {asset.id for asset in record.assets}}
    return found | {
        "details": dict(record.details),
        "extras": list(record.extras),
        "interfaces": list(record.interfaces),
        "host": record.host.id if record.host else None,
        "logins": [(vault.peek(c.username), c.password) for c in record.credentials],
    }
