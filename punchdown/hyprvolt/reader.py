"""One Hyprvolt record read as one of this app's, on its own: its fields, its
addresses and its sign-ins. What joins records is in bring.py."""

from collections import Counter

from .. import vault
from ..asset_form import mac
from ..catalog import KINDS
from ..library import Asset, Credential, Document
from ..validation import Refused
from .sections import table
from .shapes import AS_DOCUMENTS, BY_KIND, SHAPES, SKIP, STATUSES, label, words


class Reader:
    def __init__(self, archive, entities: dict[int, dict], made: Counter):
        self.archive, self.entities, self.made = archive, entities, made
        tables = {shape.table for shape in SHAPES.values()} | set(AS_DOCUMENTS.values())
        self.details = {name: {row["entity_id"]: row for row in archive.rows(name)} for name in tables}

    def asset(self, entity: dict) -> Asset:
        shape = SHAPES[entity["type"]]
        row = self.details[shape.table].get(entity["id"], {})
        said = "category" if entity["type"] == "peripheral" else "kind"
        own = BY_KIND.get((entity["type"], str(row.get(said)).lower()))
        kind = KINDS[own or shape.kind]
        details, extras = {}, []
        for column, value in row.items():
            if value in (None, "") or column in SKIP or (own and column == said):
                continue
            text = words(column, value)
            if not self._field(kind, shape.fields.get(column), text, details):
                extras.append({"label": label(column), "value": " / ".join(text.splitlines())[:500]})
        if any(item.key == "status" for item in kind.fields):
            details["status"] = "Retired" if entity["archived"] else STATUSES.get(entity["status"], "In use")
        vlan = self.details["network_details"].get(row.get("vlan"), {}).get("vid")
        if vlan:  # a subnet has its VLAN's number here, as one record can hold both
            details.setdefault("vlan", str(vlan))
        extras += self._custom(entity["id"]) + self._place(entity)
        return Asset(
            kind=kind.key,
            name=entity["name"],
            notes=entity["notes"] or "",
            details=details,
            interfaces=self._interfaces(entity["id"]),
            extras=extras,
            credentials=self._logins(entity),
        )

    @staticmethod
    def _field(kind, key: str | None, text: str, details: dict) -> bool:
        """Put a value in its field, if this kind has the field and it fits."""
        item = next((f for f in kind.fields if f.key == key), None)
        if item is None or (item.type == "select" and text not in item.options):
            return False
        details[key] = text if item.type == "lines" else ", ".join(text.splitlines())
        return True

    def _custom(self, entity_id: int) -> list[dict]:
        labels = {row["id"]: row["label"] for row in self.archive.rows("custom_fields")}
        return [
            {"label": labels.get(row["field_id"], "Field"), "value": row["value"][:500]}
            for row in self.archive.rows("custom_values")
            if row["entity_id"] == entity_id and row["value"]
        ]

    def _place(self, entity: dict) -> list[dict]:
        path, place = [], self.entities.get(entity["location_id"])
        while place is not None and place["name"] not in path:
            path.insert(0, place["name"])
            place = self.entities.get(place["location_id"])
        found = [{"label": "Location", "value": " › ".join(path)}] if path else []
        for mount in self.archive.rows("rack_mounts"):
            if mount["entity_id"] == entity["id"]:
                found.append({"label": "Rack position", "value": f"U{mount['position_u']}"})
        return found

    def _interfaces(self, entity_id: int) -> list[dict]:
        rows = []
        for address in self.details["network_details"].values():
            if address.get("assigned") == entity_id and address["entity_id"] in self.entities:
                rows.append({"name": "", "ip": address["address"] or "", "mac": self._mac(address["mac"])})
        known = {row["mac"] for row in rows}
        for port in self.archive.rows("network_ports"):
            found = self._mac(port["mac"])
            if port["device_id"] == entity_id and found and found not in known:
                rows.append({"name": port["name"], "ip": "", "mac": found})
        return rows

    @staticmethod
    def _mac(raw) -> str:
        try:
            return mac(raw or "")
        except Refused:
            return raw

    def _logins(self, entity: dict) -> list[Credential]:
        found = []
        for row in self.archive.rows("vault_secrets"):
            if row["entity_id"] != entity["id"] or row["deleted_at"]:
                continue
            password = self.archive.secret(row.get("ciphertext"))
            self.made["Passwords" if password is not None else "Sign-ins without their password"] += 1
            found.append(
                Credential(
                    label=row["name"][:80],
                    username=vault.encrypt(row["username"] or ""),
                    password=vault.encrypt(password or ""),
                )
            )
        return found

    def document(self, entity: dict) -> Document | None:
        kind = entity["type"]
        if kind not in AS_DOCUMENTS:
            return None
        row = self.details[AS_DOCUMENTS[kind]].get(entity["id"], {})
        if kind == "document":
            return Document(title=entity["name"], body=row.get("body") or "")
        facts = [
            (label(column), words(column, value))
            for column, value in row.items()
            if value not in (None, "") and column not in (*SKIP, "vendor")
        ]
        vendor = self.entities.get(row.get("vendor") or row.get("organization"))
        if vendor:
            facts.insert(0, ("Vendor" if row.get("vendor") else "Organization", vendor["name"]))
        texts = [row.get("details"), row.get("plan"), entity["notes"]]
        parts = [table((kind.capitalize(), ""), facts) if facts else "", *texts]
        return Document(title=entity["name"], body="\n\n".join(part for part in parts if part))
