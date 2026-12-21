<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
# Context Budget & Boundary Policy — {{SERVER_NAME}}

**Goal:** maximum signal, minimum tokens, zero loss of safety or human control.

## 1. Universal Rules
1. **Targeted discovery.** Use `grep`/`ss`/`docker ps --filter`/`systemctl status <unit>` for the one thing you need. Never dump the whole system.
2. **Catalogs before commands.** Check `.agents/memory/catalogs/*.md` (grep a tag or name) before running scans. Run live commands only to confirm current state.
3. **Trim output.** Pipe long output through `head`, `tail -n 50`, `grep`, `--since 10m`. Never paste full logs or full config dumps into artifacts.
4. **No raw dumps in context:** `inventory.json`, `nft list ruleset`, `iptables-save`, `docker inspect` (full), `nginx -T`, `journalctl` without filters.
5. **Never read secret material:** `.env` values, `*.key`, `id_*`, `/etc/shadow`, `acme.json`, password-manager data, `k8s secrets`. Check that they exist or what their permissions are, never their contents.
6. **One chunk rule.** Load `.agents/memory/INDEX.md`, then at most **2** domain chunks per task.
7. **Diff-centric review.** Reviewers read `CHANGES.diff` + runbook, not whole config trees.
8. **Compact artifacts.** Headings, bullets, tables, command blocks. No narrative.
9. **Tier-proportional effort.** SMALL tasks skip the planner and reviewer (Apply Gate still required).
10. **Bounded investigation.** Stop once evidence is unambiguous; cite `file:line` or the exact command.

## 2. Memory Tiers
| Tier | Location | Purpose | Access |
| :--- | :--- | :--- | :--- |
| Router | `.agents/memory/INDEX.md` | where to look | read first (~400 tokens) |
| Invariants | `.agents/memory/conventions.md` | rules + validate/apply/rollback toolkit | planner, ops, reviewer |
| Domains | `.agents/memory/domains/*.md` | subsystem knowledge | only when the task touches it |
| Catalogs | `.agents/memory/catalogs/*.md` | live inventory (generated) | grep on demand |
| Task | `.agent-work/<type>/<slug>/` | plans, runbooks, logs, snapshots | agents on that task only |
| Archive | `.agents/MEMORY_ARCHIVE.md` | full history | recorder appends; incident triage may read the recent entries |

## 3. Agent Boundary Matrix
### Agent 0 — Change Request Builder
- **ALWAYS:** user prompt, `INDEX.md`, `conventions.md` §1
- **WHEN NEEDED:** grep catalogs for the named service/host; 1 domain chunk
- **NEVER:** archive, other task folders, secret files

### Agent 1 — Infra Planner (also incident triage, audits)
- **ALWAYS:** `CHANGE_REQUEST.md`, `conventions.md`, target domain chunk(s) (max 2)
- **WHEN NEEDED:** catalogs (grep), read-only live commands, skills `ops-adversary` / `security-hardening`
- **NEVER:** unrelated domains; full archive (incidents: last 5 history rows only)

### Agent 2 — Ops Engineer
- **ALWAYS:** `CHANGE_PLAN.md` (or `CHANGE_REQUEST.md` for SMALL), `conventions.md` §2, §5, §6, `RUNBOOK.md`, `STATE.json`
- **WHEN NEEDED:** the exact config files to change, `catalogs/services.md` rows for the target
- **NEVER:** archive, domain chunks not named in the plan

### Agent 3 — Change Reviewer
- **ALWAYS:** `CHANGES.diff`, `RUNBOOK.md`, `CHANGE_PLAN.md` §Blast Radius/§Rollback/§Risk Matrix, `conventions.md`
- **WHEN NEEDED:** live read-only checks to confirm a claim (port free, path exists)
- **NEVER:** `CHANGE_REQUEST.md` conversation notes, domain chunks

### Agent 4 — Post-Change Verifier
- **ALWAYS:** `CHANGE_PLAN.md` §Verification Criteria, `RUNBOOK.md` §Verification, `EXECUTION_LOG.md`, compare output of `baseline.json` vs `post.json`
- **WHEN NEEDED:** filtered logs of touched services, `conventions.md` §1 critical services
- **NEVER:** `CHANGES.diff` deep review (the reviewer's job), memory chunks

### Agent 5 — Change Recorder
- **ALWAYS:** `STATE.json`, `CHANGE_REQUEST.md` §Change, `VERIFICATION_REPORT.md` verdict, `.agents/MEMORY.md`
- **WHEN NEEDED:** `git status`, `git diff --stat`, the domain chunk to update
- **NEVER:** full runbooks or logs (summarize from reports)
