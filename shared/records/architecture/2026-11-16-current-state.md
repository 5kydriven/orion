# SKYSERVER Homelab — Current State Assessment

**Assessment date:** 2026-11-16 (Asia/Manila)
**Owner:** ATLAS
**Scope:** Read-only inspection of the host, Docker, Compose projects, ingress paths, backups, and the Coolify-managed CPSU application.

## Executive assessment

The host has comfortable capacity and the core services are currently responding, but the architecture has accumulated operational drift and more public ingress than necessary. The highest risks are:

1. The CPSU Scholarship API is running a Wrangler development command instead of the repository's documented Bun production image, and its `/healthz` probe timed out while logs showed four Better Auth module-resolution errors.
2. Five Tailscale Funnel endpoints publicly expose dashboards/admin surfaces; Cloudflare is also running a Quick Tunnel to Nginx Proxy Manager. This creates overlapping ingress and a large attack surface.
3. The only homelab backup is on the same root filesystem. It restored successfully into disposable storage, but off-machine recovery and end-to-end application recovery are untested.
4. Several live containers do not have the health checks declared in their current Compose files, indicating deployment/configuration drift.
5. Rolling image tags (`latest`/`stable`) reduce rollback confidence.

## Verified host state

- Hardware: Apple Macmini7,1; 4 logical CPUs; 15 GiB RAM; 441 GiB root filesystem.
- OS: Debian GNU/Linux 13; kernel `6.12.115+deb13.1-amd64`.
- Root filesystem: 36 GiB used of 441 GiB (9%).
- At inspection: no failed systemd units; Docker, SSH, Tailscale, and cron active.
- Docker: Engine 29.9.3, overlayfs, cgroup v2, rootful daemon, JSON-file logging, live-restore disabled.
- Current resource use is moderate: approximately 4.9 GiB host memory in use and load average below 0.4 during inspection.

## Running service groups

- Nginx Proxy Manager: host ports 80/81/443.
- Cloudflared: `cloudflare/cloudflared:latest`, Quick Tunnel forwarding to `npm-app-1:80`.
- Nextcloud + PostgreSQL: host port 8080.
- Uptime Kuma: host port 3001.
- Beszel hub: host port 8090; Beszel agents also run with host networking.
- Coolify 4.7.5 + PostgreSQL 15 + Redis 7: dashboard/realtime ports 8000/6001/6002.
- Test API + PostgreSQL: host port 3000; PostgreSQL is bound to loopback on 5432.
- `homelab-funnel`: five Tailscale Funnel nodes for Uptime Kuma, Nextcloud, NPM admin, Coolify, and Beszel; all five Funnel configurations reported active and all five HTTPS probes returned HTTP 200.
- One Coolify-managed CPSU application container is also running without a health check.

## Ingress and security observations

- Docker publishes several services on `0.0.0.0`/`::`, including dashboards and admin/realtime ports. Whether the LAN router forwards these ports to the Internet was not verified.
- Host firewall status could not be verified from the current non-root shell: `ufw` is absent and `nft list ruleset` returned operation-not-permitted.
- Five Funnel endpoints are intentionally public by design. Tailscale documentation distinguishes `funnel` (Internet) from `serve` (tailnet-only).
- Cloudflared is using `tunnel --url`, not a named tunnel with a durable hostname/configuration. NPM also contains a `trycloudflare.com` proxy-host entry for the test API.
- NPM contains three enabled proxy-host entries for the same `skyserver` domain name, with different upstreams. This is ambiguous routing and should be consolidated.
- Uptime Kuma and Beszel mount `/var/run/docker.sock`; treat those dashboards as having Docker control-plane access. A filesystem `:ro` bind is not an API allowlist.
- SSH listens on all interfaces. The main SSH config leaves several security settings at defaults and explicitly enables X11 forwarding; effective settings were not available from the unprivileged inspection.

## Deployment and configuration drift

- The repository Dockerfile uses `oven/bun:1.3.5-alpine`, installs production dependencies, and starts `bun run start:homelab`.
- The live CPSU container instead runs `npm run dev -- --ip 0.0.0.0 --port 3000` through Wrangler.
- Its `/healthz` request connected but timed out in headers. Logs show four unresolved Better Auth package-export errors.
- The source repository passed `npm run typecheck` and all 17 tests with the existing installed dependencies; host Bun is not installed, so Bun-native checks were not run directly on the host.
- NPM, Nextcloud, Beszel, and Cloudflared live containers lack Docker health checks even though some current Compose files declare them. Compose `config --quiet` passes, but the running containers were not recreated from those declarations.
- Source of truth is split across `~/homelab`, `/data/coolify`, Coolify-generated `/artifacts/...` files, generated Funnel Compose, cron, and systemd user units.

## Backup and recovery state

- The latest local archive is `20261113T063515682786Z`, approximately 363 MB, stored under `/home/tagpuno619/homelab-backups` on the same root filesystem.
- The backup checksum and full extraction passed.
- Disposable restore verification passed for both PostgreSQL copies: the test database exposed 1 public table and the Nextcloud database exposed 138 public tables.
- The backup record explicitly states that off-machine recovery and production end-to-end recovery remain untested.
- The backup is scheduled by the user's 04:15 cron entry. The host booted at 10:39 on assessment day, so cron did not run that day's missed job; there was no current backup log or current-day archive.
- Coolify's own backup configuration and external copy status were not verified through its UI.

## Recommended target direction

- Keep manual Compose for infrastructure services and Coolify for application deployments, but declare ownership and source-of-truth files explicitly.
- Use one controlled public ingress per application. Prefer a named Cloudflare Tunnel with stable hostnames for public applications; keep administrative dashboards tailnet-only with Tailscale Serve or private LAN access.
- Treat the current backup script as a good local consistency check, then add encrypted off-host retention and scheduled restore tests.
- Deploy the CPSU API from its Dockerfile in production mode, not Wrangler dev mode.
- Pin production images to reviewed versions/digests and update them in a maintenance window with rollback artifacts.
