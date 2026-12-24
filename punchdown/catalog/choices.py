"""What a record, an address, a sign-in and a drive can be for, of which any number can
be ticked, and the types of drive. The value is kept as text ("Ethernet, LAN")
and a person can add their own, so these lists can change without touching
what is saved."""

# (heading, choices), and a choice is (name, hint).
Group = tuple[str, tuple[tuple[str, str], ...]]

INTERFACES: tuple[Group, ...] = (
    (
        "Connection",
        (("Ethernet", ""), ("Wi-Fi", ""), ("SFP", "Fiber or DAC"), ("Virtual", "VM or container")),
    ),
    (
        "Used for",
        (("LAN", ""), ("WAN", ""), ("Management", "iDRAC, iLO, IPMI"), ("Storage", ""), ("VPN", "")),
    ),
)
SIGN_INS: tuple[Group, ...] = (
    ("Reached by", (("Web", ""), ("SSH", ""), ("Console", "Keyboard and screen"), ("Remote desktop", ""))),
    ("For", (("Management", "iDRAC, iLO, IPMI"), ("File share", ""), ("Database", ""), ("API", ""))),
)
DRIVES: tuple[Group, ...] = (
    (
        "Used for",
        tuple(
            (name, "")
            for name in ("Boot", "VMs", "Containers", "Media", "Files", "Backups", "Databases", "Cache")
        ),
    ),
    (
        "Set up as",
        (
            ("Mirrored", "RAID 1"),
            ("RAIDZ1", ""),
            ("RAIDZ2", ""),
            ("RAID 5", ""),
            ("RAID 6", ""),
            ("RAID 10", ""),
            ("Striped", "RAID 0"),
            ("Parity", "Unraid, SnapRAID"),
            ("Hot spare", ""),
        ),
    ),
)
DRIVE_TYPES = ("NVMe", "SATA SSD", "SAS SSD", "HDD", "SAS HDD", "SSD", "eMMC", "SD card", "USB")

# What it is for, by the key of its kind.
HOSTING = (
    "Virtual machines, Containers, Media, Files, Backups, Home automation, Web hosting, "
    "Databases, Monitoring, DNS, Game server, Development, AI, Testing"
)
GUEST = (
    "Containers, Media, Files, Home automation, Web hosting, Databases, Monitoring, DNS, "
    "Reverse proxy, VPN, Game server, Development, Desktop, Testing"
)
APP = (
    "Media, Files, Photos, Home automation, Monitoring, DNS, Ad blocking, Reverse proxy, "
    "Passwords, Backups, Documents, Downloads, Web hosting, Development"
)
SMALL = (
    "DNS, Ad blocking, Home automation, Monitoring, Containers, VPN, Media, 3D printing, "
    "Retro gaming, Display, Testing"
)
COMPUTER = "Work, Gaming, Development, Home office, School, Media, Video editing, Administration"
GATEWAY = "Internet gateway, Routing, Firewall, VPN, DHCP, DNS, Ad blocking, Failover, Lab"
COPIES = "Virtual machines, Containers, Files, Photos, Databases, Configuration, Off-site copy, Whole machine"
OTHER = "Home, Work, Lab, Office, Media, Storage, Networking, Testing"
PURPOSES = {
    "server": HOSTING,
    "nas": "Files, Media, Backups, Photos, VM storage, Surveillance, Containers, Archive",
    "pc": COMPUTER,
    "laptop": COMPUTER,
    "sbc": SMALL,
    "switch": "Core, Access, Distribution, PoE, Storage, Office, Home, Lab",
    "router": GATEWAY,
    "firewall": GATEWAY,
    "access_point": "Main Wi-Fi, Guest Wi-Fi, Smart home, Office, Outdoor, Mesh, Garage",
    "modem": "Main internet, Backup internet, Phone",
    "patch_panel": "Rooms, Rack, Cameras, Access points, Uplinks",
    "ups": "Servers, Network, Storage, Workstation, Whole rack",
    "pdu": "Servers, Network, Storage, Remote restart, Whole rack",
    "printer": "Documents, Photos, Labels, 3D printing, Scanning",
    "camera": "Front door, Driveway, Garden, Garage, Indoors, Baby or pet, 3D printer",
    "iot": "Lighting, Heating, Energy, Security, Sensors, Switches, Voice assistant, Hub",
    "service": APP,
    "vm": GUEST,
    "container": GUEST,
    "stack": APP,
    "hypervisor": "Virtual machines, Containers, Home, Lab, Cluster, Testing",
    "network": "Trusted, Servers, Management, Guests, Smart home, Cameras, Storage, Work, Lab",
    "vpn": "Remote access, Site to site, Privacy, Work, Administration",
    "database": "Media, Home automation, Monitoring, Web hosting, Files, Development, Testing",
    "domain": "Website, Email, Home services, Development, Work",
    "certificate": "Website, Home services, Email, VPN, Wildcard",
    "backup": COPIES,
    "script": "Backups, Updates, Monitoring, Cleanup, Notifications, Deployment, Home automation",
    "cloud": "Backups, Email, Files, Hosting, DNS, Domains, Monitoring, Code",
    "license": "Operating system, Hypervisor, Media, Backups, Office, Security, Games, Development",
}
