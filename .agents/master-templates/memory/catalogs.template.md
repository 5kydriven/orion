<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
<!-- MANUAL MODE ONLY (no python3). In AUTO mode sync-inventory.py writes these files and this template is unused.
     Split this file into the four catalog files below. Keep the same headings so agents and grep tags work.
     Fill only from command output you actually ran. Unknown → "not scanned (<reason>)". Never paste secrets. -->

<!-- ===== .agents/memory/catalogs/hosts.md ===== -->
---
id: catalog.hosts
tag: [TAG:CAT-HOSTS]
title: Host Catalog
updated: {{ISO_TIMESTAMP}}
---
# Host Catalog `[TAG:CAT-HOSTS]`
_MANUAL MODE: written by hand from read-only commands._
## 1. Host Profile
## 2. Security Posture (observed, read-only)
## 3. Detected Roles
## 4. Config-as-Code
## 5. Capabilities
## 6. Risks Noticed (observations, not fixed)
## 7. Scan Gaps

<!-- ===== .agents/memory/catalogs/services.md ===== -->
---
id: catalog.services
tag: [TAG:CAT-SERVICES]
title: Service Catalog
updated: {{ISO_TIMESTAMP}}
---
# Service Catalog `[TAG:CAT-SERVICES]`
## 1. Container Engine
## 2. Compose Stacks
## 3. Containers
| Name | Image | State | Restart | Published | Stack | Flags |
## 4. VMs & System Containers
## 5. Kubernetes
## 6. systemd & Schedules

<!-- ===== .agents/memory/catalogs/network.md ===== -->
---
id: catalog.network
tag: [TAG:CAT-NETWORK]
title: Network Catalog
updated: {{ISO_TIMESTAMP}}
---
# Network Catalog `[TAG:CAT-NETWORK]`
## 1. Interfaces
## 2. Routing & DNS
## 3. Listening Ports
| Proto | Port | Bind | Process |
## 4. Firewall
## 5. VPN, Tunnels & Remote Access
## 6. Reverse Proxy Routes
## 7. TLS Certificates

<!-- ===== .agents/memory/catalogs/storage.md ===== -->
---
id: catalog.storage
tag: [TAG:CAT-STORAGE]
title: Storage Catalog
updated: {{ISO_TIMESTAMP}}
---
# Storage Catalog `[TAG:CAT-STORAGE]`
## 1. Disks
## 2. Filesystems
## 3. ZFS / RAID / LVM / Btrfs
## 4. Network Mounts & Shares
## 5. Backup Tooling & Schedules
## 6. Container Data Paths (bind mount roots)
