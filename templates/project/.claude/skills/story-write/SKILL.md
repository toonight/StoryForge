---
name: story-write
description: Create a new Story with structured fields including acceptance criteria, non-goals, risks, and follow-ups. Use when a new piece of work needs to be planned before implementation.
argument-hint: "story-title"
---

# Story Writer

Create a new StoryForge Story file with all required fields.

## Instructions

1. List `.kanban/stories/` and take the highest existing STORY-NNN number plus one
   (do not count files: numbers may have gaps). Ignore STORY-TEMPLATE.md.

2. Ask the user for:
   - Story title (or use $ARGUMENTS if provided)
   - Which Feature this belongs to (check `.kanban/features/` for existing files)
   - If the Feature doesn't exist yet, create a new FEAT-NNN.md file in
     `.kanban/features/` using FEAT-TEMPLATE.md as the base
   - If it serves the whole project rather than one Feature, use `Cross-cutting`
   - Which Initiative the Feature belongs to
   - Brief context for why this work is needed
   - Acceptance criteria (specific, verifiable items)
   - Non-goals (what is explicitly out of scope)
   - Risk: propose `High` if a mistake could lose data or money, open access, expose
     secrets or personal data, or break production. Otherwise `Normal`

   Take what you can from the conversation and the code, and only ask for what is missing.

3. Create the Story file at `.kanban/stories/STORY-NNN.md`. If the project's
   `.kanban/stories/STORY-TEMPLATE.md` differs from the structure below, follow the
   project's template:

```markdown
# STORY-NNN: (Title)

- **Feature**: FEAT-NNN - (Feature Name), or Cross-cutting
- **Initiative**: INIT-NNN - (Initiative Name)
- **Status**: Backlog
- **Progress**: (none, or one line shown on the board)
- **Priority**: (none, or a whole number: lowest first on the board)
- **Risk**: (Normal, or High followed by the reason in parentheses)
- **Reviewed**: (none)
- **Created**: (Today's date)
- **Depends-On**: (none, or STORY-NNN, STORY-NNN)
- **GitHub**: (none, or #issue-number, PR #pr-number)

## Context

(Why this work is needed)

## Acceptance Criteria

- [ ] (Criterion 1)
- [ ] (Criterion 2)
- [ ] (Criterion 3)

## Non-Goals

- (What is explicitly NOT in scope)

## Implementation Notes

(Technical approach or constraints - fill in during planning)

## Validation Notes

(How to verify the work is correct - fill in during planning)

## Handover

(Filled in when work stops before Done)

- Finished:
- Checked:
- Still open:

## Risks

- (Known risks or uncertainties)

## Follow-ups

- (Work discovered that should be done later)
```

4. Add the Story to the Stories list of its Feature file. Do not edit
   `.kanban/board.md`: the PostToolUse hook regenerates it. If it is out of date,
   run `python .claude/storyforge/kanban.py sync`.
5. Update `.kanban/backlog.md` if a new Feature or Initiative was created
6. Confirm the Story was created and show its ID
