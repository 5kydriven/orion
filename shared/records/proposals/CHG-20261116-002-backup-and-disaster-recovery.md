# CHG-20261116-002 — Off-host backup and restore verification

**Status:** PENDING APPROVAL
**Owner:** ATLAS
**Scope:** Homelab data, PostgreSQL, Coolify state, secrets required for recovery, retention, and restore tests.

## Evidence

- The local backup archive `20261113T063515682786Z` is the only archive found under `/home/tagpuno619/homelab-backups`.
- It is stored on the same 441 GiB root filesystem as the live services.
- Checksum, full extraction, and disposable PostgreSQL restores passed for the test database and Nextcloud database.
- The recorded verification states that off-machine recovery and production end-to-end recovery remain untested.
- The 04:15 cron job has no missed-run persistence; the host booted at 10:39 on the assessment day and no current-day archive/log exists.

## Proposed change

1. Replace the cron-only schedule with a systemd timer using `Persistent=true`, explicit timeout, lock handling, success/failure markers, and an alert when the last successful backup exceeds the RPO.
2. Keep the existing cold-backup consistency process, but copy encrypted archives to an independent off-host target. A restic repository on S3-compatible storage is a suitable simple option; prefer a target independent from the host's failure domain.
3. Define retention, for example 7 daily, 4 weekly, and 6 monthly recovery points, subject to storage cost.
4. Include and separately protect all recovery-critical material: homelab Compose/configuration, named volumes, `/data/coolify`, Coolify `APP_KEY`, application secrets, Nextcloud data/config/theme/custom apps, and database state.
5. Configure/verify Coolify's own instance backup and an external copy. Its `APP_KEY` must be retained separately from the database backup.
6. Run a monthly isolated restore test and a quarterly application-level recovery drill. Record RTO, RPO, missing prerequisites, and the exact recovery commands.

## Risk and resource impact

- **Risk:** The current cold backup pauses running containers; a failed remote upload can consume local space or leave an incomplete archive.
- **Resource impact:** Temporary disk space, compression CPU, and outbound bandwidth. Schedule outside active use.
- **Security impact:** Backup archives contain secrets; encrypt at rest, restrict credentials to write-only backup access where possible, and never commit archives.

## Rollback

- Retain the current verified local script and archive while the off-host path is validated.
- If remote backup fails, continue only with the local archive and raise an alert; do not delete local copies until remote verification succeeds.

## Acceptance tests

- A new archive is created after a controlled timer run.
- The remote repository contains an encrypted snapshot and passes repository integrity verification.
- A restore test runs without mounting production volumes and starts both PostgreSQL copies.
- A documented test restores Nextcloud config/data/database into an isolated stack.
- A boot/missed-run test proves the schedule catches up after downtime.
- Recovery prerequisites, including Coolify `APP_KEY`, are available outside SKYSERVER.

**No live changes have been executed.**
