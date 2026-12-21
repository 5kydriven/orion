<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: domain.networking
tag: [TAG:NETWORK]
domain: Networking
updated: 2026-12-21T13:57:34+08:00
---

# Domain: Networking `[TAG:NETWORK]`

## 1. Overview
vmbr0 has 192.168.1.43/24 and default gateway 192.168.1.1.

## 2. Components
| Component | Kind (container/unit/VM/LXC/pod) | Where (stack, host, id) | Config file(s) | Ports / bind |
| :--- | :--- | :--- | :--- | :--- |
| `vmbr0` | bridge | orion | `unknown` | see network catalog |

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
| Interfaces | `ip -br addr` |
| Routes | `ip route` |
| Listening sockets | `sudo -n ss -tulpn` |

## 6. Invariants & Gotchas
- Preserve access and prepare rollback before network changes.
