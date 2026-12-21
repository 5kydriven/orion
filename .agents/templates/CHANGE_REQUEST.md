# Change Request Specification

The **Change Request** is the first artifact of every task. Agent 0 writes it to `.agent-work/<type>/<slug>/CHANGE_REQUEST.md`. Downstream agents read this instead of the chat history.

## Task ID Format
| Prefix | Use | State engine |
| :--- | :--- | :--- |
| `chg/<slug>` | planned change | yes (change workflow) |
| `inc/<slug>` | something broken now | yes (incident workflow) |
| `audit/<slug>` | read-only investigation | no |

`<slug>`: lowercase `a-z0-9-`, 2–60 chars, e.g. `chg/add-jellyfin`, `inc/pihole-down`, `audit/exposed-ports`.

## Template
```markdown
# Change Request
TASK_ID: chg/<slug>
Complexity: SMALL|MEDIUM|LARGE|READ_ONLY
Workflow: CHANGE|INCIDENT|AUDIT

## 1. Change
<one paragraph: what changes>

## 2. Goal
<why; what the user gets>

## 3. Scope
- In scope: <hosts, guests, stacks, services, files, networks>
- Out of scope: <explicit exclusions>

## 4. Impact & Downtime
- Affected: <services/users>
- Expected downtime: <n min / none>
- Window: <now / tonight / maintenance window>
- Critical services touched: yes|no

## 5. Constraints
- <LAN-only / VPN-only / internet via proxy+auth>
- <reuse existing proxy, network, backup job>
- <pin versions, no new WAN ports, data under DATA_ROOT>

## 6. Success Criteria
- [ ] <observable check, e.g. https://app.lan returns 200 with valid cert>
- [ ] <negative check, e.g. not reachable from WAN>

## 7. Evidence
- `<read-only command>` → <one-line result>
- catalog: `catalogs/<file>.md` → <row>
```

## Tier Guide
| Tier | Typical | Required artifacts |
| :--- | :--- | :--- |
| READ_ONLY | audits, diagnostics | `CHANGE_REQUEST.md`, `FINDINGS.md` |
| SMALL | restart, pinned tag bump, DNS record, one env var | request, `RUNBOOK.md`, `CHANGES.diff`, `EXECUTION_LOG.md`, `VERIFICATION_REPORT.md`, `CHANGE_RECORD.md` |
| MEDIUM | new service behind proxy, new route, backup job, LAN firewall rule | + `CHANGE_PLAN.md`, `CHANGE_REVIEW.md` |
| LARGE | SSH/auth, firewall policy, network, storage, OS/hypervisor upgrade, WAN exposure, backups, critical services | full chain + security audit + verified snapshot + dead-man switch |
