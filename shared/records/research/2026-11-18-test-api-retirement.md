# Test API retirement — 2026-11-18

The user requested removing the test API container and its project directory.

- Migrated the existing Beszel host agent from `projects/test-api/` into the
  existing `beszel/` Compose project before deleting anything it needed.
- Preserved the agent credentials and persistent identity. The active
  container is now `beszel-agent`, with data in `beszel/beszel_agent_data/`.
  It continues to use host port 45876 and
  `CONTAINER_NAME_LABEL=coolify.projectName`.
- Verified fresh `cpsu-scholarship-api` telemetry under the existing Beszel
  system, which currently displays as `skyserver` and reports `up`.
- Removed the retired Compose stack's `test-api`, `test-db`, and
  `beszel-agent-test-api` containers without removing volumes or images.
- Deleted `/home/tagpuno619/homelab/projects/test-api`.
- Retained the offline PostgreSQL volume `test-api_pgdata`. The user did not
  request deletion of that database volume.
- No Uptime Kuma monitors referenced the retired test API URL or port.
- The scholarship API remained healthy and returned HTTP 200 after cleanup.
  Its application container was not restarted.
- Beszel Compose validation and Git whitespace checks passed. Updated current
  service and operations documentation to reflect the retired stack.

Private rollback metadata, previous Beszel environment/configuration, and a
test database SQL dump are in
`~/.local/state/homelab/test-api-removal-20261118/`. These contain secrets and
must stay outside Git. Historical records may still mention the retired path.
