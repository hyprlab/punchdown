"""The homelab tools/seed-demo.py makes. Addresses are from a private range
and the names are made up."""


def port(name: str, ip: str = "", mac: str = "") -> dict:
    return {"name": name, "ip": ip, "mac": mac}


ASSETS = [
    {
        "kind": "server",
        "name": "pve1",
        "tags": ["proxmox", "rack"],
        "details": {
            "status": "In use",
            "purpose": "Virtual machines, Backups",
            "hostname": "pve1.home.arpa",
            "url": "https://10.0.1.5:8006",
            "ssh": "root@10.0.1.5",
            "os": "Proxmox VE 9.1",
            "form": "Rack mount",
            "cpu": "2 × Xeon E5-2680 v4",
            "ram": "256",
            "storage": "2 × 480 GB SSD, mirrored (boot)\n4 × 1.92 TB SSD, RAIDZ1 (VMs)",
            "bmc": "iDRAC at 10.0.1.6",
            "power": "145",
            "maker": "Dell",
            "model": "PowerEdge R630",
            "serial": "7XK2JD2",
            "asset_tag": "PD-1000",
            "bought": "2024-03-14",
            "warranty": "2027-03-14",
        },
        "interfaces": [
            port("Ethernet, LAN", "10.0.1.5", "d0:94:66:4a:1b:20"),
            port("Management", "10.0.1.6", "d0:94:66:4a:1b:24"),
        ],
        "credentials": [
            {"label": "Web, SSH", "username": "root@pam", "password": "example-only-1"},
            {"label": "Management", "username": "root", "password": "example-only-2"},
        ],
        "extras": [{"label": "Rack position", "value": "U12"}],
        "notes": "Fans are set to 20% by a script at boot. See [[Quiet the R630 fans]].",
    },
    {
        "kind": "nas",
        "name": "tank",
        "tags": ["storage", "rack"],
        "details": {
            "status": "In use",
            "purpose": "Files, Media, Backups",
            "hostname": "tank.home.arpa",
            "url": "https://10.0.1.10",
            "os": "TrueNAS 25.10",
            "bays": "8",
            "raid": "RAIDZ2, 6 wide",
            "capacity": "43.6",
            "shares": "media (SMB, NFS)\nbackups (NFS)",
            "maker": "Supermicro",
            "model": "SC825",
            "serial": "C8250LK09A1",
            "asset_tag": "PD-1001",
        },
        "interfaces": [port("SFP, Storage", "10.0.1.10", "3c:ec:ef:11:08:fe")],
        "credentials": [{"label": "Web", "username": "truenas_admin", "password": "example-only-3"}],
    },
    {
        "kind": "firewall",
        "name": "edge",
        "tags": ["network", "rack"],
        "details": {
            "status": "In use",
            "hostname": "edge.home.arpa",
            "url": "https://10.0.1.1",
            "wan": "DHCP from the ISP",
            "lan": "10.0.1.0/24 main\n10.0.20.0/24 servers\n10.0.30.0/24 IoT",
            "maker": "Protectli",
            "model": "VP2420",
            "asset_tag": "PD-1002",
        },
        "interfaces": [port("Ethernet, LAN", "10.0.1.1", "64:62:66:21:9a:50")],
        "credentials": [{"label": "Web, SSH", "username": "root", "password": "example-only-4"}],
    },
    {
        "kind": "switch",
        "name": "sw-core",
        "tags": ["network", "rack"],
        "details": {
            "status": "In use",
            "maker": "Ubiquiti",
            "model": "USW Pro 24 PoE",
            "asset_tag": "PD-1003",
        },
        "interfaces": [port("", "10.0.1.2", "70:a7:41:7c:33:0e")],
    },
    {
        "kind": "access_point",
        "name": "ap-upstairs",
        "tags": ["network/wifi"],
        "details": {"status": "In use", "maker": "Ubiquiti", "model": "U7 Pro", "asset_tag": "PD-1004"},
        "interfaces": [port("", "10.0.1.21", "28:70:4e:90:12:ab")],
    },
    {
        "kind": "ups",
        "name": "ups-rack",
        "tags": ["power", "rack"],
        "details": {"status": "In use", "maker": "APC", "model": "SMT1500RM2U", "asset_tag": "PD-1005"},
        "interfaces": [port("", "10.0.1.30", "00:c0:b7:5e:21:07")],
    },
    {
        "kind": "sbc",
        "name": "pi-dns",
        "tags": ["dns"],
        "details": {"status": "In use", "model": "Pi 5"},
        "interfaces": [port("Ethernet", "10.0.1.3", "d8:3a:dd:02:7f:c1")],
    },
    {
        "kind": "vm",
        "name": "docker-01",
        "host": "pve1",
        "tags": ["docker"],
        "details": {"status": "In use", "purpose": "Containers, Media"},
        "interfaces": [port("Virtual", "10.0.20.5", "bc:24:11:7a:02:9d")],
    },
    {
        "kind": "service",
        "name": "Jellyfin",
        "host": "docker-01",
        "tags": ["media"],
        "details": {"status": "In use", "url": "https://media.home.arpa"},
    },
    {
        "kind": "service",
        "name": "Home Assistant",
        "host": "pve1",
        "tags": ["automation"],
        "details": {"status": "In use", "url": "https://ha.home.arpa"},
    },
    {
        "kind": "service",
        "name": "AdGuard Home",
        "host": "pi-dns",
        "tags": ["dns"],
        "details": {"status": "In use", "url": "http://10.0.1.3:3000"},
    },
    {"kind": "network", "name": "VLAN 30 IoT", "tags": ["network/vlan"], "details": {"status": "In use"}},
    {
        "kind": "backup",
        "name": "Nightly to tank",
        "host": "pve1",
        "tags": ["backup"],
        "details": {"status": "In use"},
    },
]

