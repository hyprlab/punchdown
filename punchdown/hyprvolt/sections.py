"""What Hyprvolt knows about a record that has no field here, as Markdown for
its notes: what it is connected to, its ports, where a title is installed."""

from collections import defaultdict

VERBS = {
    "runs_on": "Runs on",
    "hosted_by": "Hosted by",
    "connected_to": "Connected to",
    "depends_on": "Depends on",
    "installed_on": "Installed on",
    "backs_up": "Backs up",
    "powered_by": "Powered by",
    "managed_by": "Managed by",
    "part_of": "Part of",
    "secures": "Secures",
    "supplied_by": "Supplied by",
    "covered_by": "Covered by",
    "see_also": "See also",
    "affects": "Affects",
    "carried_by": "Carried by",
    "broadcast_by": "Broadcast by",
    "vpn_end": "Ends at",
    "wireless_link": "Wireless link to",
    "coax_link": "Joined over coax to",
}


def table(headings: tuple[str, ...], rows: list[tuple]) -> str:
    def line(cells) -> str:
        return (
            "| " + " | ".join(str(cell or "").replace("|", "\\|").replace("\n", " ") for cell in cells) + " |"
        )

    return "\n".join([line(headings), line("---" for _ in headings), *map(line, rows)])


def fence(text: str, language: str = "") -> str:
    # Longer than any run of backticks in the text, so nothing in it ends it.
    marks = "```"
    while marks in text:
        marks += "`"
    return f"{marks}{language}\n{text.strip()}\n{marks}"


class Sections:
    """The notes of every record, gathered by table once and asked for by id.
    link(entity id) is how a record is written: its [[link]], or its name."""

    def __init__(self, archive, link):
        self.archive, self.link = archive, link
        self.ports = {port["id"]: port for port in archive.rows("network_ports")}
        self.relations = defaultdict(list)
        for row in archive.rows("relationships"):
            self.relations[row["source_id"]].append(row)
        self.cables = {}
        for cable in archive.rows("network_cables"):
            self.cables[cable["a_id"]] = self.ports.get(cable["b_id"])
            self.cables[cable["b_id"]] = self.ports.get(cable["a_id"])

    def of(self, entity: dict, skip: set[str]) -> str:
        """Every section there is for a record. skip: the relations already
        said by a field."""
        found = [
            ("Connections", self.connections(entity["id"], skip)),
            ("Ports", self.port_table(entity["id"])),
            ("Installed on", self.installed(entity["id"])),
            ("DNS records", self.dns(entity["id"])),
            ("Other addresses", self.addresses(entity["id"])),
        ]
        return "\n\n".join(f"## {heading}\n\n{text}" for heading, text in found if text)

    def connections(self, entity_id: int, skip: set[str]) -> str:
        lines = []
        for row in self.relations[entity_id]:
            to = self.link(row["target_id"])
            if to and row["kind"] not in skip:
                note = f" ({row['note']})" if row.get("note") else ""
                verb = VERBS.get(row["kind"], row["kind"].replace("_", " ").capitalize())
                lines.append(f"- {verb} {to}{note}")
        return "\n".join(sorted(set(lines)))

    def _port(self, port: dict | None) -> str:
        if port is None:
            return ""
        return f"{self.link(port['device_id'])} {port['name']}".strip()

    def port_table(self, entity_id: int) -> str:
        rows = []
        for port in sorted(self.ports.values(), key=lambda p: (p["position"], p["id"])):
            other = self.cables.get(port["id"])
            if port["device_id"] == entity_id and (other or port["description"] or port["vlan_id"]):
                vlan = self.link(port["vlan_id"]) if port["vlan_id"] else port["tagged"]
                rows.append((port["name"], self._port(other), vlan, port["description"]))
        return table(("Port", "Goes to", "VLAN", "Note"), rows) if rows else ""

    def installed(self, entity_id: int) -> str:
        rows = [
            (self.link(row["host_id"]), row["version"], row["note"])
            for row in self.archive.rows("software_installations")
            if row["software_id"] == entity_id
        ]
        return table(("Where", "Version", "Note"), rows) if rows else ""

    def dns(self, entity_id: int) -> str:
        rows = [
            (row["name"], row["type"], row["value"], row["note"])
            for row in self.archive.rows("network_dns_records")
            if row["domain_id"] == entity_id
        ]
        return table(("Name", "Type", "Value", "Note"), rows) if rows else ""

    def addresses(self, entity_id: int) -> str:
        """The addresses of a subnet that are on no device: a device has its own."""
        rows = [
            (row["address"], self.link(row["entity_id"]), row["mac"])
            for row in self.archive.rows("network_details")
            if row["subnet"] == entity_id and row["address"] and not row["assigned"]
        ]
        return table(("Address", "Name", "MAC"), rows) if rows else ""
