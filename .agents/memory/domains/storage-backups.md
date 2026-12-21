<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: domain.storage-backups
tag: [TAG:STORAGE]
domain: Storage and backups
updated: 2026-12-21T13:57:34+08:00
---

# Domain: Storage and backups `[TAG:STORAGE]`

## 1. Overview
Root is ext4 on /dev/sda2; backup tools are present, but coverage and restores are unknown.

## 2. Components
| Component | Kind (container/unit/VM/LXC/pod) | Where (stack, host, id) | Config file(s) | Ports / bind |
| :--- | :--- | :--- | :--- | :--- |
| `local` | Proxmox storage | orion | `unknown` | none detected |

## 3. Dependencies
- **Depends on:** unknown (not established)
- **Depended on by:** unknown (not established)
- **If this domain is down:** unknown (confirm during planning)

## 4. Data & Backup Coverage
| Data path / dataset / volume | Holds | Backed up by | Verified restore? |
| :--- | :--- | :--- | :--- |
- none detected

## 5. Common Operations (read-only first)
| Task | Command |
| :--- | :--- |
| Filesystems | `df -hT` |
| Disks | `lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT` |
| Proxmox storage | `sudo -n pvesm status` |

## 6. Invariants & Gotchas
- Verify backup coverage and restore before changing persistent data.
