<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: domain.security-access
tag: [TAG:SECURITY]
domain: Security and access
updated: 2026-12-21T13:57:34+08:00
---

# Domain: Security and access `[TAG:SECURITY]`

## 1. Overview
SSH listens on all interfaces; password and public-key authentication are enabled.

## 2. Components
| Component | Kind (container/unit/VM/LXC/pod) | Where (stack, host, id) | Config file(s) | Ports / bind |
| :--- | :--- | :--- | :--- | :--- |
| `sshd` | service | orion | `unknown` | TCP 22 all |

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
| SSH effective settings | `sudo -n sshd -T` |
| SSH service | `systemctl status ssh --no-pager` |
| Listening sockets | `sudo -n ss -tulpn` |

## 6. Invariants & Gotchas
- Confirm a second access path before SSH changes.
