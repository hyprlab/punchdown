"""The shapes the catalog is written in, and the fields several kinds share."""

from dataclasses import dataclass, field

HARDWARE, SOFTWARE = "hardware", "software"


@dataclass(frozen=True)
class Field:
    """One thing to ask. type: text, number, date, url, select (only what is
    in options), choices (any number of things to tick), lines (a text of
    several lines), drives (rows, drives.py), map (rows, maps.py) or hostname
    (beside the name in the form, and made from it: hostname.js). What a
    text, number or choices field offers to pick is in offers.py."""

    key: str
    label: str
    type: str = "text"
    group: str = "Details"
    options: tuple[str, ...] = ()
    placeholder: str = ""
    unit: str = ""
    # No two records share it, so what was typed for one is no help for another.
    own: bool = False
    # A date to be ready for: the dashboard says when it is near (main.py).
    due: bool = False

    @property
    def multiline(self) -> bool:
        return self.type in ("lines", "drives", "map")


@dataclass(frozen=True)
class Kind:
    key: str
    label: str
    plural: str
    family: str
    hint: str  # one line under its name where a kind is chosen
    fields: tuple[Field, ...] = field(default=())
    # Rows of name, IP address and MAC address.
    network: bool = True
    # Rows of username and password, encrypted.
    logins: bool = True
    # Software runs on something: a server, a virtual machine.
    hosted: bool = False

    @property
    def icon(self) -> str:
        return f"kind-{self.key}"

    @property
    def noun(self) -> str:
        """Its name inside a sentence: "switch", but "NAS" and "Docker stack"."""
        as_it_is = self.label[1:2].isupper() or self.label.startswith("Docker")
        return self.label if as_it_is else self.label[0].lower() + self.label[1:]

    @property
    def tag(self) -> str:
        """What a new one is tagged with, until the person takes it off."""
        return "" if self.key.startswith("other_") else self.key.replace("_", "-")

    @property
    def groups(self) -> list[tuple[str, list[Field]]]:
        """The fields under their headings, in the order they first appear."""
        found: dict[str, list[Field]] = {}
        for item in self.fields:
            found.setdefault(item.group, []).append(item)
        return list(found.items())


# ———— Shared fields ————

NETWORK, SPECS, DEVICE, PURCHASE = "Network", "Specs", "Device", "Purchase"

STATUS = Field("status", "Status", "select", "Overview", ("In use", "Spare", "Planned", "Retired"))
PURPOSE = Field("purpose", "What it is for", "choices", "Overview")
OVERVIEW = (STATUS, PURPOSE)

HOSTNAME = Field("hostname", "Hostname", "hostname", NETWORK)
ADMIN_URL = Field("url", "Admin page", "url", NETWORK, placeholder="https://10.0.1.5:8006")
SSH = Field("ssh", "SSH", group=NETWORK, placeholder="root@10.0.1.5")

OS = Field("os", "Operating system", group=SPECS, placeholder="Debian 13")
CPU = Field("cpu", "CPU", group=SPECS, placeholder="Intel Core i5-12500T")
RAM = Field("ram", "Memory", "number", SPECS, unit="GB")
GPU = Field("gpu", "GPU", group=SPECS)
STORAGE = Field("storage", "Storage", "drives", SPECS)
FIRMWARE = Field("firmware", "Firmware", group=SPECS)
POWER = Field("power", "Power draw", "number", SPECS, unit="W")
PORTS = Field("ports", "Ports", "number", SPECS)

MAKER = Field("maker", "Manufacturer", group=DEVICE)
MODEL = Field("model", "Model", group=DEVICE)
SERIAL = Field("serial", "Serial number", group=DEVICE, own=True)
# What a printed label shows largest (labels.py), given to new hardware (numbering.py).
ASSET_TAG = Field("asset_tag", "Asset tag", group=DEVICE, own=True)
IDENTITY = (MAKER, MODEL, SERIAL, ASSET_TAG)

BOUGHT = (
    Field("bought", "Purchased", "date", PURCHASE),
    Field("vendor", "Bought from", group=PURCHASE),
    Field("warranty", "Warranty ends", "date", PURCHASE, due=True),
)

VERSION = Field("version", "Version")
NOTES_URL = Field("project", "Project page", "url", placeholder="https://github.com/...")


def device(key: str, label: str, plural: str, hint: str, *fields: Field, **options) -> Kind:
    """A kind of hardware: its own fields between the overview and the
    make, model and purchase every device has."""
    return Kind(key, label, plural, HARDWARE, hint, OVERVIEW + fields + IDENTITY + BOUGHT, **options)


def program(key: str, label: str, plural: str, hint: str, *fields: Field, **options) -> Kind:
    """A kind of software: no serial number, and it runs on something."""
    options = {"network": False, "hosted": True, **options}
    return Kind(key, label, plural, SOFTWARE, hint, OVERVIEW + fields, **options)
