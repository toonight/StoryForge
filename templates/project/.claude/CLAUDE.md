# Project: {{PROJECT_NAME}}

## Architecture

<!-- Describe the project's architecture, key components, and design patterns -->

## Conventions

<!-- Project-specific coding conventions that differ from defaults -->

## Domain Constraints

<!-- Business rules, compliance requirements, or domain-specific constraints -->

## Testing

<!-- Testing strategy, frameworks, and commands -->
<!-- Example: Run tests with `pytest tests/` -->
<!-- Example: Run linting with `ruff check .` -->

## Build and Run

<!-- How to build, run, and deploy the project -->

## Important Notes

<!-- Non-obvious behaviors, gotchas, or critical context -->

---

## StoryForge Delivery Rules

This project uses StoryForge for structured agile delivery.

### Work Hierarchy

All work maps to: Initiative > Feature > Story > Task.
Never start implementation without an active Story.

### Execution Sequence

1. **Planning**: Identify Initiative, Feature, Story. Check `.kanban/board.md`
2. **Implementation**: Work only within the active Story scope
3. **Validation**: Run tests, verify acceptance criteria
4. **Artifact Updates**: Update story status, changelog, docs (the board follows)

### Anti-Scope-Drift Rules

- One active Story at a time unless parallel work is explicitly justified
- New ideas go to `.kanban/backlog.md`, not into the current scope
- Story scope is fixed once In Progress — re-plan if scope must change
- Do not add features, refactor, or "improve" beyond what the Story requires

### Ask First

Get the user's approval before any action that:
- deletes data that cannot be restored
- sends a message, or publishes something
- spends money
- changes who has access
- changes production in a way that cannot be undone

An approval covers the action it was given for, not the next one.

### Done Criteria

Work is not Done unless:
- Implementation is complete per acceptance criteria
- Tests are added or updated where applicable
- Validation was run
- A high-risk Story (`Risk: High`) was reviewed by an agent that did not write it, and
  its `Reviewed` field says when, by whom and with what result
- Security audit run with no CRITICAL/HIGH findings (per sprint or release)
- Documentation was updated if needed
- `.kanban/` artifacts were updated (story status, changelog)
- Follow-ups and risks were captured in backlog

### Kanban States

```
Backlog -> Ready -> In Progress -> Review -> Done
```

### Delivery Artifacts

The `.kanban/` directory contains:
- `board.md` — Current state of all work, generated from the files below: never edit it by hand
- `backlog.md` — Backlog of initiatives, features, and items
- `sprint.md` — Current sprint (optional)
- `decisions.md` — Architectural decision records
- `changelog.md` — Delivery changelog
- `stories/` — Individual story files; their Status field is the source of truth
- `features/` — Individual feature files

### Session Discipline

At the start of every session:
1. Check `.kanban/board.md` for active work
2. Read the active Story if one exists, starting with its Handover section
3. Confirm scope before starting implementation
4. If no planning exists, create it first

When work stops before the Story is Done, update its Handover section: what is finished,
what was checked and how, what is still open.
