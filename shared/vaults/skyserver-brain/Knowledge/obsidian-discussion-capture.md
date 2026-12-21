---
type: knowledge
status: active
created: "2026-12-07T19:37:51+08:00"
updated: "2026-12-07T19:37:51+08:00"
tags:
  - obsidian
  - knowledge-management
  - discussion-capture
source: "Codex conversation on 2026-12-07; approved design and installed skill verification"
---
# Capturing discussions as connected Obsidian knowledge

General discussions are worth preserving before an idea becomes an implementation. Capture the useful knowledge, reasons, uncertainties, and next steps so they remain understandable without reopening the chat.

## One entry point

Invoke:

```text
$obsidian-capture save this discussion
```

For a smaller scope, specify the topic: `$obsidian-capture save the idea about storage`.

The skill reads the official `obsidian-markdown` companion, searches existing vault coverage, creates or updates focused notes, adds meaningful wikilinks, and links the capture from the day's note. Actionable checkboxes stay in their owning note; the follow-up index links to them.

Capture is explicitly requested. No background collector or session-end recording is enabled. It covers the available conversation or supplied material, not unseen prior sessions.

## Knowledge quality

- Preserve proposals as proposals, open questions as open questions, and decisions as accepted only when explicitly supported.
- Distinguish the user's statements, AI suggestions, and verified findings.
- Reuse a note that already owns the topic, adding only new substance on repeated captures.
- Connect genuinely related existing notes; do not create empty stubs to meet a link quota.
- Stage and secret-scan proposed files before saving. Check for concurrent edits from [[Services/Obsidian Sync|vault synchronization]] before replacing existing files.

## Relationship to the operational journal

`homelab-journal` captures accepted server changes and resolved incidents with their verification and acceptance evidence. `obsidian-capture` preserves general discussions, research, explanations, and ideas even when nothing was deployed. A captured task or idea grants no permission to change the server.

The reason for selecting this workflow and the outstanding `homelab-rnd` proposal are recorded in [[Decisions/rnd-skills-and-discussion-capture|R&D and capture decisions]]. A future R&D skill could call this capture workflow; that integration is still a proposal.

## Implementation and evidence

- Custom entry skill: `/home/tagpuno619/.codex/skills/obsidian-capture/SKILL.md`.
- Official formatting companion: `/home/tagpuno619/.codex/skills/obsidian-markdown/SKILL.md`, from [obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills).
- Installation checks: `.agent-work/chg/obsidian-capture/VERIFICATION_REPORT.md` and `installed.json`.
- Both skills passed structural validation. The entry skill passed its secret scan and installed-file hash verification. This discussion is the first actual capture; reading-view rendering has not been checked.

The earlier [wiki-capture](https://www.skills.sh/ar9av/obsidian-wiki/wiki-capture) option expects companion wiki conventions. A small custom coordinator was chosen to preserve this vault's organization and chain to the official formatting guidance.
