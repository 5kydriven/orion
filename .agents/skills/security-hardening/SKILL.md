<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
name: security-hardening
description: Read-only security posture audit for orion. Used for "audit security" requests, LARGE changes, and any change touching auth, exposure or remote access. Produces FINDINGS.md. Every fix becomes a separate change request; nothing is fixed here.
---

# Security Hardening Audit (read-only)

Start from `.agents/memory/catalogs/hosts.md` §2 and §6 and `catalogs/network.md` §3–§6, then confirm live with read-only commands. Never read secret contents. Check whether they exist and what their permissions are.

## Checklist
### 1. Access
- SSH: key-only (`PasswordAuthentication no`), `PermitRootLogin no|prohibit-password`, non-default port optional, `AllowUsers`/`AllowGroups`.
- Brute-force protection: fail2ban or crowdsec active on SSH and on exposed web logins.
- sudo/wheel members expected? `docker`, `lxd`, `incus-admin` and `libvirt` group members are root-equivalent.
- Web UIs with 2FA (Proxmox, NAS, router, password manager, SSO).

### 2. Exposure
- Every listening socket bound to `all`: needed? Can it be bound to LAN IP / `127.0.0.1` behind the proxy?
- Docker-published ports vs ufw/firewalld (bypass). Host-network containers.
- Router port-forwards and UPnP: **not visible from the server**. Ask the user to list them.
- Tunnels/funnels (cloudflared, Tailscale funnel): which hostnames, and is auth in front?
- Reverse proxy: TLS everywhere, auth middleware (Authelia/Authentik/basic auth) on admin apps, no wildcard catch-all to sensitive backends.

### 3. Firewall
- Default inbound policy deny; explicit allows only; Proxmox firewall at datacenter/node/VM level if used.
- Management interfaces (Proxmox :8006, NAS UI, Portainer, Cockpit :9090) reachable from LAN/VPN only.

### 4. Containers & Guests
- Docker socket mounted (Portainer, Traefik, Watchtower, Homepage): read-only mount or socket proxy?
- `privileged: true`, `cap_add`, host PID/network: are they justified?
- Images pinned and updated on a schedule; abandoned images; rootless where possible.
- LXC: unprivileged by default; nesting only where needed.

### 5. Secrets
- `.env` / secret files are `600` and owned by the service user. Not in git (check `git ls-files | grep -E '\.env$'`).
- No credentials in compose labels or command lines (`ps` shows them).
- Backup encryption keys stored somewhere other than the backed-up server.

### 6. Patching
- Auto security updates (Debian GNU/Linux 13 (trixie)) or a documented schedule; reboot-required flag; hypervisor/NAS firmware up to date.
- Container update strategy (watchtower/diun/manual): pinned + notified beats blind auto-update for stateful apps.

### 7. Backups & Recovery (ransomware lens)
- 3-2-1: is at least one copy off-site or offline? Immutable or append-only (restic/borg append-only, ZFS snapshots on another box, PBS)?
- Last successful run and the **last tested restore**.
- Is the backup target reachable with the same credentials as production? (If ransomware owns the server, can it delete the backups too?)

### 8. Monitoring
- Alerts reach the user (disk, SMART, pool degraded, backup failed, cert expiry, service down).
- Logs kept long enough to investigate.

## Output: `FINDINGS.md`
```markdown
# Findings — audit/<slug>
## Scope
## Findings
| # | Severity | Area | Finding | Evidence |
## Recommendations
- [ ] chg/<slug>: <fix> (tier, effort, risk of the fix itself)
```
Severity: CRITICAL (exploitable now / internet-facing) · HIGH · MEDIUM · LOW · INFO.
Order recommendations by risk reduction per effort. Each one is a future change request. Do not fix anything in an audit.
