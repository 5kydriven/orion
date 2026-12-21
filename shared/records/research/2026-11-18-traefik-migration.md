# NPM to Traefik migration — 2026-11-18

The user authorized migrating to Traefik and stopping Nginx Proxy Manager,
explicitly retaining its container and data.

## Result

- `npm-app-1` is stopped, with Docker restart policy `no`. The source NPM
  Compose file also sets restart to `no`. The container was not removed, and
  its database, keys, certificate directories, and Docker network remain.
- Coolify server `localhost` uses the `TRAEFIK` proxy type and reports it
  running. `coolify-proxy` is healthy and owns TCP 80/443 and UDP 443.
- Traefik's optional host port 8080 mapping was removed to preserve Nextcloud's
  existing host listener. The Traefik dashboard is not publicly exposed.
- The proxy is connected to `coolify`, `npm_default`, and `nextcloud_default`.
- The existing Cloudflare Tunnel routes all seven published hostnames to
  `http://coolify-proxy:80`. Other tunnel settings and the catch-all remain.
- All public DNS records and hostnames were retained.

## Route ownership

| Host | Route owner | Upstream |
| --- | --- | --- |
| `cpsu-scholarship-api.skydriven.xyz` | Coolify Docker labels | API port 3000 on `coolify` |
| `skydriven.xyz`, `www.skydriven.xyz` | Traefik file provider | `homelab-landing:80` |
| `nextcloud.skydriven.xyz` | Traefik file provider | `nextcloud-app-1:80` |
| `coolify.skydriven.xyz` | Traefik file provider | `100.109.211.113:8000` |
| `beszel.skydriven.xyz` | Traefik file provider | `100.109.211.113:8090` |
| `uptime.skydriven.xyz` | Traefik file provider | `100.109.211.113:3001` |

NPM had zero active proxy hosts at migration time: all ten database records
were marked deleted, and `nginx -T` showed no application proxy hosts. Deleted
legacy domains and duplicate `skyserver` records were not reintroduced.

The API's stored Coolify domain and labels had reverted to its old generated
sslip.io hostname. They were corrected to the requested public HTTPS hostname,
and the app was redeployed through Coolify. Deployment
`bwuormvjtlmb7xtalkccuzbu` finished successfully. A temporary static API route
was removed once the generated Docker route was verified.

## Forwarding and Nextcloud

Traefik trusts forwarded headers from the existing Cloudflared Docker networks
`172.25.0.0/16` and `172.18.0.0/16`, preserving the public HTTPS scheme.
Nextcloud's persistent configuration trusts its internal proxy network
`172.19.0.0/16`. Traefik redirects CalDAV/CardDAV discovery to the HTTPS DAV
endpoint. No Nextcloud data volume or database was moved.

## Analytics

Coolify's native traffic analytics action enabled JSON access logs, log
rotation, and Sentinel's proxy-log mount. Sentinel is healthy and its
`analytics.sqlite` contains request rollups associated with the API's Coolify
UUID. Non-Coolify services remain external resources with file-based routes.
Their requests are in Traefik access logs; they were not imported as Coolify
applications.

## Verification

- Before stopping NPM, a temporary proxy on loopback ports 18080/18443 passed
  all seven hostname checks. That temporary container was removed.
- Public landing, www, Coolify login, Beszel, Nextcloud status/login, and API
  health endpoints returned 200. Kuma returned its normal dashboard redirect.
- The API's public admin login and authenticated `/me` returned 200, logout
  returned 200, and frontend CORS preflight returned 204 with the exact origin.
- Nextcloud's unauthenticated DAV request returned 401, and DAV discovery
  redirects use HTTPS. No authenticated Nextcloud upload/download was tested.
- Kuma's WebSocket endpoint upgraded with HTTP 101.
- The API has a valid Let's Encrypt certificate; a direct local HTTPS request
  with its public SNI passed certificate verification and returned `ok`.
- Sentinel's persisted API analytics and Traefik access logs confirm that
  requests now traverse the generated application router.
- The temporary Coolify API was returned to disabled and temporary API tokens
  revoked after application operations.

## Saved configuration and rollback

The canonical main proxy configuration is saved in Coolify's database and
`/data/coolify/proxy/docker-compose.yml`, mirrored in
`coolify/traefik-compose.yml`. Dynamic external-service routes are saved in
`/data/coolify/proxy/dynamic/homelab.yaml`, mirrored in
`coolify/traefik-dynamic/homelab.yaml`.

Private snapshots are under
`~/.local/state/homelab/traefik-migration-20261118/`: Coolify database dump,
previous server/application settings, NPM container metadata and data archive,
Nextcloud configuration, and before/after tunnel configuration. They can
contain secrets and must never be committed or printed.

To restore the previous ingress arrangement, first compare the saved tunnel
configuration with any subsequent changes. Stop Traefik before starting NPM
because they share ports 80/443. Restore the prior Coolify proxy settings and
the appropriate tunnel origins, then enable NPM's previous restart policy and
start the retained container. The saved baseline already had no active NPM
application routes, so restoring that baseline alone does not restore a
working Nextcloud route; configure it explicitly if rolling back.
