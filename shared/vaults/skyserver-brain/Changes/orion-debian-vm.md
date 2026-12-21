---
type: change
host: orion
task_id: "chg/orion-debian-vm"
event_time: null
recorded_at: "2026-12-19T23:44:15+08:00"
status: verified
services: [skyserver-apps]
source: ".agent-work/chg/orion-debian-vm/VERIFICATION_REPORT.md"
---
# Debian application VM prepared on Orion

The owner accepted VM 100 (skyserver-apps) after installation and a normal restart test on 2026-12-19, Asia/Manila. Exact installation-completion time was not captured; the verified guest boot time was 23:42:01 +08:00.

## What and where

- Orion Proxmox node: orion.home.arpa, 192.168.1.43:8006.
- Debian 13.8 guest: 4 vCPU, 8192 MiB RAM, 128 GiB qcow2 virtual disk on existing local storage, VirtIO network on vmbr0.
- Guest hostname skyserver-apps; DHCP address 192.168.1.56 at verification, not a reserved or permanent address.
- Verified official Debian installer retained; execution records remain /root/orion-debian-vm.pwwycad3 on Orion. Automatic host-start remains disabled; no SSH service was requested.

## Why

The owner approved preserving the current Docker/Coolify application architecture in a Debian VM before converting the original SKYSERVER hardware to a second Proxmox node. Cluster and HA configuration remain future work.

## Result and evidence

- Host and guest have no failed services; guest DNS, gateway, time synchronization and QEMU guest agent pass.
- Normal VM restart returned the guest, network and guest agent. Original SKYSERVER application endpoint and checked containers stayed healthy.
- Evidence: `.agent-work/chg/orion-debian-vm/STATE.json`, `EXECUTION_LOG.md`, `VERIFICATION_REPORT.md`.
- User accepted with "accepted". No production migration, cluster, host reboot, cleanup or Git commit performed.

## Lessons and follow-ups

- Proxmox can expose working default local directory storage without an explicit storage.cfg; inspect effective storage settings before proposing a repair.
- [ ] Inventory current application mounts, image versions and exact data sizes before sizing the production guest.
- [ ] Verify current independent backups and rehearse restore before moving production data or reinstalling the original host.
- [ ] Plan workload transfer and cutover separately; preserve current production until validated.
