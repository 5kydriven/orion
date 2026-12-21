# CPSU API deployment preparation — 2026-11-18

The user requested deploying `cpsu-scholarship-api` on SKYSERVER and making it
accessible outside the home. Live Docker and Coolify access was verified after
the user updated this session's permissions.

## Live findings

- Application UUID: `mgqmd83i7to9oqvou0wn2tk5`.
- The running release still uses Railpack, branch `main`, and
  `npm run dev -- --ip 0.0.0.0 --port 3000`.
- Its logs contain Better Auth package-export resolution errors.
- Coolify had no application environment variables configured.
- The pushed `homelab-production` branch contains the Bun entry point and
  Dockerfile at commit `f514aa9`.

## Changes saved in Coolify

- Build method: `dockerfile`; branch: `homelab-production`.
- Base directory `/`; Dockerfile location `/Dockerfile`.
- Removed development install/build/start overrides; the Dockerfile supplies
  the production command `bun run start:homelab`.
- Internal port `3000`; HTTP health check `http://127.0.0.1:3000/healthz`,
  expected status 200, interval 30 seconds, timeout 5 seconds, three retries,
  start period 20 seconds.
- Imported existing production database/auth/CORS settings as runtime values.
- Set `BETTER_AUTH_URL=https://api.skydriven.xyz` for the planned public route.
- Kept `PUBLIC_URL` on the existing R2 public hostname from `wrangler.jsonc`;
  it is a file URL prefix, not the API URL.
- Added account ID, R2 endpoint, existing configured bucket
  `cpsu-application-docs-staging`, PostgreSQL driver, host, and port settings.
- `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and
  `CLOUDFLARE_AI_API_TOKEN` remain empty pending user creation. Never deploy
  with placeholders or treat these integrations as verified.

The instance API was enabled temporarily for configuration through Coolify's
API, then returned to its original disabled state. The temporary API token was
revoked. No redeployment or public ingress change was triggered.

## Verification

- Docker image built successfully as `cpsu-scholarship-api:review-f514aa9`.
- TypeScript check passed using the pinned Bun image and existing dependencies.
- All 17 existing tests passed using Bun's test runner.
- A temporary container returned 200 for `/healthz`, `/`, `/docs`,
  `/openapi.json`, and `/api/v1/courses`; unauthenticated `/api/v1/auth/me`
  returned 401.
- A read-only database check succeeded; the existing database has 13 public
  tables. No migrations or database writes were performed.
- Temporary validation used explicit dummy R2/AI credentials, so it does not
  establish R2 uploads or AI REST functionality. The container was removed.
- Production login/session creation, uploads, AI calls, browser CORS, public
  ingress, and frontend cutover remain to be verified with real credentials.

## Remaining work

1. User creates bucket-scoped R2 S3 credentials and a Workers AI REST API token,
   then saves the three values in Coolify's application environment settings.
2. Validate the R2 bucket/public URL pairing and token access; deploy through
   Coolify and verify runtime health and real integrations.
3. Configure a stable reachable origin from the existing named Tunnel and add
   `api.skydriven.xyz`; verify public health, authentication, and CORS.
4. Point the frontend at the new API and verify login/uploads before retiring
   the previous Worker deployment or changing billing.

Private rollback material is stored under
`~/.local/state/homelab/cpsu-deploy-20261118/`, including a pre-change Coolify
database dump and application configuration. Do not commit those files or
print their contents. Preserve Coolify's APP_KEY for encrypted-secret recovery.
