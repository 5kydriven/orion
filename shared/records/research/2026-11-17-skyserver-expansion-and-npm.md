# SKYSERVER expansion and NPM usage research

**Assessment time:** 2026-11-17 15:30 +08:00
**Scope:** Read-only host/container inspection plus documentation research. No production service was installed, restarted, or reconfigured.

## Executive answer

I interpreted **NPM** primarily as **Nginx Proxy Manager** (`npm-app-1`), not only the Node Package Manager CLI.

Cloudflare handling the public URLs does **not** automatically make NPM unnecessary. Cloudflare Tunnel publishes hostnames and forwards requests to an origin service; the tunnel can point every hostname to NPM, or it can point each hostname directly to a different container.[1] In the current deployment, `cloudflared` is explicitly forwarding to `http://npm-app-1:80`, so NPM is currently part of the request path.

There are two valid future designs:

- **Keep NPM:** Cloudflare Tunnel → NPM → application. This is the lowest-risk migration and preserves one local routing point.
- **Reduce/remove NPM for selected apps:** Cloudflare Tunnel → application container directly. This removes one hop and about 195 MiB of current NPM memory usage, but routing, rewrites, and per-app proxy behavior must move to Cloudflare Tunnel configuration or the application itself.

The server has enough compute capacity for more services. The current constraints are **ingress hygiene, configuration drift, backups, and the single 500 GB disk**, not CPU or RAM.

## Verified live state

### Host capacity

- Host: `SKYSERVER`; Debian 13; 4 logical CPUs.
- Memory: 15 GiB total, 10 GiB free at inspection, 12 GiB available, no swap in use.
- Root disk: 441 GiB filesystem, 35 GiB used, 385 GiB available, approximately 9% full.
- Physical storage is one Samsung 860 EVO 500 GB SSD (`sda`), with no second data disk detected.
- Load average at inspection: `0.46 0.35 0.27`.

### NPM / ingress

- Live container: `npm-app-1`, image `jc21/nginx-proxy-manager:latest`.
- NPM application version reported inside the container: `2.16.0`.
- Current NPM container usage: `0.03%` CPU and `194.9 MiB` RAM.
- `cloudflared` usage: `0.34%` CPU and `45.63 MiB` RAM.
- NPM publishes host ports `80`, `81`, and `443` on all interfaces.
- The live `cloudflared` process is a Quick Tunnel using `tunnel --url http://npm-app-1:80`; it is not yet the staged remotely-managed named tunnel.
- NPM's SQLite database contains 10 enabled proxy-host records, 0 access lists, and 0 certificate objects.
- The records include old/local routes, three duplicate `skyserver` records, a `trycloudflare.com` route, and the active `nextcloud.skydriven.xyz` route. This is configuration debt rather than a capacity problem.
- The NPM project directory under `~/homelab/npm` is only about 416 KiB, so NPM's persistent configuration footprint is negligible.
- Local HTTP probes returned `200` for NPM's API and the currently published application ports. The live NPM container has no Docker health state even though the repository Compose file declares a healthcheck, which confirms deployment drift.
- The upstream NPM release page currently shows `v2.17.0`, while the live container reports `2.16.0`; any upgrade should be tested and pinned rather than relying on `latest`.[5][6]

NPM is a small part of the current memory budget. Removing it would improve simplicity and reduce one attack surface, but it would not materially increase the server's capacity.

### If “npm” meant Node Package Manager

- Host CLI: Node `v26.12.1`, npm `12.0.2`.
- Global host install: only the npm package itself was listed.
- `cpsu-scholarship-api/node_modules` occupies about 486 MiB; the repository directory itself is about 3.9 MiB excluding dependencies.
- `test-api` is a small Node project.
- The live CPSU application has its own container runtime and is running a Wrangler development command; host npm is not the service handling its HTTP traffic.

## What Cloudflare does and does not replace

Cloudflare Tunnel creates outbound-only connections from the server and lets a published hostname map to a local service; it is designed to avoid opening inbound origin ports.[1] Cloudflare recommends a positive security model in which ingress is blocked and only the tunnel's outbound connection is allowed.[2]

Cloudflare Access can sit in front of self-hosted web applications as an identity-aware proxy and evaluate requests against Access policies.[3][4] That makes it a good fit for Coolify, Beszel, Uptime Kuma, and NPM administration, but it does not replace local application routing or application authentication.

Therefore:

