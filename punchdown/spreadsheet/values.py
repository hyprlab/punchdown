"""One cell as its field takes it: a number in the field's unit, a date the
way dates are kept, one of a field's own options."""

import re
from datetime import date, datetime, timedelta
from ipaddress import ip_interface

from .. import asset_form, drives
from ..catalog import KINDS, Field, Kind, find_kind
from ..validation import Refused

# Words for a kind besides its name and its plural.
KIND_WORDS = {
    "nas": "storage, storage array, san, filer, nas server",
    "pc": "desktop, desktop computer, workstation, computer, tower, imac, mac mini",
    "laptop": "notebook, macbook, portable",
    "sbc": "raspberry pi, pi, rpi, single board computer, arduino, orange pi",
    "access_point": "ap, wap, wireless ap, wireless access point, wifi ap, wifi",
    "patch_panel": "panel",
    "router": "gateway, edge router, wireless router, wifi router",
    "modem": "ont, cable modem",
    "ups": "battery, battery backup, uninterruptible power supply",
    "pdu": "power strip, power distribution unit",
    "camera": "ip camera, ipcam, doorbell, webcam",
    "iot": "smart home, smart device, sensor, smart plug, smart bulb, bulb, hub, thermostat",
    "other_hardware": "other, misc, miscellaneous, device, hardware, peripheral, accessory",
    "service": "application, app, service, apps, services, software, docker, docker container, program",
    "vm": "virtual, guest, qemu, kvm, virtual server, vps",
    "container": "lxc, ct, system container",
    "stack": "compose, docker compose, stack",
    "hypervisor": "proxmox, esxi, virtualization, vm host",
    "network": "vlan, subnet, lan",
}
KIND_OF = {word: key for key, words in KIND_WORDS.items() for word in words.split(", ")}

OPTION_WORDS = {
    "In use": "active, in service, in production, production, online, up, running, deployed, live, on, installed",
    "Spare": "stock, in stock, storage, in storage, inactive, unused, available, shelf, offline, off",
    "Planned": "ordered, on order, pending, staged, planning, to buy, future",
    "Retired": "decommissioned, decommissioning, disposed, archived, sold, broken, dead, eol, end of life, removed",
    "Yes": "true, y, 1, on, enabled",
    "No": "false, n, 0, off, disabled",
    "Managed": "yes, true, y, l2, l3, fully managed",
    "Unmanaged": "no, false, n",
}
OPTION_OF = {name: set(words.split(", ")) for name, words in OPTION_WORDS.items()}

NUMBER = re.compile(r"(\d[\d.,' ]*)\s*([a-z]+)?\s*(.*)", re.I | re.S)
SIZES = {name: power for power, name in enumerate(("kb", "mb", "gb", "tb", "pb"))}
TIMES = {("kw", "w"): 1000, ("kva", "va"): 1000, ("h", "min"): 60, ("hours", "min"): 60, ("hour", "min"): 60}
ISO = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")
SHORT = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})")
CLOCK = re.compile(r"[T ]\s*\d{1,2}:\d{2}.*$")
WRITTEN = ("%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%d %b %y")
BARE = re.compile(r"[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?|[\w-]+:\d+(/\S*)?")
SEVERAL = re.compile(r"\s*[,;|\n]\s*")
DRIVE = re.compile(r"\s*[,;+\n]\s*(?=(?:\d+\s*[x×*]\s*)?\d+(?:[.,]\d+)?\s*[KMGTP]i?B)", re.I)


def kind_of(text: str) -> Kind | None:
    """The kind a cell means: "VM", "Access Points", "PoE switch"."""
    words = re.sub(r"[\W_]+", " ", text.lower()).strip()
    found = find_kind(words) if words else None
    if found or words in KIND_OF:
        return found or KINDS[KIND_OF[words]]
    last = words.split(" ")[-1]
    return find_kind(last) if last else None


def option_of(field: Field, text: str) -> str:
    """The option of a list that a cell means, or ""."""
    said = " ".join(text.lower().split())
    exact = (option for option in field.options if option.lower() == said)
    return next(exact, "") or next((o for o in field.options if said in OPTION_OF.get(o, ())), "")


