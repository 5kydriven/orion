<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
name: agentic-workflow-optimizer
description: Playbook for auditing and slimming this Ops Agent OS (memory chunks, rules, context policy, gates). Use when agents feel slow, bloated or repetitive, or after big lab changes.
---

# Agent OS Optimization Playbook

## 1. Anti-Patterns
| Anti-pattern | Symptom | Fix |
| :--- | :--- | :--- |
| **Monolithic memory** | one huge file loaded every task | `INDEX.md` router + domain chunks + generated catalogs |
| **Always-on personas** | reviewer/adversary text injected every turn | personas live in `agents/` and `skills/`; `rules/` ≤ 2 KB |
| **Raw dumps** | full `docker inspect`, `nft list ruleset`, logs in context | filtered commands, catalogs, `--compare` diffs |
| **Flat complexity** | full pipeline to restart one container | tier routing: READ_ONLY / SMALL / MEDIUM / LARGE |
| **Infinite loops** | review/verify ping-pong | circuit breaker: escalate on the 3rd failure |
| **Stale memory** | agents cite containers that no longer exist | `sync-inventory.py` after every change; UPDATE mode monthly |
| **Gate fatigue** | the user approves without reading | short gate summaries: risk, downtime, rollback, in 5 lines |

## 2. Audit Checklist
- [ ] `.agents/MEMORY.md` < 40 lines; `INDEX.md` ≤ 500 tokens; `conventions.md` ≤ 1500 tokens.
- [ ] `rules/ops-guardrails.md` < 2 KB and free of personas.
- [ ] Every domain chunk 350–500 tokens and every component in it present in `catalogs/services.md`.
- [ ] Catalogs regenerated within the last change (`updated:` front matter).
- [ ] `validate-artifact.py --scan-secrets .agents` passes.
- [ ] No unfilled template placeholders (double braces) left in generated files.
- [ ] `.agent-work/` git-ignored and mode 700.
- [ ] Recent tasks show gates with user quotes in `STATE.json` → `approvals`.

## 3. Maintenance Cadence
- After each change: the Change Recorder refreshes catalogs automatically.
- Monthly or after big lab changes: run the Master Agent in **UPDATE** mode.
- Quarterly: `audit: security` + a restore test of one backup.