- **Cloudflare Tunnel replaces public exposure mechanics**, not necessarily the reverse proxy.
- **NPM remains useful** when it is the local router, handles legacy host rules, performs rewrites, or serves non-Cloudflare/local traffic.
- **NPM is optional** for a simple hostname whose tunnel route can target the application container directly.
- **Cloudflare Access and NPM are complementary**, not substitutes: Access handles identity at the edge; NPM handles origin-side routing.
- Cloudflare does not close the host's published ports by itself. The current `ss` output still shows `80`, `81`, `443`, `3000`, `3001`, `6001`, `6002`, `8000`, `8080`, and `8090` listening on broad interfaces.

## Expansion alternatives

### Option A — Keep NPM as the origin gateway (recommended near term)

**Path:** Cloudflare named Tunnel → NPM → containers.

**Benefits**

- Smallest migration from the current Quick Tunnel.
- One place to audit hostname routing.
- Keeps compatibility with the existing NPM database and Docker network.
- Easy to add a new app: create a tunnel hostname and one NPM proxy-host record.

**Costs and risks**

- Two routing layers must be kept consistent.
- NPM's current duplicate and obsolete records must be cleaned up.
- NPM's admin port and other host-published ports need explicit firewall/access controls.
- The `latest` image tag reduces rollback confidence.

**Best use:** Keep NPM for Nextcloud, legacy routes, local/LAN access, and applications needing Nginx-specific behavior. Move admin protection to Cloudflare Access and keep the NPM admin hostname operator-only.

### Option B — Direct Cloudflare Tunnel routes (recommended default for new simple apps)

**Path:** Cloudflare named Tunnel → each application container.

**Benefits**

- Removes NPM from that application's path.
- Fewer route duplicates and fewer local proxy-host records.
- Lower operational complexity for simple HTTP services.
- Makes the Cloudflare hostname-to-origin mapping the source of truth.

**Costs and risks**

- Rewrites, headers, WebSockets, large uploads, and special proxy behavior must be tested per application.
- Each application needs a stable Docker-network address or service name.
- Local-only access still needs a separate path such as Docker-internal access, Tailscale Serve, or a local reverse proxy.
- Removing NPM globally would be a migration, not a consequence of enabling Cloudflare.

### Option C — Traefik for a larger Docker service fleet

Traefik can watch Docker metadata and generate routers/services from container labels, which is attractive when apps are added or removed frequently.[9] The project is active and documents Docker, dynamic routing, metrics, and load balancing.[16]

**Benefits:** config travels with each Compose application; dynamic discovery; good fit for many independently deployed services.

**Risks:** migration from NPM labels/routes; Docker API/socket access becomes part of the proxy's trust boundary; more complex debugging; no immediate benefit for the current small service count. Run only as an isolated sandbox experiment first.

### Option D — Caddy for config-as-code and internal HTTPS

Caddy provides automatic certificate management and HTTPS defaults, with a simple reverse-proxy configuration model.[7][8] The project is active and distributed as a single Go-based server.[17]

**Benefits:** concise configuration, good local/Tailscale HTTPS experience, strong fit for a small manually managed service set.

**Risks:** it duplicates NPM if both remain in the same path; its public automatic-HTTPS advantage is less important when Cloudflare terminates public TLS; migration requires rebuilding routes and validating Nextcloud/WebDAV behavior.

### Option E — Tailscale Serve for private administration

Tailscale Serve is intended for tailnet-only service sharing, while Tailscale Funnel is explicitly public Internet exposure.[10][11] The current five Funnel dashboard endpoints should not remain parallel to the Cloudflare public ingress design.

**Recommendation:** use Cloudflare Tunnel for intended public applications, Tailscale Serve for private operator dashboards, and retire public Funnel endpoints after external validation. This reduces overlapping ingress rather than adding another public path.

## Expansion priorities

### Priority 1: establish one controlled ingress

1. Convert the staged Quick Tunnel design to one named Cloudflare Tunnel.
2. Publish only intended application hostnames.
3. Put Coolify, Beszel, Uptime Kuma, and NPM administration behind Cloudflare Access policies; Access applications are policy-controlled and deny access unless a user matches an allow policy.[3][4]
4. Remove duplicate/obsolete NPM records and the `trycloudflare.com` route during an approved change.
5. Validate from outside the LAN, then close or firewall direct dashboard ports. The tunnel alone does not do this.
6. Retire the five public Tailscale Funnel endpoints after the Cloudflare paths are proven.

