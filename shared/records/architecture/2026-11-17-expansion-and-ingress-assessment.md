# SKYSERVER — Expansion and Cloudflare/NPM Assessment

**Assessment time:** 2026-11-17 15:26 +08:00
**Owner:** ATLAS
**Scope:** Read-only capacity check, current Cloudflare Tunnel/Nginx Proxy Manager usage, and expansion direction.
**Live changes:** None.

## Executive conclusion

SKYSERVER is not currently capacity-bound. It has 4 logical CPUs, 15 GiB usable RAM, approximately 12.9 GiB available RAM at inspection, and 385 GiB free on the 441 GiB root filesystem. The host load was 0.60/0.37/0.28. Reliability, ingress consistency, and off-host recovery are higher priorities than buying more compute.

Nginx Proxy Manager (NPM) is still used, but Cloudflare is not sending every hostname through it. The current named tunnel sends the root and `www` hostnames directly to the landing container, Nextcloud through NPM, and Coolify/Beszel/Uptime directly to host Tailscale-addressed ports. NPM currently consumes approximately 195 MiB RAM and 0.07% CPU in the observed sample, publishes ports 80/81/443, and has 10 enabled database proxy-host records. Only the `nextcloud.skydriven.xyz` proxy-host log showed current traffic (258 lines from 2026-11-16 11:21 UTC through 2026-11-17 07:21 UTC); the other current access logs were empty, although rotated historical logs exist.

Cloudflare Tunnel can replace NPM as the public hostname router, but only if every origin is deliberately reachable from `cloudflared` and local/LAN access is replaced or explicitly retained. Removing NPM would be a security and maintenance decision, not a meaningful capacity upgrade.

## Verified live facts

- Host: `SKYSERVER`, Apple `Macmini7,1`; Debian 13; kernel `6.12.115+deb13.1-amd64`.
- CPU: Intel Core i5-4278U, 2 cores / 4 threads; Docker reports 4 CPUs.
- Memory: 16,647,122,944 bytes total; 3,780,898,816 bytes used; 12,866,224,128 bytes available; swap unused.
- Storage: Samsung 860 EVO 500 GB SATA SSD; root filesystem 473,316,573,184 bytes with 36,730,626,048 bytes used and 412,467,548,160 bytes available (9%).
- Docker: Engine 29.9.3, overlayfs, cgroup v2, JSON-file logging, live-restore disabled; 15 running containers and 1 stopped container.
- No failed systemd units were reported.
- NPM: `jc21/nginx-proxy-manager:latest`, restart policy `always`, live container has no health check, runtime sample `194.9 MiB` and `0.07%` CPU.
- NPM host ports: `80`, `81`, and `443` on all interfaces.
- NPM data directory: approximately `416 KiB`; the image's unique disk usage is approximately `1.9 GiB`.
- NPM enabled records currently include local/legacy names, three duplicate `skyserver` records, an obsolete `trycloudflare.com` record, and one current `nextcloud.skydriven.xyz` record targeting `100.109.211.113:8080`.
- Cloudflared: remotely managed named tunnel, pinned by digest in the live container, four ready connections at `127.0.0.1:2000/ready`; its live configuration currently routes:
  - `skydriven.xyz` and `www.skydriven.xyz` -> `homelab-landing:80`;
  - `nextcloud.skydriven.xyz` -> `npm-app-1:80`;
  - `coolify.skydriven.xyz` -> `100.109.211.113:8000`;
  - `beszel.skydriven.xyz` -> `100.109.211.113:8090`;
  - `uptime.skydriven.xyz` -> `100.109.211.113:3001`.
- External probes returned `200` for root, `www`, Nextcloud, Beszel, and Uptime final pages; Coolify redirected to its login page. Cloudflare Access policy state is not verified from the host; these probes do not prove that admin surfaces are protected.
- Host-published service ports remain broad (`22`, `80`, `81`, `443`, `3000`, `3001`, `6001`, `6002`, `8000`, `8080`, `8090`). WAN/router filtering was not verifiable from the inspection account.

## NPM decision

### Retain NPM temporarily (recommended immediate state)

Retain NPM while the ingress is reconciled because it currently provides the working Nextcloud origin path and a single internal HTTP gateway for local/legacy routes. First remove ambiguity from the route table, add live health validation, and decide whether local LAN HTTPS still depends on it.

