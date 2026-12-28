---
name: kanban-bootstrap
description: Initialize a project with StoryForge Kanban delivery structure. Creates .kanban/ with board, backlog, sprint, decisions, changelog, and the stories and features directories. Use when setting up a new project for StoryForge delivery tracking.
argument-hint: "project-name"
disable-model-invocation: true
---

# Kanban Bootstrap

Initialize a StoryForge Kanban delivery structure for the current project.

## Instructions

Requested project name: "$ARGUMENTS"

If that name is empty, use the name of the current directory.

If `.kanban/` already exists, do not overwrite anything: only create the files
below that are missing, and report what already existed.

Create the files below, replacing `{{PROJECT_NAME}}` with the project name.
Copy everything else exactly, including the HTML comments in board.md: they mark
the part that StoryForge generates.

### File: `.kanban/board.md`

```markdown
# {{PROJECT_NAME}} Kanban Board

<!-- storyforge:board:start -->
<!-- Generated from stories/ and features/. Edit those files, not this section. -->

## Stories

### Backlog

(No stories)

### Ready

(No stories)

### In Progress

(No stories)

### Review

(No stories)

### Done

(No stories)

## Features

(No features)

<!-- storyforge:board:end -->
```

### File: `.kanban/backlog.md`

```markdown
# {{PROJECT_NAME}} Backlog

## Initiatives

### INIT-001: (Define the primary initiative)
- Status: Backlog
- Goal: (Define the strategic goal)

---

## Backlog Items

(No items yet)

---

## Discovered During Implementation

(Items added here during work on other stories)
```

### File: `.kanban/sprint.md`

```markdown
# {{PROJECT_NAME}} Sprint

## Current Sprint: (Not yet planned)

- Start: (TBD)
- Goal: (TBD)

### Sprint Backlog

| ID | Title |
|---|---|

### Sprint Notes

(No notes yet)

## Completed Sprints

(No completed sprints yet)
```

### File: `.kanban/decisions.md`

```markdown
# {{PROJECT_NAME}} Decision Records

(No decisions recorded yet. Use this format:)

## DECISION-NNN: Title

- Date: YYYY-MM-DD
- Status: Proposed | Accepted | Superseded
- Context: Why this decision was needed
- Decision: What was decided
- Consequences: What follows from this decision
- Alternatives considered: What else was evaluated
```

### File: `.kanban/changelog.md`

```markdown
# {{PROJECT_NAME}} Delivery Changelog

(No entries yet)
```

### File: `.kanban/stories/STORY-TEMPLATE.md`

```markdown
# STORY-NNN: Title

- **Feature**: FEAT-NNN - Feature Name | Cross-cutting
- **Initiative**: INIT-NNN - Initiative Name
- **Status**: Backlog | Ready | In Progress | Review | Done
- **Progress**: (none) | One line shown on the board
- **Priority**: (none) | Whole number, lowest first on the board
- **Risk**: Normal | High (why)
- **Reviewed**: (none) | YYYY-MM-DD, who reviewed it, result
- **Created**: YYYY-MM-DD
- **Depends-On**: (none) | STORY-NNN, STORY-NNN
- **GitHub**: (none) | #issue-number | PR #pr-number

## Context

Why this work is needed.

## Acceptance Criteria

- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3

## Non-Goals

- What is explicitly NOT in scope

## Implementation Notes

Technical approach or constraints (fill in during planning or implementation).

## Validation Notes

How to verify the work is correct (fill in during or after implementation).

## Handover

For the session that goes on (update it whenever work stops before Done).

- Finished:
- Checked:
- Still open:

## Risks

- Known risks or uncertainties

## Follow-ups

- Work discovered that should be done later
```

### File: `.kanban/features/FEAT-TEMPLATE.md`

```markdown
# FEAT-NNN: Title

- **Initiative**: INIT-NNN - Initiative Name
- **Status**: Backlog | Ready | In Progress | Review | Done
- **Created**: YYYY-MM-DD

## Goal

What functional capability this feature delivers.

## Stories

- STORY-NNN: Title

## Acceptance Criteria

- [ ] Criterion 1
- [ ] Criterion 2

## Notes

Design decisions, constraints, or context for this feature.
```

## After Creation

1. Inform the user that the Kanban structure is ready
2. If `.claude/storyforge/kanban.py` does not exist, explain that this skill only
   creates `.kanban/`. Delivery rules, hooks, project skills and the automatic board
   update come from `scripts/bootstrap_project.sh` (or `.ps1`) in the StoryForge
   repository, run from this project's root. Until then, update board.md by hand.
3. Ask them to define their first Initiative
4. Suggest creating their first Feature and Story using the `story-write` skill
