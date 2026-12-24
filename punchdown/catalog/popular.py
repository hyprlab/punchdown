"""What the form offers for a field that would otherwise be typed: values many
homelabs have, under the field's key, or "kind.key" where it depends on the
kind. They are only suggestions, so a list can change without touching what is
saved, and a person's own values are offered next to them (offers.py)."""

DESKTOP_OS = "Windows 11; Windows 10; Ubuntu 24.04; Fedora; Linux Mint; Debian 13; Arch Linux; NixOS"
SERVER_OS = (
    "Proxmox VE 9; Debian 13; Debian 12; Ubuntu Server 24.04; TrueNAS SCALE; Unraid; Windows Server 2025; "
    "Fedora Server; Rocky Linux 9; AlmaLinux 9; VMware ESXi 8; XCP-ng"
)
GUEST_OS = (
    "Debian 13; Debian 12; Ubuntu Server 24.04; Alpine Linux; Fedora Server; Rocky Linux 9; Arch Linux; NixOS; "
    "Home Assistant OS; Windows 11; Windows Server 2025"
)
PC_MAKERS = "Custom build; Dell; HP; Lenovo; Apple; ASUS; Acer; Framework; MSI; Microsoft"
NETWORK_MAKERS = "Ubiquiti; TP-Link; MikroTik; Netgear; Cisco; Aruba; ASUS; Zyxel; Ruckus; QNAP"
COPIERS = "Proxmox Backup Server; Restic; Borg; Kopia; Duplicati; Veeam; rsync; Hyper Backup; ZFS snapshots"
ROUTER_FIRMWARE = "OPNsense; pfSense; OpenWrt; UniFi OS; RouterOS; Stock"

