---
type: decision
host: SKYSERVER
event_time: "2026-12-07 (exact discussion time not recorded)"
recorded_at: "2026-12-07T19:26:59+08:00"
status: accepted
updated: "2026-12-07T19:37:51+08:00"
source: "Current Codex conversation; user explicitly requested vault capture"
---
# R&D skills and capturing ideas from discussions

## Accepted decisions

Start with research and brainstorming skills for exploring scaling, adding services, upgrading systems, and inventing tools. Keep a future `homelab-rnd` skill in mind after trying these workflows.

The user explicitly requested that this conversation be saved to the vault. They also want a future skill they can call, or an automatic way to record general discussions, because ideas start in those conversations.

## Verified current state

- Installed `research` from `mattpocock/skills`, repository path `skills/engineering/research`, into `/home/tagpuno619/.codex/skills/research`.
- Installed `brainstorming` from `obra/superpowers`, repository path `skills/brainstorming`, into `/home/tagpuno619/.codex/skills/brainstorming`.
- Installer success and installed skill files were checked during this conversation.
- The existing homelab journal captures summaries of accepted server work through the Change Recorder. It does not record every conversation or provide a background conversation collector.
- Neither a discussion-capture skill nor `homelab-rnd` was created in this session.

## Context and alternatives

The user asked for skills supporting research and development across improvements and new inventions. Research and brainstorming were selected as the starting point; a homelab-specific workflow remains a possible later customization.

For discussion capture, manual invocation and automatic summaries are both desired possibilities. The trigger, scope, destination conventions, and automation mechanism remain undecided. This note records the request; it does not establish that automatic capture is enabled.

## Tradeoffs and revisit conditions

AI proposal: save useful ideas, decisions, open questions, and next steps as linked summaries. Full transcripts were not requested. Revisit the capture workflow when implementing the future skill and after using the installed R&D skills.

## Follow-ups

- [x] Create a discussion-capture skill with an explicit invocation. Completed 2026-12-07; automatic recording is not enabled and is outside the selected scope.
- [ ] Revisit `homelab-rnd` after trying research and brainstorming on actual homelab questions.

## Evidence

- Current conversation: user chose research and brainstorming and asked to retain the `homelab-rnd` idea.
- Current conversation: "save this to the vault. but I want in the future a skill to call or automatically record general discussions because that's where idea starts"
- Installed skill files: `/home/tagpuno619/.codex/skills/research/SKILL.md` and `/home/tagpuno619/.codex/skills/brainstorming/SKILL.md`.
- Existing capture rules: `.agents/skills/homelab-journal/SKILL.md` and `.agents/agents/change-recorder/agent.md`.

## 2026-12-07 update — explicit discussion capture selected and installed

This update supersedes the earlier statements that discussion capture was undecided and no capture skill existed. Those paragraphs describe the initial stage of this conversation.

The user clarified that automatic recording is unnecessary. The desired behavior is one callable skill that writes useful notes, connects existing knowledge, and follows Obsidian conventions for general discussions, including ideas that have not led to implementation.

The user approved a small custom coordinator, `obsidian-capture`, calling the official `obsidian-markdown` skill. Both are installed. Structural validation passed for both; the custom skill also passed its staged secret scan and installed-file hash checks. This explicit save request is its first live capture; Obsidian visual rendering remains unchecked.

See [[Knowledge/obsidian-discussion-capture|the discussion-capture workflow]] for invocation, scope, and the distinction from homelab-journal. The user considered existing Obsidian capture skills; the custom approach was selected to fit this vault without adopting a separate wiki framework.

`homelab-rnd` remains a future proposal. It has not been created or authorized for implementation by this capture.

Evidence: this conversation's design approval and first invocation; `.agent-work/chg/obsidian-capture/VERIFICATION_REPORT.md`; installed `/home/tagpuno619/.codex/skills/obsidian-capture/SKILL.md` and `/home/tagpuno619/.codex/skills/obsidian-markdown/SKILL.md`.
