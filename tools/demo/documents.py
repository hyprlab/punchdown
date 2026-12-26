"""The demo's documents."""


def document(title: str, days: float, about: str, tags: str, body: str) -> dict:
    return {
        "title": title,
        "days": days,
        "about": about.split(", "),
        "tags": tags.split(),
        "body": body.strip() + "\n",
    }


DOCUMENTS = [
    document(
        "Restore a virtual machine",
        0.1,
        "atlas, tank, Nightly to tank",
        "runbook proxmox",
        """
Every machine on [[atlas]] is backed up to [[tank]] at 02:00. How to get one back:

> [!WARNING] Stop the machine first
> Restoring over a running machine fails halfway and leaves its disk locked.

## Find the backup

```sh
pvesm list tank-backups --vmid 101
# newest last
```

## Restore it

1. Stop the machine: `qm stop 101`
2. Restore over it:

```sh
qmrestore /mnt/tank/qemu-101.vma.zst 101 \\
  --storage local-zfs --force
```

3. Start it: `qm start 101`

## Check that it worked

- [x] The machine answers on its address
- [x] Its services are up in [[Uptime Kuma]]
- [ ] Tonight's backup ran, see [[Backup schedule]]

| Machine | Id | Size | Minutes |
| --- | ---: | ---: | ---: |
| docker-01 | 101 | 200 GB | 41 |
| docker-02 | 201 | 80 GB | 17 |
| postgres | 110 | 60 GB | 12 |

#backup/restore
""",
    ),
    document(
        "Jellyfin hardware transcoding",
        0.4,
        "Jellyfin, docker-01, atlas",
        "how-to media",
        """
The RTX A2000 in [[atlas]] is passed through to [[docker-01]], then to the container.

```yaml
services:
  jellyfin:
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
```

In **Dashboard > Playback** choose **Nvidia NVENC**.

Play something in 4K and look for `(hw)` beside the codec.
""",
    ),
    document(
        "Move photos into Immich",
        2,
        "Immich, tank",
        "how-to photos",
        """
The originals stay on [[tank]] in `photos`. [[Immich]] reads them as an external library.

1. Mount the share read-only in the container at `/mnt/photos`
2. Add it under **Administration > External libraries**
3. Leave the first scan running overnight: 48,000 photos took nine hours
""",
    ),
    document(
        "Backup schedule",
        6,
        "Nightly to tank, tank, Backblaze B2",
        "backup reference",
        """
| When | What | Kept |
| --- | --- | --- |
| 02:00 | Every virtual machine, to [[tank]] | 7 days, 4 weeks, 6 months |
| 04:00 | Photos and documents, to [[Backblaze B2]] | 90 days |
| Sunday 05:00 | ZFS scrub, first of the month | |

How to restore: [[Restore a virtual machine]].
""",
    ),
    document(
        "Scan paper into Paperless",
        7,
        "Paperless-ngx",
        "how-to documents",
        """
The scanner saves to the `consume` folder, and [[Paperless-ngx]] picks it up within a minute.

- Letters: 300 dpi, gray
- Receipts: tag them `receipt` and they are kept seven years
""",
    ),
    document(
        "VLANs and what is on them",
        9,
        "gatekeeper, sw-core, VLAN 20 Servers, VLAN 30 Things",
        "network/vlan reference",
        """
| VLAN | Subnet | For |
| ---: | --- | --- |
| 10 | 192.168.10.0/24 | Home and management |
| 20 | 192.168.20.0/24 | Servers |
| 30 | 192.168.30.0/24 | Cameras and smart devices, no internet |
| 40 | 192.168.40.0/24 | Guests |

The rules between them are on [[gatekeeper]].
""",
    ),
    document(
        "Move DNS to a new Pi",
        12,
        "pi-dns, AdGuard Home, Unbound",
        "how-to dns",
        """
1. Copy `/opt/AdGuardHome/AdGuardHome.yaml` and the `data` folder
2. Change the DNS option of DHCP on [[gatekeeper]]
3. Leave the old one running for a day
""",
    ),
    document(
        "Add a site to Caddy",
        14,
        "Caddy, docker-02",
        "how-to proxy",
        """
```
paper.example.net {
    reverse_proxy 192.168.20.11:8000
}
```

Reload it with `docker compose exec caddy caddy reload`. The certificate takes a few seconds.
""",
    ),
    document(
        "When the power goes out",
        22,
        "ups-rack, atlas, tank",
        "runbook power",
        """
[[ups-rack]] holds the rack for about 18 minutes. At 40% it shuts down [[atlas]], then [[tank]].

Everything comes back by itself except the array, which asks for its passphrase.
""",
    ),
    document(
        "Quiet the server fans",
        31,
        "atlas",
        "how-to noise",
        """
The fans go to 60% with a card the server doesn't know.

```sh
ipmitool raw 0x30 0x30 0x01 0x00
ipmitool raw 0x30 0x30 0x02 0xff 0x14
```

`0x14` is 20%. Watch the inlet temperature for a day.
""",
    ),
    document(
        "Replace a failed disk",
        38,
        "tank",
        "runbook storage",
        """
1. Find it: `zpool status tank`
2. Take it offline: `zpool offline tank sdf`
3. Swap the disk, there is a spare in the drawer under the rack
4. `zpool replace tank sdf`

> [!TIP]
> `sesutil locate sdf on` lights the bay.
""",
    ),
    document(
        "Upgrade PostgreSQL",
        46,
        "postgres, Nextcloud, Paperless-ngx",
        "runbook database",
        "Stop [[Nextcloud]] and [[Paperless-ngx]], take a dump, then run `pg_upgradecluster 17 main`.",
    ),
    document(
        "Get in from outside",
        67,
        "WireGuard, gatekeeper",
        "how-to vpn",
        "Add a peer on [[gatekeeper]] under **VPN > WireGuard**, and scan its code with the phone.",
    ),
    document(
        "What to buy next",
        90,
        "tank, ups-rack",
        "ideas",
        "- [ ] A spare 16 TB disk\n- [x] Batteries for [[ups-rack]]\n- [ ] A shelf for the modem",
    ),
]
