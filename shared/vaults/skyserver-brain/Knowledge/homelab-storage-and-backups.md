---
type: knowledge
host: SKYSERVER
status: exploratory
created: 2026-12-09
updated: 2026-12-09
recorded_at: "2026-12-09T13:38:39+08:00"
tags: [homelab, storage, backups, proxmox]
source: "Storage discussion in this conversation; user statements and assistant suggestions distinguished below"
---
# Homelab storage and backups

Storage choices supporting [[Decisions/proxmox-homelab-roadmap|the owner's Proxmox roadmap]]. These are discussion findings and proposals, not a purchased or deployed storage design.

## HDD, SSD, and NAS

An HDD or SSD is a drive. A NAS is a device that shares storage over the network; it can be built from existing hardware rather than purchased as a dedicated appliance.

An external USB drive connects to one host, which can export files over SMB or NFS. It does not independently provide network sharing. Proxmox supports NFS shared storage, including VM disks and backups. Sharing files does not mean multiple applications should concurrently write the same VM disk.

The assistant recommends internal SSDs for active VMs, applications, and databases, with HDDs for bulk photos/videos and backups. SSDs improve random I/O and responsiveness; network and USB limits still constrain transfers. The Macs' internal drive types have not been independently confirmed.

The owner clarified that the Orange Pi One is for quorum only. It is not the proposed NAS. A Mac could share an attached HDD, but that share goes offline when that Mac or drive fails.

## Capacity recommendation remains provisional

The owner reports two Macs with 512 GB internal storage each and has not bought an HDD. The assistant suggested:

| Capacity | Suggested fit |
| --- | --- |
| 1 TB | Restrictive for both Macs' backups plus media |
| 2 TB | Budget starting point if used space and media are modest |
| 4 TB | Preferred planning target for backup history and media growth |
| 8 TB or larger | Consider when actual data size justifies it |

No capacity, model, or purchase was accepted. Size from actual used data, backup retention, and expected growth rather than adding nominal drive sizes alone. Compression, duplicate data, and backup format affect consumption.

For a used drive, the assistant suggested checking SMART data, completing an extended self-test, and checking the return policy. Passing health checks does not replace a backup.

## Expanding later

| Arrangement | Two nominal 4 TB drives | Implication |
| --- | --- | --- |
| Separate drives | 8 TB total, split across drives | Choose where files live; no automatic protection from a failed drive |
| Combined pool | Potentially about 8 TB before overhead | Expansion and failure behavior depend on the filesystem and pool layout |
| Mirror | About 4 TB usable before overhead | Duplicate data tolerates one member drive failing; still not a backup |

Adding another HDD can add capacity without replacing the old one. The assistant recommended separate drives initially for simplicity. Replacing a 4 TB drive with an 8 TB drive is another option: copy, verify, and then consider reusing the old drive for backups.

A second drive used to back up the first adds protection rather than capacity for additional unique files. Different folders or partitions on one disk do not provide independent copies.

## Shared storage and future HA

Shared storage is optional for single-node Proxmox and for cluster membership. It is one option for later VM failover. A single NAS or USB drive serving all VM disks remains a shared failure point, even with mirrored drives inside the NAS.

Local ZFS replication is an alternative to shared storage for Proxmox HA. It is asynchronous: writes after the last successful replication may be lost when a node fails. The owner has not answered whether that loss window is acceptable. Replication and snapshots are not substitutes for independent backups.

## Follow-ups

- [ ] Estimate current photo/video size and yearly growth.
- [ ] Estimate used VM/application space and desired backup history.
- [ ] Choose HDD capacity and whether its initial role is primary media storage, backup storage, or both with separate copies elsewhere.
- [ ] Identify an independent second copy for irreplaceable photos and videos.

## Sources discussed

- [Proxmox storage documentation](https://github.com/proxmox/pve-docs/blob/master/pvesm.adoc)
- [Proxmox NFS documentation](https://github.com/proxmox/pve-docs/blob/master/pve-storage-nfs.adoc)
- [Proxmox replication and data-loss warning](https://github.com/proxmox/pve-docs/blob/master/pvesr.adoc)
- [Seagate: what is a backup?](https://www.seagate.com/support/kb/what-is-a-backup/)
- [WD capacity guidance](https://www.westerndigital.com/products/hdd/external-hdd?filterByCapacityValues=1+TB)
