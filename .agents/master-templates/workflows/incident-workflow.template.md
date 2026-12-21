<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
description: Incident pipeline for {{SERVER_NAME}}. Restore service first. Read-only triage, one human fix gate, minimal apply, verify, record + postmortem. State in .agent-work/inc/<slug>/STATE.json.
---

# Incident Workflow — {{SERVER_NAME}}

Use when something is broken **now** (service down, disk full, can't reach X, certificate expired). Goal: restore service with the smallest safe action, then learn. Root-cause depth comes after recovery.

## 1. State Graph

```mermaid
stateDiagram-v2
    [*] --> Triage: manage-state init (inc/slug)
    Triage --> GateFix: fix proposed
    Triage --> Record: resolved without a change
    GateFix --> Apply: approved
    GateFix --> Triage: rejected / more evidence
    Apply --> Verify: apply PASS
    Apply --> GateRollback: apply FAIL
    Verify --> GateFinal: VERDICT PASS
    Verify --> Triage: VERDICT FAIL (3rd FAIL escalates)
    GateRollback --> Rollback: approved
    GateRollback --> Triage: rejected
    Rollback --> Triage: back at baseline
    Rollback --> UserEscalation: rollback FAIL
    GateFinal --> Record: approved
    GateFinal --> Triage: still broken
    Record --> [*]: completed + POSTMORTEM
```

## 2. Steps

### Node i0 — Triage (Infra Planner, incident mode, read-only)
```bash
python3 .agents/scripts/manage-state.py --action=init --task=inc/<slug> --complexity=SMALL   # LARGE if lockout/data/network
python3 .agents/scripts/sync-inventory.py --snapshot .agent-work/inc/<slug>/baseline.json
```
1. **First suspect:** the last 5 rows of the `.agents/MEMORY.md` history. Did a recent change touch this?
2. Collect evidence with trimmed, read-only commands (status, filtered logs, disk/mem, pool health, ports, DNS, certs).
3. Write `INCIDENT_TRIAGE.md` (`TASK_ID: inc/<slug>`, `## Symptoms`, `## Evidence`, `## Root Cause`, `## Proposed Fix` with exact commands + check, `## Rollback`). Validate it.
4. `--to=gate_i_fix` (or `--to=node_i3_record` if no change is needed).

### Gate i — Fix (human)
Present: impact, evidence, the proposed minimal fix (exact commands), rollback, risk.
*"Apply this fix?"* **PAUSE.** `--action=approve --gate=gate_i_fix --note="<quote>"` → `--to=node_i1_apply`.
Typical minimal fixes: restart one service · revert the last change (its runbook already has rollback steps) · free disk space (logs, image prune **without** `-a`, old snapshots only by name) · renew a certificate · re-pin the previous image tag.

### Node i1 — Apply (Ops Engineer, APPLY mode)
Run only the approved commands from `## Proposed Fix`. Log them in `EXECUTION_LOG.md` (VERDICT line). `--target=apply` → PASS `node_i2_verify` · FAIL `gate_rollback`.

### Node i2 — Verify (Post-Change Verifier)
Post snapshot + compare + functional checks of the affected service + critical services. `VERIFICATION_REPORT.md` → `--target=verify` → PASS `gate_i_final` · FAIL `node_i0_triage` (3rd FAIL escalates).

### Gate i — Final (human)
*"Service restored?"* Approve → `--to=node_i3_record`.

### Node i3 — Record (Change Recorder)
Archive entry (type `incident`) + history row + `POSTMORTEM.md` (`## Timeline`, `## Root Cause`, `## Resolution`, `## Prevention`) + catalog refresh. Prevention items become proposed `chg/` requests (never applied here). `--to=completed`.

## 3. Rules
- Triage is read-only, without exception. Restarting is a fix and needs Gate i.
- One fix at a time. If it doesn't work, return to triage with the new evidence. No stacking of guesses.
- Destructive commands still need typed confirmation (conventions §7).
- Lockout risk (SSH, firewall, network): use the dead-man switch even in an emergency.
