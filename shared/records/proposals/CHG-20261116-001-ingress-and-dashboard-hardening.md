# CHG-20261116-001 — Ingress and dashboard hardening

**Status:** PENDING APPROVAL
**Owner:** ATLAS
**Scope:** Public ingress, admin dashboard exposure, Docker socket consumers, and SSH exposure.

## Evidence

- Five active Tailscale Funnel endpoints publicly expose Uptime Kuma, Nextcloud, NPM admin, Coolify, and Beszel; all returned HTTP 200 during inspection.
- Cloudflared runs a Quick Tunnel using `tunnel --url http://npm-app-1:80`.
- Host ports 80, 81, 443, 3000, 3001, 6001, 6002, 8000, 8080, and 8090 are published on all interfaces.
- Uptime Kuma and Beszel mount the Docker control socket.
- NPM has duplicate enabled `skyserver` proxy-host entries.

## Operator-selected target

One remotely-managed, named Cloudflare Tunnel for `skydriven.xyz` is the selected ingress. Application subdomains will forward to Nginx Proxy Manager on `npm_default`; the apex and `www` hostnames will forward to the static `homelab-landing` service on the same network. This is one public door, not anonymous access to every dashboard.

The staged route plan is in `cloudflared/route-plan-skydriven.xyz.md`, the non-live tunnel Compose definition is in `cloudflared/compose.named-tunnel.example.yml`, and the landing service is in `landing/compose.yml`.

## Proposed change

1. Create a named Cloudflare Tunnel and store its token only in the trusted deployment secret store. Use the current cloudflared image digest recorded in the staged Compose definition.
2. Add explicit `skydriven.xyz` published hostnames to the tunnel, all pointing to `http://npm-app-1:80`; do not use a wildcard or apex route until the default behavior is verified.
3. Add one NPM route per hostname and remove the duplicate `skyserver`, Quick Tunnel, and obsolete local-only route records.
4. Protect Uptime Kuma, Beszel, NPM admin, and Coolify admin with Cloudflare Access allow policies. Keep Nextcloud public only behind its own application login, and publish the CPSU API only after CHG-20261116-003 passes.
5. Remove the Quick Tunnel and retire the five Tailscale Funnel dashboard endpoints only after external hostname tests pass.
6. Remove or loopback-bind unnecessary host-published dashboard and realtime ports. Confirm WAN filtering from the router/host firewall before declaring the single-door boundary complete.
7. Replace direct Docker socket mounts with a least-privilege monitoring path, such as a narrowly allowlisted socket proxy, or remove Docker discovery from dashboards that do not require it.
8. Explicitly harden SSH after confirming the operator's access path: keys only, no root/password login, no X11 forwarding, restricted users, and LAN/Tailscale-only reachability where practical.
9. Add bounded external health checks for the tunnel, each public application hostname, and each Access-protected dashboard.

## Execution blockers

- A named tunnel has not yet been created in the Cloudflare account.
- The tunnel token is not present in the operator-controlled deployment secret store.
- NPM hostname records have not been added or tested.
- The CPSU API has no healthy production upstream yet.

## Risk and resource impact

- **Risk:** An incorrect route or port restriction could make an application temporarily unreachable. Tailscale/Funnel changes can also create stale node state.
- **Resource impact:** Low CPU/RAM; small additional configuration and monitoring overhead.
- **Security impact:** Strongly positive if admin surfaces and Docker control access are removed from public paths.

## Rollback

- Preserve the current Compose files and `urls.json` before change.
- Restore the previous route table and published ports, then recreate only the affected Compose projects.
- Keep the current Funnel volumes until external validation is complete.

## Acceptance tests

- Public application hostname(s) load through the selected ingress.
- Admin dashboards are unreachable from an Internet-only test device and reachable through the approved LAN/Tailscale path.
- No unintended `0.0.0.0` dashboard ports remain.
- Each NPM hostname has exactly one intended route.
- Docker discovery still works, or the dashboard is explicitly documented as host-metrics-only.
- SSH key login works through the approved path before any password/root restriction is applied.

**No live changes have been executed.**
