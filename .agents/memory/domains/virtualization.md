<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: domain.virtualization
tag: [TAG:VIRT]
domain: Virtualization
updated: 2026-12-21T13:57:34+08:00
---

# Domain: Virtualization `[TAG:VIRT]`

## 1. Overview
Proxmox VE hosts running VM 100, skyserver-apps.

## 2. Components
| Component | Kind (container/unit/VM/LXC/pod) | Where (stack, host, id) | Config file(s) | Ports / bind |
| :--- | :--- | :--- | :--- | :--- |
| `skyserver-apps` | VM | orion, ID 100 | `unknown` | unknown |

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
| List VMs | `sudo -n qm list` |
| VM status | `sudo -n qm status 100` |
| Storage status | `sudo -n pvesm status` |

## 6. Invariants & Gotchas
- Confirm guest impact and backup coverage before changes.
