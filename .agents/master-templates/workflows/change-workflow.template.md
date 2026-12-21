<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
description: Change pipeline for {{SERVER_NAME}}. Seven nodes, four human gates (Scope, Plan, Apply, Final), tier routing, rollback branch and a circuit breaker. State in .agent-work/chg/<slug>/STATE.json.
---

# Change Workflow — {{SERVER_NAME}}

Review happens **before** apply. The Apply Gate is the only door to live mutation, and `manage-state.py` refuses to enter `node_4_apply` until it is APPROVED.

## 1. State Graph

```mermaid
stateDiagram-v2
    [*] --> Node0_ChangeRequest: manage-state init
    Node0_ChangeRequest --> Gate0_Scope
    Gate0_Scope --> Node1_Plan: approved (MEDIUM/LARGE)
    Gate0_Scope --> Node2_Prepare: approved (SMALL)
    Gate0_Scope --> Node0_ChangeRequest: rejected
    Node1_Plan --> Gate1_Plan
    Gate1_Plan --> Node2_Prepare: approved
    Gate1_Plan --> Node1_Plan: rejected
    Node2_Prepare --> Node3_Review: MEDIUM/LARGE
    Node2_Prepare --> Gate2_Apply: SMALL
    Node3_Review --> Gate2_Apply: VERDICT PASS
    Node3_Review --> Node2_Prepare: VERDICT FAIL (cycle 1-2)
    Node3_Review --> UserEscalation: 3rd FAIL
    Gate2_Apply --> Node4_Apply: approved
    Gate2_Apply --> Node2_Prepare: rejected
    Node4_Apply --> Node5_Verify: apply PASS
    Node4_Apply --> GateRollback: apply FAIL
    Node5_Verify --> Gate3_Final: VERDICT PASS
    Node5_Verify --> GateRollback: VERDICT FAIL
    GateRollback --> NodeRollback: rollback approved
    GateRollback --> Node2_Prepare: fix forward
    NodeRollback --> Node2_Prepare: back at baseline
    NodeRollback --> UserEscalation: rollback FAIL
    Gate3_Final --> Node6_Record: approved
    Gate3_Final --> Node2_Prepare: problems found
    Node6_Record --> [*]: completed
```

## 2. Tier Routing
| Tier | Path | Artifacts |
| :--- | :--- | :--- |
| **READ_ONLY** (`audit/<slug>`) | Agent 0 → Agent 1 (audit mode) → present `FINDINGS.md` | `CHANGE_REQUEST.md`, `FINDINGS.md`. No state engine, no mutation |
| **SMALL** | 0 → Gate0 → 2 → Gate2 → 4 → 5 → Gate3 → 6 | request, runbook, diff, exec log, verification, record |
| **MEDIUM** | full graph | + `CHANGE_PLAN.md`, `CHANGE_REVIEW.md` |
| **LARGE** | full graph + `security-hardening` skill + verified snapshot + dead-man switch + console access confirmed at Gate 1 | full chain |

Automatic LARGE triggers are listed in `.agents/agents/change-request-builder/agent.md`.

## 3. Gate Protocol (every gate)
1. Present a compact summary + the decision needed.
2. **PAUSE** until the user replies. Silence is not approval.
3. Record the decision with the user's words:
   `python3 .agents/scripts/manage-state.py --action=approve|reject --task=<id> --gate=<gate> --note="<quote>"`
4. Transition to the next node. The engine refuses illegal moves and resets downstream approvals when looping back.

## 4. Steps

### Node 0 — Change Request Builder
```bash
python3 .agents/scripts/manage-state.py --action=init --task=chg/<slug> --complexity=<SMALL|MEDIUM|LARGE>
python3 .agents/scripts/validate-artifact.py .agent-work/chg/<slug>/CHANGE_REQUEST.md
python3 .agents/scripts/manage-state.py --action=transition --task=chg/<slug> --to=gate_0_scope
```
**Gate 0 (Scope)** → approve → `--to=node_1_plan` (SMALL: `--to=node_2_prepare`).

