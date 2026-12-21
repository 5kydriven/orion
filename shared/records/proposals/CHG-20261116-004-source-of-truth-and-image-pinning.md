# CHG-20261116-004 — Source-of-truth and image lifecycle controls

**Status:** PENDING APPROVAL
**Owner:** ATLAS
**Scope:** Compose drift, image tags, health checks, logging, and operational documentation.

## Evidence

- Live Compose projects are split between `~/homelab`, `/data/coolify`, generated Coolify artifacts, and `homelab-funnel`.
- Several live containers have no Docker health configuration despite health checks in the current repository Compose files.
- Production images use rolling tags including `latest` and `stable` for Nextcloud, NPM, Cloudflared, Beszel, Tailscale sidecars, and Nginx.
- Docker reports 6.219 GiB of reclaimable images, but the host currently has ample disk headroom.
- The Docker daemon uses JSON-file logs and live-restore is disabled.

## Proposed change

1. Publish an inventory that names the owner, source file, data path, ingress path, health check, backup coverage, and rollback artifact for every service.
2. Mark generated/vendor Compose copies as non-authoritative and keep the canonical Coolify files under `/data/coolify` synchronized only through the supported Coolify workflow.
3. Reconcile live containers from reviewed Compose definitions so declared health checks and log rotation are actually present. Use `docker compose config` with the correct environment file and `docker compose up --wait` during approved maintenance.
4. Replace rolling production tags with reviewed version tags or immutable image digests. Maintain a small rollback cache; do not prune images solely because Docker reports them reclaimable.
5. Add a controlled image-update cadence with release-note review, backup-before-update, smoke tests, and rollback criteria.
6. Evaluate Docker `live-restore` separately in a maintenance window; do not enable it automatically because it changes daemon-restart behavior and has documented limitations.

## Risk and resource impact

- **Risk:** Reconciliation recreates containers and may expose undocumented state or network assumptions.
- **Resource impact:** Small documentation overhead; temporary image/build disk during updates.
- **Security/reliability impact:** Better rollback, clearer ownership, and faster detection of unhealthy services.

## Rollback

- Preserve the current image IDs and Compose files before each reconciliation.
- Recreate the previous configuration if a health or route regression appears.
- Keep changes incremental: one project at a time, starting with non-critical monitoring services.

## Acceptance tests

- Every running service has one documented source of truth and owner.
- `docker compose config` succeeds with the intended environment and no secret values printed.
- Health checks appear in `docker inspect` after approved reconciliation.
- A planned image rollback completes from the recorded version/digest.
- Logs remain bounded and service health is visible in Uptime Kuma/Beszel.

**No live changes have been executed.**
