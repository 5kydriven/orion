# Homelab records

Shared operational records live here. ATLAS, NOVA, the operator, and automation
use the same canonical paths. Agent roles and configuration pointers belong in
[`../agents/`](../agents/README.md).

| Directory | Contents | Primary writer |
| --- | --- | --- |
| [architecture](architecture/) | Infrastructure inventories, current-state assessments, and designs | ATLAS |
| [proposals](proposals/) | Proposed changes and acceptance criteria | ATLAS |
| [decisions](decisions/) | Authorization records, execution evidence, and outcomes | ATLAS/operator |
| [research](research/) | Investigations, comparisons, and technical findings | NOVA/operator |
| [events](events/) | Event detector state and generated event logs | Event detector |

Use `~/homelab/records/<directory>/` in agent instructions and automation.
Keep filenames and change IDs stable when linking proposals and decisions.
Historical records describe the infrastructure at their recorded time; they
are not automatically updated to describe later deployments.

The event detector runs from `../scripts/event-detector.py`, with its state in
`events/detector-state.json` and log in `events/detector.jsonl`. Its existing
systemd timer still runs every five minutes. Moving these files must preserve
the state so the detector does not lose notification cooldowns.

This directory replaced the five former top-level record directories on
2026-11-18. Active Markdown links, ATLAS/NOVA instructions and skills, and the
detector paths were updated. Private historical snapshots and conversation
logs retain their original text.
