# CHG-20261116-003 — Correct CPSU Scholarship API production deployment

**Status:** PENDING APPROVAL
**Owner:** ATLAS
**Scope:** Coolify-managed CPSU Scholarship API application.

## Evidence

- The repository's `Dockerfile` uses Bun, installs production dependencies, sets `NODE_ENV=production`, exposes port 3000, and starts `bun run start:homelab`.
- The repository deployment guide specifies Dockerfile build method, `/healthz`, Neon PostgreSQL, and Cloudflare R2/Workers AI external APIs.
- The live Coolify container was created with command `npm run dev -- --ip 0.0.0.0 --port 3000`, not the repository Dockerfile command.
- Live logs show four Better Auth package-export resolution errors.
- A request to the live container's `/healthz` connected but timed out waiting for headers; the container remains running without a health check.
- The source repository passed `npm run typecheck` and 17 tests. Host Bun is absent, so Bun-native verification was not performed on the host.

## Proposed change

1. In Coolify, select the repository Dockerfile build method and remove the Wrangler development start command.
2. Build and run the Dockerfile's production command (`bun run start:homelab`) with the required production environment values supplied through Coolify.
3. Confirm production `DATABASE_URL` points to the existing Neon database and that R2/Workers AI remain external API integrations.
4. Ensure the deployment health check is `/healthz`; do not mark the release healthy until it returns a bounded HTTP success.
5. Run migrations as a deliberate, separately reviewed step before the application cutover.
6. Deploy as a canary or replacement resource first, run auth, database, upload, AI fallback, and health smoke tests, then switch the intended hostname.
7. Retain the current container/image as rollback material until the new container has passed the soak window.

## Risk and resource impact

- **Risk:** Environment mismatch, migrations, or incompatible dependency versions could prevent startup or affect authentication.
- **Resource impact:** One temporary build and canary container; modest additional CPU/disk during build.
- **Security impact:** Positive when development tooling and accidental Wrangler binding behavior are removed from production.

## Rollback

- Keep the current Coolify release and image until the canary is validated.
- Repoint the route to the previous known-good release if the new health or smoke checks fail.
- Do not delete the current image or data until rollback is no longer required.

## Acceptance tests

- Docker build completes using the pinned lockfile.
- Container command is `bun run start:homelab`, not `npm run dev` or Wrangler.
- `/healthz` returns HTTP 200 within the defined timeout.
- Auth/session flow, Neon reads/writes, R2 upload, Workers AI call/fallback, and CORS behavior pass smoke tests.
- Coolify shows the application healthy and the intended hostname reaches the new release.
- Logs contain no repeated Better Auth export/build errors during a soak period.

**No live changes have been executed.**