### Priority 2: improve recoverability before adding stateful services

The current server has only one detected disk. Add an off-host encrypted backup target before expanding Nextcloud storage, databases, or media. Restic supports encrypted snapshots, deduplication, restore, verification, and S3-compatible or SFTP backends.[14][15]

Suggested target: daily encrypted backups to external object storage or another machine, with monthly disposable restore tests. Keep a local short-retention copy for fast recovery, but do not treat same-disk backups as disaster recovery.

### Priority 3: control resource and log growth

Docker documents that containers have no resource constraints by default and that an unconstrained container can contribute to host-wide OOM risk.[13] Add explicit memory/CPU budgets to new workloads after measuring them in a sandbox, especially databases, search, media processing, and AI workloads.

Docker also warns that the default `json-file` logging driver has no rotation unless configured, which can exhaust disk space; the `local` driver or explicit size/file limits are safer defaults.[12] The NPM Compose file already declares a 10 MiB × 3 rotation policy, but this should be checked across all containers as new services are added.

### Priority 4: add services selectively

Good fits for this host now:

- One or two small web APIs or workers.
- More lightweight monitoring/exporters.
- A private documentation/wiki service.
- A small queue/cache only when an application actually requires it; Coolify already has Redis.
- A sandbox for deployment automation and image-update testing.

Defer until the ingress and backup work is complete:

- Kubernetes or a full cluster control plane.
- Large media indexing/transcoding workloads.
- Local AI inference requiring a GPU.
- A second production database without a recovery plan.
- Publicly exposing additional admin dashboards.

## Resource conclusion

The live evidence does not justify a CPU or RAM upgrade yet. The host has 4 CPUs, 15 GiB RAM, 12 GiB available at inspection, and only 9% filesystem usage. NPM itself is low-cost at roughly 195 MiB RAM and nearly idle CPU.

The first physical expansion should be **off-host storage**, not more compute: external SSD/NAS or object storage for backups and growing application data. If Nextcloud/media use is expected to grow materially, add a separate data disk or NAS before the root filesystem becomes the shared failure domain.

## Isolated experiments to run only with explicit sandbox approval

1. **Direct-route experiment:** disposable Docker network with three dummy services; compare Cloudflare Tunnel → NPM and Cloudflare Tunnel → service routes. Measure route correctness, WebSockets, uploads, and failure behavior.
2. **Traefik experiment:** disposable Compose project with labels, no production Docker socket, and three routes. Measure configuration time, memory, restart behavior, and accidental route exposure.
3. **Caddy experiment:** disposable internal-only proxy with a Caddyfile; compare configuration size and reload behavior against NPM.
4. **Backup experiment:** restore representative NPM, Nextcloud, and PostgreSQL data into disposable volumes; record restore duration and application smoke-test results.
5. **Ingress bypass test:** from a device outside the LAN, confirm that public application hostnames work through Cloudflare while direct host-published dashboard ports do not.

## Recommendation to ATLAS

Adopt **Option A for the immediate migration**: named Cloudflare Tunnel plus NPM as the transitional origin gateway, with Cloudflare Access for admin hostnames. Then use **Option B for each new simple application** so NPM gradually becomes a compatibility/local-routing component instead of a mandatory hop for every URL. Do not deploy Traefik or Caddy to production yet; benchmark them in an approved isolated sandbox if the service count or deployment frequency makes NPM's manual routing a bottleneck.

## Sources

[1] https://developers.cloudflare.com/tunnel
[2] https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall
[3] https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps
[4] https://developers.cloudflare.com/cloudflare-one/access-controls/applications/choose-application-type
[5] https://github.com/NginxProxyManager/nginx-proxy-manager
[6] https://github.com/NginxProxyManager/nginx-proxy-manager/releases
[7] https://caddyserver.com/docs/automatic-https
[8] https://caddyserver.com/docs/quick-starts/reverse-proxy
[9] https://doc.traefik.io/traefik/routing/providers/docker
[10] https://tailscale.com/docs/features/tailscale-serve
[11] https://tailscale.com/docs/features/tailscale-funnel
[12] https://docs.docker.com/engine/logging/configure
[13] https://docs.docker.com/engine/containers/resource_constraints
[14] https://restic.readthedocs.io/en/stable/040_backup.html
[15] https://github.com/restic/restic
[16] https://github.com/traefik/traefik
[17] https://github.com/caddyserver/caddy