This does not mean NPM must remain permanently. Its current resource cost is small relative to the host, and removing it before testing WebDAV, mobile/desktop sync, uploads, redirects, and LAN access would create avoidable outage risk.

### Retire NPM later if direct Cloudflare routes are preferred

A direct design can route each public hostname from the named tunnel to its service. This is viable only after:

1. Each service is reachable from the `cloudflared` container without relying on an accidental host route.
2. Unneeded host-published ports are removed or loopback-bound.
3. Cloudflare Access policies are verified for admin hostnames.
4. Nextcloud WebDAV, sync clients, uploads/downloads, redirects, and large-file behavior pass external tests.
5. A local/LAN access path is deliberately retained if needed.
6. The NPM data and certificates are backed up and rollback is tested.

Expected capacity saving if retired: approximately 195 MiB runtime RAM plus its image/storage and the NPM process/listeners. This is useful housekeeping but not a reason to expand hardware or a major host-capacity improvement.

### Do not use NPM as the only security control

Cloudflare Tunnel provides connectivity and Cloudflare edge controls; it does not automatically grant or deny application access. Admin hostnames require explicit Access policies or a tailnet-only path. NPM's admin port should not remain publicly reachable merely because the hostname is obscure.

## Expansion priorities

### Priority 0 — Improve recovery before capacity

The only verified homelab archive is on the same root filesystem. Add an encrypted off-host repository and a restore schedule before adding more applications. A separate USB SSD is useful as a local recovery tier, but it is not sufficient by itself for host-loss recovery; retain an independent remote copy. Include databases, Nextcloud data/configuration, Coolify state and `APP_KEY`, tunnel/NPM configuration, and recovery secrets.

### Priority 0 — Reconcile the ingress

The current live tunnel is already named and healthy enough to report four connectors, but its routes differ from the staged route plan and the NPM database still contains duplicates and obsolete entries. Treat this as configuration drift. Do not apply the old proposal literally; create a drift-aware proposal after deciding between NPM-as-gateway and direct service routes.

### Priority 1 — Use external storage only when the workload needs it

The internal SSD has ample free space and low observed I/O wait. A USB 3 SSD or Thunderbolt 2 storage enclosure can provide a separate backup/data tier; Apple specifies USB 3 up to 5 Gbps, Thunderbolt 2 up to 20 Gbps, and gigabit Ethernet for this Mac mini generation. Use a powered enclosure and monitor filesystem/device health. Do not treat one external disk as redundant storage.

### Priority 2 — Add a second node for real scale or maintenance availability

When sustained CPU, memory, disk growth, or maintenance downtime becomes a problem, add a second x86-64 host with an SSD/NVMe and at least 16 GiB RAM rather than trying to upgrade this Mac mini beyond its practical 16 GiB ceiling. Keep databases and stateful services on one authoritative node until replication, shared storage, backup, and failover are designed and tested. A second node can first host stateless APIs, monitoring, build workloads, or a backup target.

### Not recommended now

- A Kubernetes cluster or full virtualization layer solely to expand this four-thread host.
- Active-active Nextcloud/PostgreSQL without shared storage, database replication, and a tested failover procedure.
- Treating Cloudflare Tunnel replicas as application HA: replicas improve connector availability, but the origin remains on the same SKYSERVER unless another host is added.

## Sources

- Cloudflare Tunnel fundamentals: https://developers.cloudflare.com/tunnel/concepts/
- Cloudflare Tunnel routing and published applications: https://developers.cloudflare.com/tunnel/concepts/routing/
- Cloudflare Access application setup: https://developers.cloudflare.com/learning-paths/clientless-access/access-application/create-access-app/
- Nginx Proxy Manager setup and Docker-network guidance: https://develop.nginxproxymanager.com/advanced-config/
- Apple Mac mini (Late 2014) technical specifications: https://support.apple.com/en-us/111931
- Restic repository preparation and S3-compatible backends: https://restic.readthedocs.io/en/v0.18.1/030_preparing_a_new_repo.html

## Uncertainty and deferred verification

- Cloudflare Access applications and policies were not read from the Cloudflare account in this inspection.
- Router port-forwarding and host firewall rules were not verifiable from the current unprivileged shell.
- The live NPM container was not recreated from its Compose health check; the declared file and running metadata differ.
- No change was authorized or executed by this assessment.
