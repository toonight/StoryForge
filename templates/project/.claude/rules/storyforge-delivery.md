---
paths:
  - ".kanban/**/*"
---

# StoryForge Delivery Rules

These rules apply when working with .kanban/ artifacts:

- All work maps to Initiative > Feature > Story > Task
- No implementation starts without an active Story in "In Progress" state
- New ideas discovered during implementation go to backlog, not current scope
- Story scope is fixed once In Progress
- Work is not Done until: implementation complete, tests pass, artifacts updated
- A high-risk Story (`Risk: High`) is not Done until an agent that did not write it has
  reviewed it and its `Reviewed` field says when, by whom and with what result
- When work stops before Done, update the Story's Handover section: what is finished,
  what was checked and how, what is still open
- One active Story at a time unless parallel work is explicitly justified
- Security audit must run before sprint closure (no CRITICAL/HIGH findings)