TEXTS = {
    "server.os": SERVER_OS,
    "nas.os": "TrueNAS SCALE; Synology DSM 7; Unraid; OpenMediaVault; QNAP QTS; TrueNAS CORE; Debian 13",
    "sbc.os": "Raspberry Pi OS; DietPi; Ubuntu Server 24.04; Debian 13; Armbian; Home Assistant OS; LibreELEC",
    "pc.os": DESKTOP_OS,
    "laptop.os": f"{DESKTOP_OS}; macOS; ChromeOS",
    "os": GUEST_OS,
    "cpu": (
        "Intel N100; Intel Core i3-N305; Intel Core i5-12500T; Intel Core i5-8500T; Intel Core i7-8700; "
        "Intel Xeon E5-2680 v4; Intel Xeon Gold 6130; AMD Ryzen 5 5600G; AMD Ryzen 7 5700X; AMD Ryzen 9 5950X; "
        "AMD EPYC 7302P; Intel Celeron J4125"
    ),
    "gpu": (
        "Integrated; Intel Arc A310; Intel Arc A380; NVIDIA T400; NVIDIA Quadro P2000; NVIDIA Tesla P4; "
        "NVIDIA GeForce RTX 3060; NVIDIA GeForce RTX 3090; NVIDIA GeForce RTX 4070; NVIDIA GeForce RTX 4090; "
        "AMD Radeon RX 6600; AMD Radeon RX 7800 XT"
    ),
    "board": (
        "ASUS PRIME B550M-A; ASUS TUF GAMING B650-PLUS WIFI; MSI PRO B760M-A WIFI DDR4; MSI B550-A PRO; "
        "Gigabyte B550 AORUS ELITE V2; ASRock B450M Pro4; Supermicro X11SSH-F; ASRock Rack X470D4U"
    ),
    "psu": (
        "Corsair RM750x; Corsair RM850x; Corsair SF750; Seasonic FOCUS GX-750; Seasonic PRIME TX-1000; "
        "be quiet! Pure Power 12 M 750W; EVGA SuperNOVA 750 G6; Cooler Master MWE Gold 750 V2"
    ),
    "ram": "2; 4; 8; 16; 24; 32; 48; 64; 96; 128; 256; 512",
    "power": "5; 10; 15; 25; 40; 60; 80; 100; 150; 200; 300; 400",
    "bmc": "iDRAC; iLO; IPMI; Intel AMT; PiKVM; JetKVM; None",
    "bays": "1; 2; 4; 5; 6; 8; 12; 16; 24; 36",
    "raid": "Mirror; RAIDZ1; RAIDZ2; RAIDZ3; RAID 1; RAID 5; RAID 6; RAID 10; SHR; SHR-2; Unraid parity; JBOD",
    "capacity": "1; 2; 4; 8; 12; 16; 20; 24; 32; 48; 64; 100",
    "addons": "PoE HAT; NVMe HAT; Active cooler; Display; Camera; Sense HAT; Zigbee stick; RTC; Relay board",
    "switch.ports": "5; 8; 10; 16; 24; 28; 48; 52",
    "patch_panel.ports": "8; 12; 16; 24; 48",
    "speed": (
        "5 × 1 GbE; 8 × 1 GbE; 16 × 1 GbE; 24 × 1 GbE; 48 × 1 GbE; 8 × 2.5 GbE; 8 × 10 GbE; "
        "2 × 1 GbE SFP; 2 × 10 GbE SFP+; 4 × 10 GbE SFP+; 2 × 25 GbE SFP28; 2 × 40 GbE QSFP+"
    ),
    "poe": "0; 45; 60; 95; 120; 150; 195; 250; 370; 400; 500; 740",
    "wan": "DHCP from the provider; Static; PPPoE; CGNAT; Behind another router",
    "lan": "192.168.0.0/24; 192.168.1.0/24; 192.168.2.0/24; 10.0.0.0/24; 10.0.1.0/24; 172.16.0.0/24",
    "dns": "1.1.1.1; 1.0.0.1; 8.8.8.8; 8.8.4.4; 9.9.9.9; 149.112.112.112; 94.140.14.14; 208.67.222.222",
    "router.firmware": ROUTER_FIRMWARE,
    "firewall.firmware": ROUTER_FIRMWARE,
    "channels": (
        "Automatic; 1 at 2.4 GHz; 6 at 2.4 GHz; 11 at 2.4 GHz; 36 at 5 GHz; 44 at 5 GHz; "
        "52 at 5 GHz; 100 at 5 GHz; 149 at 5 GHz; 157 at 5 GHz; 37 at 6 GHz"
    ),
    "isp": (
        "Comcast Xfinity; Spectrum; AT&T; Verizon Fios; Cox; Google Fiber; T-Mobile; Starlink; BT; "
        "Virgin Media; Sky"
    ),
    "modem.plan": (
        "100 down, 20 up; 300 down, 30 up; 500 down, 500 up; 1000 down, 50 up; 1000 down, 1000 up; "
        "2000 down, 200 up; 2500 down, 2500 up"
    ),
    "va": "500; 650; 850; 1000; 1350; 1500; 2200; 3000",
    "watts": "300; 400; 510; 600; 865; 900; 1000; 1980; 2700",
    "runtime": "5; 10; 15; 20; 30; 45; 60; 120",
    "battery": (
        "APC RBC2; APC RBC7; APC RBC17; APC RBC43; APC RBC110; APC RBC123; APC RBC124; CyberPower RB1290X2; "
        "12 V 7 Ah; 12 V 9 Ah"
    ),
    "outlets": "6; 8; 10; 12; 14; 16; 20; 24",
    "supplies": "Black toner; Color toner; Ink cartridges; Ink bottles; PLA; PETG; ABS; TPU; Label rolls",
    "recorder": "Frigate; Blue Iris; Scrypted; UniFi Protect; Surveillance Station; Home Assistant; SD card; Cloud",
    "resolution": "1080p; 2K; 4 MP; 5 MP; 4K",
    "hub": (
        "Home Assistant; Zigbee2MQTT; ZHA; Z-Wave JS; Philips Hue Bridge; SmartThings; Apple Home; "
        "Google Home; Alexa"
    ),
    # Makes and models.
    "server.maker": "Dell; HPE; Supermicro; Lenovo; Custom build; ASUS; Intel; Minisforum; Beelink; Fujitsu; Cisco",
    "nas.maker": "Synology; QNAP; Custom build; TrueNAS; UGREEN; TerraMaster; Asustor; Buffalo; Western Digital",
    "pc.maker": PC_MAKERS,
    "laptop.maker": PC_MAKERS.replace("Custom build; ", ""),
    "sbc.maker": "Raspberry Pi; Orange Pi; Radxa; Libre Computer; Hardkernel; NVIDIA; Pine64; BeagleBoard",
    "switch.maker": NETWORK_MAKERS,
    "router.maker": f"{NETWORK_MAKERS}; GL.iNet; Protectli",
    "firewall.maker": "Protectli; Netgate; Deciso; Fortinet; Ubiquiti; Topton; Qotom; Custom build; Sophos",
    "access_point.maker": NETWORK_MAKERS,
    "modem.maker": "Arris; Motorola; Netgear; TP-Link; Technicolor; Hitron; Nokia; Huawei; Provider's own",
    "patch_panel.maker": "Cable Matters; Tripp Lite; Leviton; Monoprice; Panduit; Ubiquiti; TRENDnet",
    "ups.maker": "APC; CyberPower; Eaton; Tripp Lite; Vertiv; EcoFlow; Ubiquiti",
    "pdu.maker": "APC; CyberPower; Tripp Lite; Eaton; Ubiquiti; Raritan; Server Technology",
    "printer.maker": "Brother; HP; Canon; Epson; Bambu Lab; Prusa; Creality; Dymo; Zebra; Lexmark",
    "camera.maker": "Reolink; Ubiquiti; Amcrest; Dahua; Hikvision; Axis; TP-Link; Eufy; Ring; Wyze",
    "iot.maker": "Philips Hue; Shelly; Aqara; IKEA; Sonoff; TP-Link; Ecobee; Google; Amazon; Espressif; Lutron",
    "server.model": (
        "PowerEdge R630; PowerEdge R730; PowerEdge R740; PowerEdge T340; ProLiant DL360 Gen9; ProLiant DL380 Gen9; "
        "ProLiant MicroServer Gen10; OptiPlex 7050 Micro; ThinkCentre M720q; ThinkCentre M920q; "
        "EliteDesk 800 G4 Mini; MS-01"
    ),
    "nas.model": "DS220+; DS224+; DS423+; DS920+; DS923+; DS1522+; DS1621+; TS-464; TS-453D; NASync DXP4800 Plus",
    "pc.model": (
        "ATX tower; Mini-ITX build; OptiPlex 7010; OptiPlex 7080 Micro; Precision 3630; ThinkCentre M75q Gen 2; "
        "ThinkStation P520; EliteDesk 800 G5 Mini; Mac mini (M4 2024); Mac Studio (M2 Max 2023); SER5; UM790 Pro"
    ),
    "laptop.model": (
        "ThinkPad T480; ThinkPad T14 Gen 3; ThinkPad X1 Carbon Gen 11; Latitude 7490; XPS 13 9310; EliteBook 840 G6; "
        "MacBook Air (13-inch M2 2022); MacBook Pro (14-inch 2024); Laptop 13 (AMD Ryzen 7040)"
    ),
    "sbc.model": (
        "Pi 5; Pi 4 Model B; Pi 3 Model B+; Pi Zero 2 W; Compute Module 4; Orange Pi 5; ROCK 5B; "
        "ODROID-H4; Jetson Orin Nano"
    ),
    "switch.model": (
        "UniFi Switch Lite 8 PoE; UniFi Switch Lite 16 PoE; UniFi Switch Pro 24; UniFi Switch Aggregation; "
        "UniFi Switch Flex Mini; CRS309-1G-8S+IN; CRS326-24G-2S+RM; CSS610-8G-2S+IN; TL-SG108E; TL-SG116E; GS308E"
    ),
    "router.model": (
        "Dream Machine Pro; Dream Machine Special Edition; Cloud Gateway Ultra; EdgeRouter X; hEX S; "
        "RB5009UG+S+IN; Omada ER605; RT-AX86U"
    ),
    "firewall.model": "Vault FW4B; Vault FW6E; 1100; 2100 BASE; 4200 BASE; DEC750; FortiGate 60F",
    "access_point.model": (
        "UniFi U6 Lite; UniFi U6 Pro; UniFi U6+; UniFi U7 Pro; UniFi U7 Lite; UniFi AC Pro; Omada EAP610; "
        "Omada EAP650; Omada EAP670; cAP ax"
    ),
    "modem.model": "SURFboard S33; SURFboard SB8200; MB8611; CM2000; CM1200; CODA56",
    "patch_panel.model": (
        "Keystone patch panel 24-port; Cat6 patch panel 24-port; Cat6A patch panel 24-port; Cat6 patch panel 48-port; "
        "Cat6 feed-through patch panel 24-port; UniFi 24-port Keystone Patch Panel"
    ),
    "ups.model": (
        "Smart-UPS SMT1500RM2U; Smart-UPS SMT1500C; Smart-UPS SMT2200RM2U; Back-UPS Pro BR1500MS2; "
        "Back-UPS BE600M1; CP1500PFCLCD; CP1500AVRLCD; OR1500PFCRT2U; 5P 1500R"
    ),
    "pdu.model": "AP7900B; AP7920B; AP8941; PDU15M2F12R; PDU41001; UniFi SmartPower PDU Pro; PDUMH15; RS-1215",
    "printer.model": "HL-L2350DW; MFC-L2710DW; EcoTank ET-2850; P1S; X1 Carbon; A1 mini; MK4; Ender 3; QL-800",
    "camera.model": (
        "RLC-810A; RLC-520A; E1 Zoom; Video Doorbell PoE; UniFi Protect G4 Bullet; UniFi Protect G5 Turret Ultra; "
        "UniFi Protect G4 Doorbell Pro; IP5M-T1179EW; Tapo C200; Cam v3"
    ),
    "vendor": "Amazon; eBay; Newegg; Micro Center; Best Buy; Facebook Marketplace; Manufacturer; Secondhand; Gift",
    # Software.
    "port": "80/tcp; 443/tcp; 3000/tcp; 5000/tcp; 8000/tcp; 8080/tcp; 8096/tcp; 8123/tcp; 8443/tcp; 9000/tcp; 9443/tcp",
    "version": "Latest; Stable; Beta",
    "backup": COPIERS,
    "tool": COPIERS,
    "cores": "1; 2; 4; 6; 8; 12; 16; 24",
    "disk": "4; 8; 16; 20; 32; 64; 100; 128; 256; 500",
    "updates": "By hand; By hand, monthly; Watchtower; Renovate; Diun, then by hand; Dockge; Portainer; Komodo",
    "schedule": (
        "Every hour; Every 6 hours; Every night at 02:00; Every night at 03:00; Every Sunday; Weekly; Monthly; "
        "When something changes; By hand"
    ),
    "engine": (
        "PostgreSQL; MariaDB; MySQL; Redis; SQLite; MongoDB; InfluxDB; Valkey; Microsoft SQL Server; "
        "Elasticsearch"
    ),
    "registrar": "Cloudflare; Porkbun; Namecheap; GoDaddy; Squarespace; Gandi; OVH; IONOS; Hover; Route 53",
    "dns_host": "Cloudflare; The registrar; Route 53; deSEC; DigitalOcean; Hetzner; Google Cloud DNS; My own server",
    "issuer": "Let's Encrypt; ZeroSSL; My own authority; Self-signed; Cloudflare; Google Trust Services; Buypass",
    "renewal": (
        "Caddy; Traefik; Nginx Proxy Manager; Certbot; acme.sh; Caddy, DNS challenge; Traefik, DNS challenge; "
        "cert-manager; By hand"
    ),
    "destination": "NAS; External drive; Backblaze B2; Amazon S3; Wasabi; Hetzner Storage Box; A friend's house; Tape",
    "retention": (
        "7 daily; 14 daily; 30 daily; 7 daily, 4 weekly; 7 daily, 4 weekly, 6 monthly; "
        "7 daily, 4 weekly, 12 monthly; Last 3; Last 10; Forever"
    ),
    "peers": "Phone; Laptop; Tablet; Work laptop; Router; Cloud server; Family",
    "cloud.plan": "Free; Personal; Pro; Family; Business; Pay as you go",
    "cost": "Free; $5 a month; $10 a month; $20 a month; $50 a year; $100 a year; Pay as you go",
    "product": (
        "Windows 11 Pro; Windows Server 2025; Unraid; Plex Pass; Proxmox subscription; Microsoft 365; "
        "Veeam; Blue Iris"
    ),
    "seats": "1; 2; 3; 5; 6; 10; 25",
    "bought_from": "The maker; Amazon; Microsoft; Reseller; eBay",
    # Rows.
    "size": (
        "120 GB; 128 GB; 240 GB; 250 GB; 256 GB; 480 GB; 500 GB; 512 GB; 960 GB; 1 TB; 2 TB; 3 TB; "
        "4 TB; 6 TB; 8 TB; 10 TB; 12 TB; 14 TB; 16 TB; 18 TB; 20 TB; 22 TB; 24 TB"
    ),
    "username": "root; admin; administrator; user; ubuntu; debian; pi; ubnt; root@pam",
    "extra": "Rack position; Location; VLAN; Support contract; Order number; Price; Color; Cable; Part number; Owner",
    "map": "Empty; Uplink; Router; Access point; Camera; Desk; TV; Printer; Wall jack",
}

# Fields that name something else in the library, and the kinds it can be;
# none is all hardware.
COMPUTERS = ("server", "nas", "pc", "laptop", "sbc", "vm", "container")
RECORDS: dict[str, tuple[str, ...]] = {
    "uplink": ("switch", "router", "firewall", "modem", "patch_panel"),
    "hub": ("iot", "sbc", "server", "service"),
    "recorder": ("service", "nas", "server"),
    "backup": ("backup",),
    "destination": ("nas", "server", "cloud"),
    "source": (*COMPUTERS, "service", "stack", "database"),
    "peers": (*COMPUTERS, "router", "firewall"),
    "powers": (),
    "map": (),
}

# The port a kind's admin page is usually at, where it isn't the usual one.
WEB_PORTS = {"server": "8006", "hypervisor": "8006", "nas": "5001"}


def texts(kind: str, key: str) -> tuple[str, ...]:
    found = TEXTS.get(f"{kind}.{key}") or TEXTS.get(key, "")
    return tuple(found.split("; ")) if found else ()
