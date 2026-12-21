# SKYSERVER Brain

Your local memory of server changes, incidents, decisions, and unfinished work.

Start with [[Services/SKYSERVER|SKYSERVER]], [[Tasks/Follow-ups|follow-ups]], or [[Server knowledge.base|the knowledge table]]. Search by service name, task ID, or date.

## How to use this vault

- Daily notes link to events on that date in Asia/Manila time.
- Changes and Incidents preserve what happened and the verified outcome.
- Services describe the latest verified state, with links to dated evidence.
- Decisions explain meaningful choices and their tradeoffs.
- Tasks holds pending work; a checkbox is not permission to change the server.
- Templates provides consistent starting points. Replace placeholders before saving.

Capture useful facts and lessons. Keep raw logs and operational artifacts in the homelab workspace. Record source paths as references; they may not be accessible from another device.

## Capture and retrieval

After a completed, accepted server change, the Change Recorder follows the homelab-journal skill to write an event and update the day's index. This is an agent workflow, not an always-running service. Before planning or troubleshooting, search existing events and service notes; confirm current state with live checks.

No history was imported. [[Services/Obsidian Sync|Syncthing over Tailscale]] now synchronizes the Android copy. No monitoring collector or background AI is configured. Local storage does not imply that an AI reading these notes runs locally.

## Data care

Do not store credentials, secret values, private keys, or raw environment files. Keep summaries concise and inspect them before saving. This vault has no dedicated backup configured yet; Dedicated backup coverage and additional device access are follow-up work.