### Node 1 — Infra Planner (MEDIUM/LARGE)
Write `CHANGE_PLAN.md` → validate → `--to=gate_1_plan`.
**Gate 1 (Plan)** → approve → `--to=node_2_prepare`.

### Node 2 — Ops Engineer, PREPARE (no live mutation)
Baseline snapshot → stage → `CHANGES.diff` → dry-run → `RUNBOOK.md`.
```bash
python3 .agents/scripts/sync-inventory.py --snapshot .agent-work/chg/<slug>/baseline.json
python3 .agents/scripts/validate-artifact.py .agent-work/chg/<slug>/RUNBOOK.md
python3 .agents/scripts/validate-artifact.py --scan-secrets .agent-work/chg/<slug>/CHANGES.diff
python3 .agents/scripts/manage-state.py --action=transition --task=chg/<slug> --to=node_3_review   # SMALL: --to=gate_2_apply
```

### Node 3 — Change Reviewer (MEDIUM/LARGE)
Write `CHANGE_REVIEW.md` → validate →
`manage-state.py --action=set-verdict --task=chg/<slug> --target=review --verdict=<PASS|FAIL>`
PASS → `gate_2_apply` · FAIL → `node_2_prepare` · 3rd FAIL → `user_escalation`.

### Gate 2 — Apply (human)
Present the diff summary, downtime, backup, rollback and review verdict. Approve → `--to=node_4_apply`.

### Node 4 — Ops Engineer, APPLY
Pre-flight → backup → steps with checks → `EXECUTION_LOG.md` → validate →
`--action=set-verdict --target=apply --verdict=<PASS|FAIL>` → PASS `node_5_verify` · FAIL `gate_rollback`.

### Node 5 — Post-Change Verifier
```bash
python3 .agents/scripts/sync-inventory.py --snapshot .agent-work/chg/<slug>/post.json
python3 .agents/scripts/sync-inventory.py --compare .agent-work/chg/<slug>/baseline.json .agent-work/chg/<slug>/post.json
```
`VERIFICATION_REPORT.md` → validate → `--target=verify` → PASS `gate_3_final` · FAIL `gate_rollback` · 3rd FAIL escalates.

### Gate Rollback (human)
*"Roll back to baseline now, or fix forward?"* Approve → `--to=node_rollback` (Ops Engineer, Rollback Mode) → `--target=rollback` PASS → `node_2_prepare` · FAIL → `user_escalation`. Reject → `--to=node_2_prepare` (fix forward; Gate 2 must be approved again).

### Gate 3 — Final Verdict (human)
The user runs the Manual Verification Guide. Approve (and say whether to commit and delete snapshots) → `--to=node_6_record`.

### Node 6 — Change Recorder
Archive + history row + `sync-inventory.py` + chunk update + secret scan + commit → `CHANGE_RECORD.md` → `--to=completed`.

## 5. Circuit Breaker & Escalation
- The 3rd failed `review`, `apply` or `verify` cycle → `user_escalation`. Present what failed, what was tried, and the options.
- Leaving escalation needs the user's decision quoted in `--note` (`--to=node_1_plan|node_2_prepare|gate_rollback`). Cycles reset.
- Cancel at any time: `--action=cancel --note="<quote>"`. If live changes were already applied, offer a rollback first.

{{#IF USER_EXECUTES}}
## 6. User-Executes Mode
At Node 4 and Rollback, the agent hands one runbook step at a time to the user and validates the pasted output before the next step. All gates still apply.
{{/IF}}

## 7. Manual Mode (no python3)
If `SCRIPTS_MODE=MANUAL`: edit `STATE.json` by hand using the same node and gate names, check artifact headings against this file and the agent templates, and grep for secrets before saving. These gates are weaker: state that at every gate.
