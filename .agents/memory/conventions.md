<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: memory.conventions
tag: [TAG:CONVENTIONS]
title: Server Invariants & Ops Conventions
updated: 2026-12-21T13:57:34+08:00
---

# Server Invariants & Ops Conventions `[TAG:CONVENTIONS]`

**Server:** orion · Proxmox VE 9.3.1 on Debian 13 · layers: Proxmox VE → VM 100
Every item is tagged **(observed)** with a citation, or **(declared)** by the user. Never upgrade a recommendation to "observed".

## 1. Source of Truth & Execution
- Config source of truth: unknown (not detected; this directory is not a Git repository) (branch `unknown (not detected)`)
- Execution mode: **AGENT_EXECUTES**
- Ops root: `/home/tagpuno619/homelab` · task artifacts: `.agent-work/<type>/<slug>/` (mode 700; not Git-ignored because no repository is detected)
- Off-limits: none declared; every live modification requires user approval (declared)
- Other lab machines (known, not scanned from here): tagpuno619@192.168.1.41; role unknown (declared, not scanned)
- Critical services (must stay up / announce downtime): unknown (not yet specified; confirm before changes)
- Downtime tolerance / window: unknown (not yet specified) · unknown (not yet specified)

## 2. Change Invariants (every live change)
1. **Backup → validate → apply → verify → (rollback).** No step is skipped, at any tier.
2. **Stage, don't edit live.** Files outside the repo are copied to `.agent-work/<id>/backups/`, the proposed version is written to `staged/`, and `diff -u` goes into `CHANGES.diff`. Apply = copy staged → live.
3. **Snapshot method:** unknown (not verified)
4. **Image/version policy:** unknown (no container engine detected). Record the current tag or digest before any update so rollback can pin it.
5. **Naming:** host orion; VM skyserver-apps (observed: host and service catalogs)
6. **Secrets:** unknown (not detected). Reference secrets by variable name only. Never write values into memory, artifacts, diffs or chat.

## 3. Network Invariants
- LAN `192.168.1.0/24 (observed: network catalog)`, gateway `192.168.1.1 (observed: network catalog)`, resolvers 192.168.1.1 (observed: network catalog)
- Exposed now (bound to all interfaces): TCP 22, 111, 3128, 8006; UDP 111 (observed: network catalog)
- Port allocation: unknown (not detected). Check `ss -ltnup` and the catalog before claiming a port.
- Remote access: SSH; VPN not detected (observed: host and network catalogs)
- **No new WAN exposure** (router port-forward, tunnel, funnel, binding an admin UI to all interfaces) without explicit approval at Gate 1.

## 4. Storage & Data
- Data root(s): unknown (not detected)
- Backups: vzdump and proxmox-backup-client detected; coverage and successful restores unknown (observed: storage catalog)
- Backup tooling exists: before a LARGE change, confirm its **last successful run** covers the touched paths (log or timer `LAST`).
- A change touching persistent data needs a **verified** backup or snapshot of that exact path or dataset before apply.

## 5. Lockout Protection (SSH, firewall, network)
- SSH: port 22; password and public-key authentication enabled; root without-password (observed: hosts catalog)
- Before an SSH change: run `sshd -t`, keep the current session open, open a **second** session to test, and only then close the first.
- Before a firewall or network change, arm a dead-man rollback timer and cancel it only after access is confirmed:
  `systemd-run --on-active=5min --unit=agent-rollback-<slug> /bin/sh -c '<restore command>'` → after confirming access: `systemctl stop agent-rollback-<slug>.timer`
- LARGE network changes need console or IPMI access confirmed at Gate 1.

## 6. Validation & Rollback Toolkit (detected tools only)

| Tool | Validate / dry-run | Apply | Rollback |
| :--- | :--- | :--- | :--- |
| systemd unit | `systemd-analyze verify <unit>` | `systemctl daemon-reload && systemctl restart <unit>` | restore unit file → `daemon-reload` + restart |
| sshd | `sshd -t` | `systemctl reload ssh` (or `sshd`) | restore `sshd_config` → `sshd -t` → reload (second session open) |
| ifupdown(2) | `ifreload -a -s` or `ifquery --check -a` | `ifreload -a` | dead-man: restore `/etc/network/interfaces` → `ifreload -a` |
| Proxmox guest | `qm config <id>` / `pct config <id>` (record) | `qm set …` / `pct set …` | `qm snapshot <id> pre-<slug>` / `pct snapshot <id> pre-<slug>` first → `qm rollback` / `pct rollback`. Backup: `vzdump <id> --mode snapshot` |
| apt packages | `apt-get -s upgrade` (simulate) | `apt-get upgrade` / `install` | no clean undo: snapshot first; `apt-mark hold <pkg>`; reinstall the pinned version |

## 7. Destructive Commands (typed confirmation required)
`rm -rf` on data paths · `mkfs` · `wipefs` · `dd of=` · `zpool destroy` / `zfs destroy` / `zfs rollback` · `docker volume rm` / `docker system prune -a` / `docker compose down -v` · `qm destroy` / `pct destroy` · `kubectl delete ns|pvc` · `iptables -F` / `nft flush ruleset` (without dead-man) · `reboot` / `shutdown` · removing kernels.
The user must type the exact command or target name back before the agent runs it, even after Gate 2.

- none detected
