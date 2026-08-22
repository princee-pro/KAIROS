---
type: system-design
created: 2026-08-22
updated: 2026-08-22
tags: [second-brain, structure, obsidian]
---
# Second Brain Structure

KAIROS is the first fully seeded project, not the boundary of the vault.

## Recommended top-level model

```text
00_HOME.md
INBOX.md
Projects/        # finite outcomes: KAIROS, research papers, applications, builds
Areas/           # ongoing responsibilities: work, finance, learning, health admin, etc.
Ideas/           # undeveloped concepts and possibilities
Research/        # durable topic notes, papers, methods, literature
Learning/        # courses, skills, technical notes, experiments
Meetings/        # meeting notes and follow-ups
People/          # only useful relationship/context notes; avoid unnecessary sensitive data
Resources/       # reusable references, commands, tools, checklists
Archive/         # completed/inactive material and raw imported transcripts
Templates/       # repeatable note structures
System/          # rules for humans and AI agents
```

## Capture pipeline

```text
New thought/chat/link/log
        ↓
      INBOX
        ↓
Process: project / area / idea / research / resource / archive
        ↓
Create links to related notes
        ↓
Update project hub/current state if it changes action
        ↓
Commit durable changes to Git
```

## What belongs in a project brain

A mature project such as KAIROS should eventually have:

- origin story and purpose;
- project hub;
- current state;
- roadmap;
- architecture map;
- decision/ADR map;
- timeline;
- daily or milestone logs;
- bug/incident/recovery history;
- experiments and results;
- rejected approaches;
- source/evidence map;
- prompts that materially shaped work;
- stakeholder/meeting notes where relevant;
- glossary;
- open questions;
- next-actions queue;
- agent handoff/recovery note;
- archived raw chats and reports as source material.

## Avoid the giant-dump failure mode

A second brain becomes less useful if every transcript is pasted into one huge note. Preserve raw sources in `Archive/`, but distill them into linked notes that answer specific future questions: what happened, why, what did we learn, what changed, what remains unresolved, and where is the evidence?

## AI maintenance rule

Agents should update the smallest set of notes needed after each meaningful session. They should not rewrite the whole vault, invent missing history, or turn uncertain memories into facts.