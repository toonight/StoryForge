---
paths:
  - ".kanban/**/*"
---

# Kanban Artifact Rules

When editing files under .kanban/:

- Use sequential IDs: STORY-NNN, DECISION-NNN, INIT-NNN, FEAT-NNN
- Story status must be one of: Backlog, Ready, In Progress, Review, Done. A note may
  follow in parentheses; the board shows it, or the Progress field if there is one
- Stories are listed by ID; an optional Priority number (lowest first) puts them ahead.
  Leave gaps (10, 20, 30)
- Risk is Normal or High. Use High if a mistake could lose data or money, open access,
  expose secrets or personal data, or break production
- Stories must not depend on each other in a loop
- A Story's status lives in its own file. Never edit board.md between the
  storyforge:board markers: it is regenerated from the Story and Feature files
- To refresh the board or look for inconsistencies, run
  `python .claude/storyforge/kanban.py sync` or `check`
- When completing work, add an entry to changelog.md
- Do not modify acceptance criteria of In Progress stories (re-plan first)
- Follow-ups go to backlog.md under "Discovered During Implementation"
- Decision records use the DECISION-NNN format with Date, Status, Context,
  Decision, Consequences, and Alternatives fields
- Every Feature must have a file in features/FEAT-NNN.md
- Every Story must reference an existing Feature in its metadata, or say Cross-cutting
- Every STORY-NNN referenced anywhere must have a file in stories/
- When creating a new Feature, use FEAT-TEMPLATE.md as the base