def fit(field: Field, text: str, unit: str = "", dates: str = "mdy") -> tuple[str, bool]:
    """The cell as the field keeps it, "" when it can't, and whether that is
    all the cell said: "64 GB DDR4" is 64, and there was more."""
    made, whole = text, True
    if field.type == "number":
        made, whole = _number(field, text, unit)
    elif field.type == "date":
        made = _date(text, dates)
    elif field.type == "url":
        made = _url(text)
    elif field.type == "select":
        made = option_of(field, text)
    elif field.type == "drives":
        made = drives.parse(DRIVE.sub("\n", text))
    if not made:
        return "", False
    try:
        return asset_form.value(field, made), whole
    except Refused:
        return "", False


def _number(field: Field, text: str, unit: str) -> tuple[str, bool]:
    found = NUMBER.fullmatch(text)
    if not found:
        return "", False
    amount, said, rest = float(_plain(found[1])), (found[2] or "").lower(), found[3]
    given, wanted = (said or unit).lower().replace("ib", "b"), field.unit.lower()
    if given in SIZES and wanted in SIZES:
        base = 1024 if field.key == "ram" else 1000
        amount *= base ** (SIZES[given] - SIZES[wanted])
    elif (given, wanted) in TIMES:
        amount *= TIMES[given, wanted]
    elif said and said != wanted and said not in field.label.lower():
        rest = said
    return f"{amount:.2f}".rstrip("0").rstrip("."), not rest


def _plain(digits: str) -> str:
    """1,536 and 1.536,5 and 1'536 as a computer writes them."""
    text = re.sub(r"[' ]", "", digits).rstrip(".,")
    if "," in text and "." in text:
        thousands = "," if text.rfind(".") > text.rfind(",") else "."
        text = text.replace(thousands, "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", text):
        text = text.replace(",", "")
    whole, _point, part = text.replace(",", ".").partition(".")
    return f"{whole}.{part.replace('.', '') or 0}"


def date_order(texts: list[str]) -> str | None:
    """Whether the day or the month is first in dates such as 03/04/2024:
    "" when nothing in the file says, None when there are none like it."""
    short = [found for text in texts if (found := SHORT.fullmatch(CLOCK.sub("", text)))]
    if any(int(found[1]) > 12 for found in short):
        return "dmy"
    if any(int(found[2]) > 12 for found in short):
        return "mdy"
    return "" if short else None


def _date(text: str, order: str) -> str:
    text = CLOCK.sub("", text.strip())
    try:
        if found := ISO.fullmatch(text):
            return date(*map(int, found.groups())).isoformat()
        if found := SHORT.fullmatch(text):
            first, second, year = map(int, found.groups())
            day, month = (first, second) if order == "dmy" else (second, first)
            return date(year + 2000 if year < 100 else year, month, day).isoformat()
        if re.fullmatch(r"[2-6]\d{4}", text):  # how a spreadsheet counts days
            return (date(1899, 12, 30) + timedelta(days=int(text))).isoformat()
    except ValueError:
        return ""
    words = re.sub(r"[\s,.\-/]+", " ", text)
    for form in WRITTEN:
        try:
            return datetime.strptime(words, form).date().isoformat()
        except ValueError:
            continue
    return ""


def _url(text: str) -> str:
    if re.match(r"https?://", text, re.I):
        return text
    if not BARE.fullmatch(text):
        return ""
    secure = re.search(r":(\d*443|8006)\b", text)
    return f"{'https' if secure else 'http'}://{text}"


def several(text: str) -> list[str]:
    """What a cell lists, apart: by commas, semicolons, bars or lines."""
    return [part for part in SEVERAL.split(text) if part]


def addresses(text: str) -> list[str]:
    """The IP or MAC addresses in a cell, which spaces may be between too."""
    words = text.split()
    if len(words) > 1 and all(map(is_ip, words)):
        return words
    return several(text)


def is_ip(text: str) -> bool:
    try:
        return bool(ip_interface(text))
    except ValueError:
        return text.lower() == "dhcp"


def is_mac(text: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{12}", re.sub(r"[:.\-\s]", "", text.lower())))
