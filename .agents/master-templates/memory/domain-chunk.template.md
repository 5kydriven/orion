<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: domain.{{DOMAIN_SLUG}}
tag: [TAG:{{DOMAIN_TAG}}]
domain: {{DOMAIN_TITLE}}
updated: {{ISO_TIMESTAMP}}
---

# Domain: {{DOMAIN_TITLE}} `[TAG:{{DOMAIN_TAG}}]`

## 1. Overview
{{DOMAIN_SUMMARY}}

## 2. Components
| Component | Kind (container/unit/VM/LXC/pod) | Where (stack, host, id) | Config file(s) | Ports / bind |
| :--- | :--- | :--- | :--- | :--- |
{{#EACH DOMAIN_COMPONENTS}}
| `{{COMPONENT_NAME}}` | {{COMPONENT_KIND}} | {{COMPONENT_LOCATION}} | `{{COMPONENT_CONFIG}}` | {{COMPONENT_PORTS}} |
{{/EACH}}

## 3. Dependencies
- **Depends on:** {{DOMAIN_UPSTREAM}}
- **Depended on by:** {{DOMAIN_DOWNSTREAM}}
- **If this domain is down:** {{DOMAIN_FAILURE_IMPACT}}

## 4. Data & Backup Coverage
| Data path / dataset / volume | Holds | Backed up by | Verified restore? |
| :--- | :--- | :--- | :--- |
{{#EACH DOMAIN_DATA}}
| `{{DATA_PATH}}` | {{DATA_DESCRIPTION}} | {{DATA_BACKUP}} | {{DATA_RESTORE_TESTED}} |
{{/EACH}}

## 5. Common Operations (read-only first)
| Task | Command |
| :--- | :--- |
{{#EACH DOMAIN_OPERATIONS}}
| {{OPERATION_NAME}} | `{{OPERATION_COMMAND}}` |
{{/EACH}}

## 6. Invariants & Gotchas
{{#EACH DOMAIN_INVARIANTS}}
- {{INVARIANT_RULE}}
{{/EACH}}
