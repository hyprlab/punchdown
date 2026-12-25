"""What the pages hold when their looks are compared (test_visual.py): a small
library, and a file to import into it."""

from datetime import UTC, datetime, timedelta

from .conftest import HERE, Api

CSV = b"""Name,Type,IP address,Memory (MB),Status,Shelf,Password
nas9,NAS,10.0.1.9,8192,Weird,B,x
pve1,Server,,,Active,,
"""
GUIDE = """Swap a failed disk without taking the pool offline. #zfs

> [!WARNING] Check the serial number first
> Pulling the wrong disk degrades the pool twice.

## Find it

Run `zpool status` on [[pve1]] and note the name.

- [x] Order the disk
- [ ] Put it in bay 4

| Bay | Disk |
| --- | --- |
| 3 | IronWolf 8 TB |
| 4 | IronWolf 8 TB |

## Swap it

Pull the old one, wait ten seconds, and put the new one in.
"""


def photo(admin: Api) -> str:
    """The address of a photo that was sent, as a form's field holds it."""
    sent = {"file": (HERE / "rack.png").read_bytes()}
    headers = {"X-CSRF": admin.token}
    return admin.http.post(admin.base + "/files/photo", files=sent, headers=headers).json()["url"]


def fill(admin: Api) -> dict[str, int]:
    """A small library: what each page of the app looks like in use."""
    pve = admin.asset(
        "pve1",
        details={
            "maker": "Dell",
            "model": "PowerEdge R630",
            "serial": "7XK2Q13",
            "ram": "128",
            "purpose": "Runs the VMs",
        },
        interfaces=[{"name": "mgmt", "ip": "10.0.20.5", "mac": "d0:94:66:4a:1b:20"}],
        credentials=[{"label": "Web", "username": "root", "password": "hunter2"}],
        tags=["proxmox"],
    )
    admin.asset("core-sw", "switch", interfaces=[{"ip": "10.0.20.2"}], details={"maker": "Cisco"})
    vm = admin.asset("docker-01", "vm", host_id=pve, interfaces=[{"ip": "10.0.20.31"}])
    logo = admin.post("/artwork/use", {"source": "jellyfin.svg"})["icon"]
    admin.asset("Jellyfin", "service", host_id=vm, tags=["media"], icon=logo, photo=photo(admin))
    renews = (datetime.now(UTC) + timedelta(days=9)).date().isoformat()
    admin.asset("example.com", "domain", details={"renews": renews})
    doc = admin.doc("Replace a disk", GUIDE, assets=[pve], tags=["runbook"])
    admin.doc("Backup schedule", "Nightly at two, kept for thirty days.", tags=["backup"])
    admin.doc("Trunks between the switches", "What each port carries.", tags=["network/vlan"])
    admin.post(f"/records/document/{doc}/pin", {"pinned": True})
    gone = admin.doc("Old notes")
    admin.post(f"/records/document/{gone}/delete")
    return {"asset": pve, "doc": doc}
