# Shared record directory — 2026-11-18

The operator requested consolidating proposals, research, events, decisions,
and architecture and updating the files used by Hermes and automation.

The canonical parent is `~/homelab/records/`. These are shared homelab outputs,
so they remain separate from agent configuration pointers in `~/homelab/agents/`.

## Implemented changes

- Moved the five directories and their 16 existing files under `records/`.
- Preserved file contents except for intentional path-reference updates.
- Updated current documentation, local links, the ATLAS/NOVA SOUL files, and
  each profile's infrastructure skill. Added records and agent directory indexes.
- Updated the event detector's state and log paths to `records/events/`.
- Paused its timer during the move, preserved notification cooldown state,
  and restored the timer afterward. The script and systemd unit locations
  remain unchanged.
- Used Hermes' native `sessions refresh-prompts` operation for both profiles:
  12 ATLAS sessions and six NOVA sessions will adopt the current instructions
  on their next turn, retaining their history and IDs. No gateway restart or
  agent message was required.
- Historical logs, cached conversation history, and archived backup copies
  were not rewritten.

## Verification and rollback

All original files were accounted for. Unedited moved files passed SHA-256
comparisons. All five old top-level directories are absent. Twelve current
local Markdown links passed validation. An isolated detector run used the
new directory, preserved seeded cooldowns, and performed no external dispatch.
The event timer and both Hermes gateways remain active.

Original edited files and before/after manifests are in the private directory
`~/.local/state/homelab/records-reorg-20261118/`. For rollback, pause the event
timer, move the five subdirectories back, restore the corresponding path
references and agent instructions, refresh their prompts again, and restore
the timer. Do not reset the detector's state.
