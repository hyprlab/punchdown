"""What kind of thing a service of Tiles likely is, for a record made from it."""

import re

from ..catalog import FAMILIES, of_family
from . import fields

# What the name, the category or the image says, the first that fits.
WORDS = [
    (re.compile(rf"\b({words})\b", re.I), kind)
    for words, kind in (
        ("pfsense|opnsense|firewall|fortigate", "firewall"),
        ("access point|ap|wifi|wi-fi|extender|unifi ap|eap\\d+|re\\d{3}", "access_point"),
        ("switch|gs\\d+|usw|crs\\d+|tl-s\\w+", "switch"),
        ("router|gateway|airport|openwrt|mikrotik|archer|deco|eero", "router"),
        ("modem|ont", "modem"),
        ("nas|truenas|synology|qnap|unraid", "nas"),
        ("ups|battery", "ups"),
        ("pdu|power strip", "pdu"),
        ("printer|laserjet|officejet|pixma|epson|brother|canon", "printer"),
        ("camera|cam|doorbell|ptz|nvr|amcrest|reolink|hikvision", "camera"),
        ("raspberry pi|raspberrypi|rpi|pi \\d", "sbc"),
        ("proxmox|pve|esxi|vsphere|xcp-ng|hypervisor", "hypervisor"),
        ("ipmi|idrac|ilo|bmc|server|supermicro|poweredge|proliant", "server"),
        ("laptop|macbook|thinkpad", "laptop"),
        ("desktop|workstation|mac mini|imac|pc", "pc"),
        ("vm|virtual machine", "vm"),
        ("nut", "service"),
    )
]
AT = re.compile(r"\S\s*(@|\bon\b)\s*\S", re.I)  # "dev @ Mercury", which has no page
# The category Tiles gives a device, when no word says more.
DEVICES = {"network": "router", "servers": "server", "home": "iot"}


def guess(service: dict) -> str:
    found = service.get("found") or {}
    if found.get("source") == "container":
        return "service"
    words = " ".join(filter(None, (str(service["fields"].get("name") or ""), str(found.get("name") or ""))))
    device = found.get("source") == "device"
    if not found and not service["fields"].get("url") and AT.search(words):
        return "vm"
    kind = next((kind for test, kind in WORDS if test.search(words)), "")
    if kind and (device or _whole_machine(service)):
        return kind
    return DEVICES.get(found.get("category"), "other_hardware") if device else "service"


def offered() -> list[dict]:
    """Every kind, for a list to pick from."""
    return [
        {
            "heading": label,
            "options": [
                {"value": kind.key, "label": kind.label, "icon": kind.icon} for kind in of_family(family)
            ],
        }
        for family, label in FAMILIES.items()
    ]


def _whole_machine(service: dict) -> bool:
    """A page on the usual port of an address in numbers, or on Proxmox's:
    likelier a device's own than an app's."""
    page = str(service["fields"].get("url") or "")
    return (
        not page
        or bool(re.fullmatch(r"https?://[\d.]+(:(80|443|8006|8443|9090))?/?", page))
        and bool(fields.numbered(service["fields"].get("ip")))
    )