RESTORE = """Every machine on [[pve1]] is backed up to [[tank]] at 02:00. A restore takes about ten
minutes for 32 GB.

> [!WARNING] Stop the machine first
> Restoring over a running machine fails halfway and leaves its disk locked.

## Find the backup

```sh
pvesm list tank-backups --vmid 105
# newest last
```

## Restore it

1. Stop the machine: `qm stop 105`
2. Restore over it:

```sh
qmrestore /mnt/pve/tank-backups/dump/vzdump-qemu-105.vma.zst 105 \\
  --storage local-zfs --force
```

3. Start it: `qm start 105`

## Check that it worked

- [x] The machine answers on its address
- [x] Its services are up in [[Home Assistant]]
- [ ] Tonight's backup ran, see [[Backup schedule]]

| Machine | Id | Size | Last tested |
| --- | ---: | ---: | --- |
| docker-01 | 105 | 32 GB | 2026-06-02 |
| home-assistant | 106 | 32 GB | 2026-04-19 |

The storage is an NFS share[^1]. #backup/restore

[^1]: Exported read and write to 10.0.1.5 only.
"""

DOCUMENTS = [
    {
        "title": "Restore a virtual machine",
        "about": ["pve1", "tank"],
        "tags": ["runbook", "proxmox"],
        "body": RESTORE,
    },
    {
        "title": "Backup schedule",
        "about": ["Nightly to tank", "tank"],
        "tags": ["backup"],
        "body": "| When | What | Kept |\n| --- | --- | --- |\n| 02:00 | All machines | 7 days, 4 weeks |\n"
        "| 04:00 Sun | tank to the offsite disk | 6 months |\n\nHow to restore: [[Restore a virtual machine]].",
    },
    {
        "title": "Quiet the R630 fans",
        "about": ["pve1"],
        "tags": ["ipmi", "noise"],
        "body": "The fans go to 60% with a card Dell doesn't know.\n\n```sh\nipmitool raw 0x30 0x30 0x01 0x00\n"
        "ipmitool raw 0x30 0x30 0x02 0xff 0x14\n```\n\n`0x14` is 20%. Watch the inlet temperature for a day.",
    },
    {
        "title": "VLANs and what is on them",
        "about": ["edge", "sw-core", "VLAN 30 IoT"],
        "tags": ["network/vlan"],
        "body": "| VLAN | Subnet | For |\n| --- | --- | --- |\n| 1 | 10.0.1.0/24 | Main |\n"
        "| 20 | 10.0.20.0/24 | Servers |\n"
        "| 30 | 10.0.30.0/24 | IoT, no internet |\n\nRules are on [[edge]]. See also [[Firewall rules]].",
    },
    {
        "title": "Replace a failed disk",
        "about": ["tank"],
        "tags": ["runbook", "storage", "zfs"],
        "body": "1. Find it: `zpool status tank`\n2. Take it offline: `zpool offline tank sdf`\n3. Swap the disk\n"
        "4. `zpool replace tank sdf`\n\n> [!TIP]\n> The bay's light is lit with `sesutil locate`.",
    },
    {
        "title": "Move AdGuard to a new Pi",
        "about": ["pi-dns", "AdGuard Home"],
        "tags": ["dns", "how-to"],
        "body": "Copy `/opt/AdGuardHome/AdGuardHome.yaml` and the `data` folder, "
        "then change the DHCP option on [[edge]].",
    },
    {
        "title": "When the power goes out",
        "about": ["ups-rack", "pve1", "tank"],
        "tags": ["runbook", "power"],
        "body": "The UPS holds the rack for about 18 minutes. At 40% it tells [[pve1]] to shut down, then [[tank]].",
    },
    {
        "title": "Jellyfin hardware transcoding",
        "about": ["Jellyfin", "docker-01"],
        "tags": ["media", "docker"],
        "body": "Pass `/dev/dri` to the container and pick **Intel QuickSync**.\n\n```yaml\ndevices:\n"
        "  - /dev/dri:/dev/dri\n```",
    },
]

PINNED = ("Restore a virtual machine", "pve1", "tank")
