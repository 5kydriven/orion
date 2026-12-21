# Proxmox host-wide agent workspace plan

Status: PROPOSED, planning only. No Orion filesystem, Codex configuration, access policy or package changes applied.

Owner request: keep .agents and .agent-work at filesystem top level, start Codex as root, and allow host-wide Proxmox administration. This supersedes the previous VM100-only operator-workspace suggestion. Existing source preservation remains incomplete and paused; moving the operator workspace is preparation for another quiet capture.

## Proposed locations on Orion

| Absolute path | Role | Owner/access |
| --- | --- | --- |
| /AGENTS.md | Short host entrypoint;links absolute policy/memory/task paths | root:root,0644 |
| /.agents/ | Canonical operational rules,workflows,memory,catalogs,skills and helper scripts | root:root,directories0700;files0600 or0700 for executables |
| /.agent-work/ | Local change/incident task states,staged payloads,evidence and private rollback material | root:root,0700;private files0600 |
| /root/.codex/AGENTS.md | Global bootstrap requiring /AGENTS.md and host policies regardless of launch directory | root:root,0600 |
| /root/.codex/config.toml | Root account Codex client/access configuration | root:root,0600 |
| /root/.codex/ | Client runtime/authentication/session state;new authentication on Orion | root-private;separate from operational policy |
| /vaults/skyserver-brain/ | Existing independent Obsidian vault,copied with its current name | root-private initially;later sync permissions separately designed |
| /srv/homelab/ | Independent copy of service repository,history and current working files | root-private initially |

These are real host-local locations,not symlinks pointing back to SKYSERVER. Large application volumes and Ente's backing image are not duplicated into the small operator-workspace copy. Full-source preservation and its reconstruction remain separate.

Do not put agent state under /etc/pve. Keep it host-local;do not depend on cluster membership/quorum to load agent instructions or recovery evidence. No Git repository at /. If policy version control is enabled later,use /.agents as its own repository and a separately reviewed repository for sanitized operational records. Task evidence/client auth/private vault data are not automatically published.

## Instruction discovery

Codex loads user-level instructions from its Codex home (normally ~/.codex). Project discovery starts at the project root and walks to the current directory;without a project root it checks the current directory. Consequently /AGENTS.md alone does not guarantee host policy loading when launched inside an unrelated Git repository. Use /root/.codex/AGENTS.md as a small bootstrap explicitly requiring /AGENTS.md,/.agents/rules/ops-guardrails.md,/.agents/MEMORY.md and the indexed memory policy.

Directories named .agents or .agent-work are not themselves the entrypoint for our custom workflow. The entrypoint explicitly loads them. Use absolute paths in host-wide instructions. Preserve project-level instructions for application-specific work;load host policy as well.

Expected usage after deployment:root shell at / or /root,run codex. The global bootstrap also covers other directories when using the same root account/Codex home. Verify instruction loading at /,/root and an independent Git repository before accepting the layout. Existing managed client requirements remain authoritative.

## Host-wide execution capability

Run Codex as root directly on Orion when host administration is intended. Directory placement does not grant privilege. Root OS identity plus the selected Codex permission policy determines technical access. Proposed client settings,subject to the installed version and any enforced policy:

```toml
sandbox_mode = "danger-full-access"
approval_policy = "on-request"
```

This allows host-wide commands without a workspace filesystem boundary;it also permits changes to the guardrail files themselves. The Markdown Apply gates remain an operating agreement,not an OS-enforced protection. on-request does not guarantee a prompt for every root command. Preserve the requested existing change workflow:approved Apply gate,host/target identity checks,backups,verification,and exact target confirmation for destructive operations. No blanket unattended bypass is proposed.

Root access on Orion permits Proxmox administration and root-accessible local files;it does not automatically provide a shell inside each guest or credentials on another node. Use qm/pct/pvesh and authenticated guest-agent/SSH access appropriate to the target. Use supported Proxmox interfaces for managed settings. Do not assume another node's local files are present because the nodes join a cluster.

## Host identity and future Atlas

Root instructions identify the actual local host first. Separate host facts in indexed memory for orion,current original skyserver,and future atlas. Every task records execution_host,target_host,VMID/CTID if applicable,and absolute data paths. Task IDs should identify target node where useful. No simultaneous writer copies of the same active STATE.json.

When Atlas exists,install the same directory convention there with its own root Codex authentication and node-local /.agent-work. Shared policy may be versioned deliberately;live task state must not be automatically mirrored as if both nodes were the same host. Cluster setup and Atlas installation remain separate approvals.

## Migration sequence for this layout

1. Read-only Orion preflight:confirm root hostname,installed Codex/runtime if any,space,existing /AGENTS.md,/.agents,/.agent-work,/root/.codex and /srv/homelab. Inventory existing overrides/config names without reading credentials.
2. Build and review a relocation package from current repository/working files,AGENTS.md,.agents,.agent-work and vaults/skyserver-brain. Include ignored files explicitly;Git clone alone omits task state/vault. Preserve root-protected old task files via owner-run sudo. Do not recursively copy global source .codex authentication into the workspace.
3. Keep original source instruction/task files and independent migration-package copies. Rewrite host-level routing/path assumptions for /.agents and /.agent-work;review hardcoded source paths. Scripts that intentionally operate on /home/tagpuno619/homelab remain source-specific. Do not bulk-replace all paths or mark the source migration complete.
4. After separate relocation Apply approval,deploy guarded against collisions;back up existing Orion entrypoints/config first. Authenticate Codex on Orion and test root access/instruction discovery with harmless checks. Keep current SSH access available.
5. Start the new Orion Codex session with this document and the current migration OPERATOR_WORKSPACE_HANDOFF.md/RESUME.md. Save and close all source Codex/VSCode sessions. Continue subsequent coordination from Orion.
6. Reconcile the retained34.5GB failed archive and source220GiB initial-free guard before another full capture. Finalize a reviewed quiet-source capture procedure. Existing quiet-source code is an UNREVIEWED draft,not an approved executable plan. The remaining non-Codex missing home file is still unclassified;do not silently exclude it.
7. Verify new capture,LAN transfer and full private reconstruction on Orion. Before source erase,include final operator records written after the selected cutoff. Preserve source until owner acceptance;then plan Atlas installation,cluster/quorum and workload distribution.

## Acceptance and rollback

Acceptance:entrypoints load from all three test directories;hostname/target distinctions correct;task and vault copies verified including ignored/protected material;no source-storage symlink;Codex root access tested on a temporary file;no service starts or cluster/storage changes during relocation. Existing migration remains marked FAILED/incomplete until a new real proof passes.

Rollback:close new session,restore exact saved Orion entrypoint/client configuration,and retain copied task/vault data for review. Original source workspace remains present. Relocation does not authorize restarting source applications,deleting partial archives,terminating sessions automatically,or installing Atlas.

## References checked December21

- [Codex instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Codex configuration locations](https://learn.chatgpt.com/docs/config-file/config-basic)
- [Codex sandbox and approvals](https://learn.chatgpt.com/docs/agent-approvals-security)
