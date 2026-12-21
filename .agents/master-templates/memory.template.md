<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
# Ops Memory Router — {{SERVER_NAME}}

**Updated:** {{ISO_TIMESTAMP}} · **Platform:** {{PLATFORM}} · **Layers:** {{RUNTIME_LAYERS}}
**Execution mode:** {{EXECUTION_MODE}} · **Source of truth:** {{CONFIG_SOURCE_OF_TRUTH}}

> Start at `.agents/memory/INDEX.md`, load one chunk, follow `.agents/CONTEXT_POLICY.md`.
> Always-on rules: `.agents/rules/ops-guardrails.md`. Workflows: `.agents/workflows/change-workflow.md`, `.agents/workflows/incident-workflow.md`.

## 1. How to Ask
- New change: *"start a change: <what you want>"* → Change Request Builder (Agent 0)
- Something broke: *"incident: <symptom>"* → incident workflow
- Read-only question or audit: *"audit: <topic>"* (e.g. "audit security", "why is disk full") → read-only path, no gates beyond scope

## 2. Recent Change History Index

> Full entries live in `.agents/MEMORY_ARCHIVE.md`. During incidents, the most recent change is the first suspect.

| Timestamp | Type | TASK_ID | Summary | Artifacts |
| :--- | :--- | :--- | :--- | :--- |
<!-- Change Recorder appends rows below. Never delete rows. -->
{{#EACH RECENT_CHANGE_ROWS}}
| {{ROW_TIMESTAMP}} | {{ROW_TYPE}} | {{ROW_TASK_ID}} | {{ROW_SUMMARY}} | `.agent-work/{{ROW_TASK_ID}}/` |
{{/EACH}}
