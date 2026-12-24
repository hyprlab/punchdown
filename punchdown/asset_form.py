"""Reading the hardware and software form: cleaning what it sends into what
is stored. The fields come from the catalog, so a kind's form, its page and
this follow the one description."""

import re

from . import artwork, drives, files, hostname, maps, vault
from .catalog import KINDS, Field, Kind
from .library import Asset, Credential
from .validation import clean_text, refuse

MAX_ROWS = 64
MAX_NOTES = 200_000
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
WEB = re.compile(r"https?://\S+", re.I)


def rows(raw) -> list[dict]:
    """A list of objects from the request, whatever it really sent."""
    found = [row for row in raw if isinstance(row, dict)] if isinstance(raw, list) else []
    if len(found) > MAX_ROWS:
        refuse(f"There can be at most {MAX_ROWS} rows.")
    return found


def apply(asset: Asset, data: dict) -> None:
    """Put the form's values on an asset, new or existing."""
    kind = KINDS.get(str(data.get("kind") or asset.kind))
    if kind is None:
        refuse("Choose what kind of thing this is.")
    asset.kind = kind.key
    asset.name = clean_text(data.get("name"), 200, "The name")
    if not asset.name:
        refuse("Give it a name.")
    asset.notes = str(data.get("notes") or "").replace("\r\n", "\n").rstrip()[:MAX_NOTES]
    asset.details = details(kind, data.get("details"))
    asset.extras = extras(data.get("extras"))
    # A kind without one of these doesn't send it: what an import or another
    # kind left there stays.
    if "interfaces" in data:
        asset.interfaces = interfaces(data["interfaces"])
    if "icon" in data:
        asset.artwork_id = artwork.chosen(data["icon"])
    if "photo" in data:
        asset.photo_id = files.photo_id(data["photo"])
    if "host_id" in data:
        asset.host_id = host_id(asset, data["host_id"])
    if "credentials" in data:
        asset.credentials = credentials(asset, data["credentials"])


# ———— The catalog's fields ————


def details(kind: Kind, raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    values = {field.key: value(field, raw.get(field.key)) for field in kind.fields}
    return {name: found for name, found in values.items() if found != ""}


def value(field: Field, raw) -> str:
    if field.type in ROWS and isinstance(raw, list):
        raw = ROWS[field.type](rows(raw))
    if field.multiline:
        return "\n".join(line.rstrip() for line in str(raw or "").splitlines()).strip()[:4000]
    if field.type == "choices":  # what an older version kept on lines of its own
        return clean_text(", ".join(str(raw or "").splitlines()), 2000, field.label)
    text = clean_text(raw, 500, field.label)
    if field.type == "hostname":
        return hostname.clean(text)
    problem = PROBLEMS.get(field.type, lambda _field, _text: "")(field, text) if text else ""
    if problem:
        refuse(f"{field.label}: {problem}")
    return text


# Fields the form sends as rows, and what makes text of them.
ROWS = {"drives": drives.compose, "map": maps.compose}
PROBLEMS = {
    "date": lambda _field, text: "" if DATE.fullmatch(text) else "enter a date.",
    "url": lambda _field, text: "" if WEB.fullmatch(text) else "start the address with http:// or https://.",
    "number": lambda _field, text: "" if re.fullmatch(r"\d+(\.\d+)?", text) else "enter a number.",
    "select": lambda field, text: "" if text in field.options else "choose one from the list.",
}


# ———— Rows ————


def interfaces(raw) -> list[dict]:
    """Name, IP address and MAC address. The address is kept as typed
    (10.0.1.5/24, DHCP); a MAC is written one way, so search finds it."""
    cleaned = [
        {
            "name": clean_text(row.get("name"), 200, "The interface"),
            "ip": clean_text(row.get("ip"), 80, "The IP address"),
            "mac": mac(clean_text(row.get("mac"), 40, "The MAC address")),
        }
        for row in rows(raw)
    ]
    return [row for row in cleaned if row["ip"] or row["mac"] or row["name"]]


def mac(text: str) -> str:
    digits = re.sub(r"[:.\-\s]", "", text).lower()
    if not text:
        return ""
    if not re.fullmatch(r"[0-9a-f]{12}", digits):
        refuse(f"{text} is not a MAC address: it has 12 digits from 0 to f.")
    return ":".join(digits[i : i + 2] for i in range(0, 12, 2))


def extras(raw) -> list[dict]:
    cleaned = [
        {
            "label": clean_text(row.get("label"), 60, "The field's name"),
            "value": clean_text(row.get("value"), 500, "The value"),
        }
        for row in rows(raw)
    ]
    if any(row["value"] and not row["label"] for row in cleaned):
        refuse("Name each field of your own.")
    return [row for row in cleaned if row["value"]]


def host_id(asset: Asset, raw) -> int | None:
    """What it runs on: any other asset that doesn't itself run on this one."""
    if raw is None and asset.host is not None and asset.host.deleted_at is not None:
        return asset.host_id  # in the trash, so not in the form: it may be restored
    host = Asset.live().filter_by(id=raw).first() if isinstance(raw, int) else None
    above, seen = host, set()
    while above is not None and above.id not in seen:
        if above is asset or (asset.id and above.id == asset.id):
            refuse(f"{host.name} already runs on {asset.name}.")
        seen.add(above.id)
        above = above.host
    return host.id if host else None


def credentials(asset: Asset, raw) -> list[Credential]:
    """The sign-ins the form sent. One that existed keeps its password when
    the form leaves it empty: a saved password is never sent to the form."""
    existing = {credential.id: credential for credential in asset.credentials}
    kept = []
    for row in rows(raw):
        password = str(row.get("password") or "")
        username = clean_text(row.get("username"), 200, "The username")
        label = clean_text(row.get("label"), 80, "The sign-in's name")
        credential = existing.get(row.get("id"))
        if credential is None:
            if not (password or username):
                continue
            credential = Credential()
        credential.label, credential.username = label, vault.encrypt(username)
        if password:
            if len(password) > 4000:
                refuse("A password can be at most 4000 characters.")
            credential.password = vault.encrypt(password)
        kept.append(credential)
    return kept


# ———— Changing kind ————


def carried(asset: Asset, kind: Kind) -> tuple[dict, list[dict]]:
    """An asset's values for the form of another kind: those it also has, and
    the rest as fields of the person's own, so changing kind loses nothing."""
    wanted = {field.key: field for field in kind.fields}
    labels = {field.key: field.label for field in asset.spec.fields}
    kept, extra = {}, list(asset.extras)
    for name, found in asset.details.items():
        field = wanted.get(name)
        if field is not None and (field.type != "select" or found in field.options):
            kept[name] = found
        else:
            extra.append({"label": labels.get(name, name), "value": " / ".join(found.splitlines())})
    return kept, extra
