---
title: Restored skydriven.xyz landing page
type: incident
host: SKYSERVER
task_id: inc/skydriven-bad-gateway
event_time: "2026-12-07T19:46:16+08:00"
recorded_at: "2026-12-07T19:49:01.306228+08:00"
status: verified
services: [homelab-landing, coolify-proxy]
source: .agent-work/inc/skydriven-bad-gateway/VERIFICATION_REPORT.md
tags: [homelab, incident]
---
# Restored skydriven.xyz landing page

Restored the static homepage and started the existing landing container; the user confirmed "working".

## What and where

- SKYSERVER: homelab-landing, serving skydriven.xyz and www.skydriven.xyz through the existing proxy and Cloudflare Access.
- Restored projects/skyserver/index.html from a verified saved homepage; preserved the empty directory as index.html.incident-backup-20261207.

## Why

The homepage bind source was an empty directory instead of a file, causing Docker startup to fail and the proxy to return HTTP 502. Why the original file disappeared is unknown. The container was stopped before today's naming migration.

## Result and evidence

- Existing pinned nginx container is running and healthy.
- Root and www origin responses return HTTP 200 and match the saved homepage hash; public request still redirects to Access.
- Other inventoried workloads remained unchanged. User approved repair with "apply repair" and accepted recovery with "working".
- Evidence: .agent-work/inc/skydriven-bad-gateway/INCIDENT_TRIAGE.md, EXECUTION_LOG.md, VERIFICATION_REPORT.md and STATE.json.

## Lessons and follow-ups

- Tracked Compose describes an undeployed Nuxt replacement; the recovered runtime remains the previous static nginx site. Future deployment needs separate preparation and approval.
- [ ] Reconcile the tracked application deployment with the restored runtime before a future Compose deployment.
- [ ] Consider a landing-page availability check that can detect origin failures behind Access.
- Recovery backups retained; no cleanup, commit or push performed.
