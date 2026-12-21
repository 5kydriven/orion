---
type: service
host: SKYSERVER
status: verified
services:
  - Obsidian Sync
source: .agent-work/chg/obsidian-syncthing/VERIFICATION_REPORT.md
---
# Obsidian Sync

Synchronizes this vault between [[Services/SKYSERVER|SKYSERVER]] and the owner's Android phone.

| Setting | Value |
| :--- | :--- |
| Phone directory | `Documents/SKYSERVER Brain` |
| Folder ID on both devices | `skyserver-brain` |
| Private address on phone | `tcp://100.109.211.113:22000` |
| Home LAN address | `tcp://192.168.1.41:22000` |
| Direction | Send & Receive |

Keep Tailscale connected and Syncthing-Fork allowed to run in the background. Open this exact directory as the vault in Android Obsidian. If delivery stops, check the remote device connection, folder status, ID, and directory before changing server settings.

Last verified by an actual phone edit reaching the server; see [[Changes/obsidian-syncthing]]. Avoid editing the same note on both devices before it reaches Up to Date.

## Operations references

- Compose: `obsidian-sync/compose.yml` in the homelab workspace.
- Container: `obsidian-sync-syncthing-1`; official 2.1.7 image pinned by digest.
- Admin page: `http://127.0.0.1:8384` on SKYSERVER only; existing SSH forwarding can provide local access from a computer.
- Runtime identity/config/index: private ignored `obsidian-sync/obsidian-sync-state`; never copy it into the vault or expose its keys.
- Simple version retention keeps ten incoming versions on the server. Dedicated backup coverage remains unverified.
- [[Changes/obsidian-sync-cleanup|Temporary recovery files]] remain outside the shared vault pending owner cleanup approval.
