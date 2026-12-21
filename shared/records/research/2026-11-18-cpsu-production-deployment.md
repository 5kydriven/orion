# CPSU API production deployment — 2026-11-18

## Deployed state

- Public API: `https://cpsu-scholarship-api.skydriven.xyz`.
- Documentation: `https://cpsu-scholarship-api.skydriven.xyz/docs`.
- Health: `https://cpsu-scholarship-api.skydriven.xyz/healthz`.
- Coolify application UUID: `mgqmd83i7to9oqvou0wn2tk5`.
- Build method: Dockerfile; branch: `homelab-production`.
- Active commit: `09e2dead556c7d06d8436801f5be680c44b82677`.
- Successful deployment UUID: `lwbe4vsh6bohlq5hylzzkirp` (database correction).
- Coolify reports `running:healthy`; the container runs
  `bun run start:homelab`, listens on port 3000, and publishes no host ports.
- Stable network alias: `cpsu-scholarship-api` on Docker network `coolify`.
- Cloudflared is connected to both `npm_default` and `coolify`. The latter is
  persisted in its live source, `cloudflared/compose.named-tunnel.example.yml`.
- The existing named tunnel now routes the exact API hostname to
  `http://cpsu-scholarship-api:3000`; all seven prior ingress rules were retained.
- A proxied CNAME points the hostname at the existing tunnel's
  `cfargotunnel.com` target. NPM is not involved in this API route.

## Configuration and source corrections

- The user supplied R2 S3 credentials and the Workers AI token through Coolify.
- `BETTER_AUTH_URL` uses the requested public API origin.
- `PUBLIC_URL` remains the existing public R2 file domain, matched by an upload
  verification against the configured `cpsu-application-docs-staging` bucket.
- Removed the trailing slash from the configured Vercel frontend CORS origin.
- OpenAPI now uses `BETTER_AUTH_URL` with a request-origin fallback so its
  advertised server stays HTTPS behind the tunnel's HTTP origin connection.
  This source correction and the deployment documentation were committed and
  pushed to `homelab-production` in `09e2dea`.
- No database migrations, production account creation, frontend configuration,
  billing changes, or Cloudflare Worker deletion were performed.

## Verification

- Docker image build, TypeScript checking, and all 17 existing tests passed.
- Public health, root, docs, OpenAPI JSON, and course reads return HTTP 200.
- OpenAPI advertises `https://cpsu-scholarship-api.skydriven.xyz`.
- Unauthenticated `/api/v1/auth/me` returns HTTP 401.
- Public preflight for `https://cpsu-scholarship-nuxt.vercel.app` returns 204,
  echoes that exact allowed origin, and permits credentials. An untrusted
  origin is not allowed by the application.
- R2 S3 upload and read succeeded; the public URL served the same test file.
  The temporary test object was deleted.
- The configured Workers AI model returned a successful REST API response.
- The existing database answered a read-only query and API course reads.
- Tunnel readiness reports four connections, and application health remains
  healthy after deployment.
- After correcting the database target, public login and cookie-authenticated
  `/api/v1/auth/me` were verified with the user-supplied admin account. Other
  authenticated domain workflows and a browser frontend cutover were not
  exercised.

## Database target correction

The first deployment imported `.env.production`, which pointed at an empty
database (zero users). The user's existing Cloudflare deployment uses the
populated database referenced by `.env.staging` (ten users). The supplied admin
account exists there and its password verifies.

Coolify's `DATABASE_URL` was corrected to the existing populated database. The
user's redeployment `lwbe4vsh6bohlq5hylzzkirp` completed and remains healthy; the
duplicate agent-queued deployment `kklxo5owxiegnxkqpr7owfda` was cancelled before
it ran. No users were copied, passwords reset, or database migrations performed.
Both Cloudflare and Coolify now access the existing database. The local
`.env.production` file was not rewritten.

## Observed Cloudflare client limitation

Requests using `Python-urllib/3.13` receive HTTP 403 with Cloudflare error 1010.
Requests using curl and browser user agents pass through to the API. Existing
Cloudflare browser filtering was not changed. A hostname-scoped adjustment may
be needed if clients must use Python's default user agent.

## Credentials and rollback material

- The user provided the Cloudflare API token in the ignored
  `~/homelab/.env`; its permissions are now 600. Its value was not printed.
- The Coolify instance API was enabled only for the configuration operations,
  then restored to disabled. Temporary Coolify API tokens were revoked.
- Private snapshots and the original tunnel/DNS configuration are in
  `~/.local/state/homelab/cpsu-deploy-20261118/`, with private file permissions.
  These may contain secrets and must remain outside Git.
- Previous application images remain rollback material. The first healthy
  Bun release was `f514aa9`; the older Railpack release was already broken.
- To undo public ingress, remove only the new exact hostname rule and CNAME;
  preserve subsequent changes to unrelated tunnel routes. The previous
  tunnel configuration is saved for comparison.

The frontend must use the new API origin to move its requests away from the
existing Cloudflare Worker. Changing the API deployment does not update a
separately deployed frontend or cancel Cloudflare service plans.
