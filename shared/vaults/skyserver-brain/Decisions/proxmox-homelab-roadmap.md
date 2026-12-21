---
type: decision
host: SKYSERVER
status: accepted-direction
created: 2026-12-09
updated: 2026-12-09
recorded_at: "2026-12-09T13:38:39+08:00"
tags: [homelab, proxmox, roadmap]
source: "User discussion in this conversation; captured by explicit obsidian-capture invocation"
---
# Proxmox homelab roadmap

The owner chose to move beyond bare-metal Debian into Proxmox virtualization, with high availability as a later milestone. The priority is affordable hosting for backend and frontend projects, plus photo/video storage and backups, using spare and used components.

This is a project direction, not a verified deployment or an authorization to change the live server. Exact decision time was not recorded; recorded_at is capture time.

## Owner's roadmap

| Phase | Description | Owner-stated status |
| --- | --- | --- |
| 1 | Bare-metal Debian and Docker | Completed |
| 2 | Single-node Proxmox virtualization | Current |
| 3 | Multi-node Proxmox cluster | Planned |
| 4 | High availability and storage redundancy | Planned |
| 5 | Kubernetes container orchestration | Optional |
| 6 | Enterprise-style monitoring and automation | Planned |

“Current” identifies the project phase; this conversation does not establish that Proxmox has already been installed.

## Hardware and constraints stated by the owner

- Two Mac minis, each with 512 GB internal storage and 16 GB RAM; the spare is a Late 2012 model. Internal drive types should be confirmed before migration.
- Orange Pi One reserved for the quorum witness role, not shared storage.
- No HDD owned yet; capacity and purchase are still being considered.
- Server currently shuts down when unused; continuous 24/7 operation is the goal.
- Keep spending low and reuse spare or used components.

[[Services/SKYSERVER]] records the documented bare-metal starting point; it has not been updated to claim a migration.

## Proposed architecture, not yet accepted in detail

The assistant suggested Proxmox on the Macs, with Debian VMs retaining Docker/Coolify applications. A later two-node cluster could use the Orange Pi as an independent QDevice witness, subject to compatible OS/packages. Either surviving Mac must have enough capacity to run all protected workloads.

Proxmox HA can restart a protected VM on another node after failure; this involves an interruption and does not by itself make applications continuously available. The witness supplies a deciding vote, not VM storage or spare compute. Storage, power, networking, and application recovery still need design and testing.

The assistant initially favored remaining on Debian, then revised the advice after the owner clarified that Proxmox is the intended next learning/project phase. That earlier advice is not the accepted roadmap.

## Follow-ups

- [ ] Confirm which Mac will host Phase 2 and document its CPU and internal drive type/health.
- [ ] Plan migration and verify an independent restore before replacing the bare-metal installation.
- [ ] Establish automatic startup, 24/7 operation, basic monitoring, and backups during Phase 2.
- [ ] Define acceptable failover interruption and acceptable loss of recent writes before choosing Phase 4 storage.

The storage alternatives and unresolved HDD purchase are in [[Knowledge/homelab-storage-and-backups]].

## Sources discussed

- [Proxmox features](https://www.proxmox.com/en/products/proxmox-virtual-environment/features)
- [Proxmox cluster and QDevice documentation](https://github.com/proxmox/pve-docs/blob/master/pvecm.adoc)
- [Proxmox HA documentation](https://github.com/proxmox/pve-docs/blob/master/ha-manager.adoc)
