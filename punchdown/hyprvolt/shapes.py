"""What each Hyprvolt type becomes: a kind of the catalog, and which of its
columns go in which field. A column that isn't named here and has a value is
kept as a field of the person's own, so nothing typed is dropped."""

import re
from dataclasses import dataclass, field

HARDWARE, VIRTUAL, NETWORK, SOFTWARE = (
    "hardware_details",
    "virtual_details",
    "network_details",
    "software_details",
)


@dataclass(frozen=True)
class Shape:
    kind: str
    table: str
    fields: dict[str, str] = field(default_factory=dict)


DEVICE = {
    "manufacturer": "maker",
    "model": "model",
    "serial": "serial",
    "asset_tag": "asset_tag",
    "purchase_date": "bought",
    "vendor": "vendor",
    "warranty_until": "warranty",
    "power_w": "power",
    "cpu": "cpu",
    "ram_gb": "ram",
    "storage": "storage",
    "ports": "ports",
}
COMPUTER = {**DEVICE, "os": "os"}
APPLIANCE = {**DEVICE, "os": "firmware"}
GUEST = {
    "os": "os",
    "vmid": "vmid",
    "vcpus": "cores",
    "memory_gb": "ram",
    "disk_gb": "disk",
    "autostart": "autostart",
}
SEGMENT = {"vid": "vlan", "cidr": "subnet", "gateway": "gateway", "dhcp_range": "dhcp", "dns_servers": "dns"}

SHAPES = {
    "server": Shape("server", HARDWARE, {**COMPUTER, "kind": "form"}),
    "network_device": Shape("other_hardware", HARDWARE, APPLIANCE),
    "firewall": Shape("firewall", HARDWARE, APPLIANCE),
    "access_point": Shape("access_point", HARDWARE, APPLIANCE),
    "ups": Shape(
        "ups",
        HARDWARE,
        {
            **DEVICE,
            "capacity_va": "va",
            "runtime_min": "runtime",
            "battery_due": "battery_date",
            "power_w": "watts",
        },
    ),
    "nas": Shape(
        "nas", HARDWARE, {**COMPUTER, "drive_bays": "bays", "capacity_tb": "capacity", "storage": "drives"}
    ),
    "workstation": Shape("pc", HARDWARE, {**COMPUTER, "assigned_to": "used_by"}),
    "printer": Shape("printer", HARDWARE, APPLIANCE),
    "ip_phone": Shape("other_hardware", HARDWARE, APPLIANCE),
    "ip_camera": Shape("camera", HARDWARE, APPLIANCE),
    "peripheral": Shape("other_hardware", HARDWARE, APPLIANCE),
    "cluster": Shape("other_software", VIRTUAL, {"version": "version", "management_url": "url"}),
    "hypervisor": Shape(
        "hypervisor", VIRTUAL, {"platform": "platform", "version": "version", "management_url": "url"}
    ),
    "vm": Shape("vm", VIRTUAL, GUEST),
    "lxc": Shape("container", VIRTUAL, GUEST),
    "docker_host": Shape("other_software", VIRTUAL, {"version": "version", "management_url": "url"}),
    "stack": Shape("stack", VIRTUAL, {"path": "compose"}),
    "container": Shape("stack", VIRTUAL, {"image": "images", "ports": "ports"}),
    "service": Shape("service", "service_details", {"url": "url", "ports": "port"}),
    "software": Shape("other_software", SOFTWARE, {"current_version": "version", "website": "url"}),
    "license": Shape("license", SOFTWARE, {"seats": "seats", "renews": "renews"}),
    "certificate": Shape(
        "certificate", "certificate_details", {"names": "covers", "issuer": "issuer", "expires": "expires"}
    ),
    "backup_job": Shape(
        "backup",
        "backup_job_details",
        {"tool": "tool", "schedule": "schedule", "retention": "retention", "restore_tested": "tested"},
    ),
    "network": Shape("network", NETWORK, SEGMENT),
    "vlan": Shape("network", NETWORK, SEGMENT),
    "subnet": Shape("network", NETWORK, SEGMENT),
    "wifi": Shape("network", NETWORK, SEGMENT),
    "domain": Shape(
        "domain", NETWORK, {"registrar": "registrar", "dns_provider": "dns_host", "expires": "renews"}
    ),
}

# Some say what they are in a column of their own.
BY_KIND = {
    ("network_device", "switch"): "switch",
    ("network_device", "router"): "router",
    ("network_device", "modem"): "modem",
    ("network_device", "patch_panel"): "patch_panel",
    ("server", "sbc"): "sbc",
    ("peripheral", "pdu"): "pdu",
}

# Types with no kind here, whose records become documents, and their tables.
AS_DOCUMENTS = {
    "document": "document_bodies",
    "vendor": "contact_details",
    "person": "contact_details",
    "contract": "contact_details",
    "maintenance": "maintenance_details",
    "change": "maintenance_details",
}
LOCATIONS = ("site", "building", "floor", "room", "rack", "shelf")

STATUSES = {
    "planned": "Planned",
    "reserved": "Planned",
    "in_stock": "Spare",
    "stopped": "Spare",
    "template": "Spare",
    "retired": "Retired",
}

# Codes with a name of their own. Any other reads well with its first letter large.
WORDS = {
    "rack": "Rack mount",
    "mini": "Mini PC",
    "sbc": "Single-board computer",
    "proxmox": "Proxmox VE",
    "vmware": "VMware ESXi",
    "hyperv": "Hyper-V",
    "xcpng": "XCP-ng",
    "kvm": "KVM",
    "truenas": "TrueNAS",
    "pbs": "Proxmox Backup Server",
    "vzdump": "Proxmox vzdump",
    "restic": "restic",
    "rsync": "rsync",
    "moca": "MoCA adapter",
    "extender": "Wireless extender",
    "bridge": "Wireless bridge",
    "oem": "OEM",
    "wpa3": "WPA3",
    "wpa2": "WPA2",
    "wpa2_wpa3": "WPA2 and WPA3",
    "dns": "DNS",
    "dhcp": "DHCP",
    "vpn": "VPN",
    "sso": "Single sign-on",
    "nvr": "Cameras (NVR)",
    "smarthome": "Home automation",
    "adblock": "Ad blocking",
}
# Columns that hold a code rather than what a person typed.
CODES = {
    "kind",
    "platform",
    "tool",
    "category",
    "license_model",
    "criticality",
    "security",
    "impact",
    "billing",
}

# A backup has SQLite's 0 and 1 for these.
YES_NO = {"autostart", "managed", "auto_renew", "announced", "encrypted", "hidden_ssid"}
DATE = re.compile(r"\d{4}-\d\d-\d\d([ T]\d\d:\d\d|$)")

LABELS = {
    "cpu_cores": "CPU cores",
    "nics": "Network ports",
    "wifi": "Wi-Fi",
    "os": "Operating system",
    "repo_url": "Repository",
    "public_ips": "Public addresses",
    "circuit_id": "Circuit ID",
    "download": "Download (Mb/s)",
    "upload": "Upload (Mb/s)",
    "hidden_ssid": "Hidden",
    "key_type": "Key",
    "restore_due": "Next restore test",
    "interval_hours": "Should succeed every (hours)",
    "seats": "Seats",
    "extra_seats": "Seats used elsewhere",
    "mac": "MAC address",
    "power_w": "Power (W)",
    "support_url": "Support site",
    "url": "Website",
    "at": "When",
    "plan": "Plan",
}
# Not worth a line: keys to other tables, and what a check left behind.
SKIP = {
    "entity_id", "position", "parent", "network", "vlan", "assigned", "subnet", "software", "window", "organization",
    "vendor_id", "checked_at", "check_error", "compose", "body", "plan", "details", "bandwidth", "netmask",
}  # fmt: skip


def label(column: str) -> str:
    return LABELS.get(column) or column.replace("_", " ").capitalize()


def words(column: str, value) -> str:
    """A stored value as a person would write it."""
    if isinstance(value, bool) or (isinstance(value, int) and column in YES_NO):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:g}"
    text = str(value).strip()
    if DATE.match(text):
        # Midnight is a date with no time given.
        return text[:16].replace("T", " ").removesuffix(" 00:00")
    if column in CODES:
        return WORDS.get(text) or text.replace("_", " ").capitalize()
    return text
